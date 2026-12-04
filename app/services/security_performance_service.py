from datetime import datetime
import sqlite3
from app.db.models import SessionLocal, AuditLog, User, Role, Permission, RolePermission, SecurityEvent, PerformanceMetric, SecurityPerformanceSnapshot
from app.db.models import engine


RECOMMENDED_INDEXES = [
    ("ix_users_role_active", "users", ["role_id", "is_active"]),
    ("ix_users_locked_until", "users", ["locked_until"]),
    ("ix_security_events_created", "security_events", ["created_at"]),
    ("ix_security_events_user_success", "security_events", ["user_id", "success"]),
    ("ix_audit_logs_actor_created", "audit_logs", ["actor", "created_at"]),
    ("ix_audit_logs_entity_created", "audit_logs", ["entity", "created_at"]),
    ("ix_performance_metrics_name_created", "performance_metrics", ["metric_name", "created_at"]),
    ("ix_system_error_logs_created", "system_error_logs", ["created_at", "severity"]),
    ("ix_workflow_steps_workflow_no", "workflow_steps", ["workflow_id", "step_no"]),
]


class SecurityPerformanceService:
    def security_scan(self):
        findings = []
        with SessionLocal() as s:
            roles = s.query(Role).all()
            perms = {p.id: p.code for p in s.query(Permission).all()}
            users = s.query(User).all()
            active_admins = 0
            for u in users:
                role = s.get(Role, u.role_id) if u.role_id else None
                if role and role.name == "Administrator" and u.is_active:
                    active_admins += 1
                if u.is_active and u.require_password_change:
                    findings.append(("Medium", "PASSWORD_CHANGE_REQUIRED", f"کاربر {u.username} نیازمند تغییر رمز است."))
                if u.locked_until and u.locked_until > datetime.utcnow():
                    findings.append(("High", "LOCKED_ACCOUNT", f"حساب {u.username} قفل است."))
            if active_admins == 0:
                findings.append(("Critical", "NO_ACTIVE_ADMIN", "هیچ Administrator فعالی وجود ندارد."))
            for role in roles:
                codes = {perms[rp.permission_id] for rp in s.query(RolePermission).filter_by(role_id=role.id, granted=True).all() if rp.permission_id in perms}
                manage_codes = [c for c in codes if c.endswith(".manage")]
                for code in manage_codes:
                    base = code[:-7] + ".view"
                    if base not in codes and base in perms.values():
                        findings.append(("Low", "RBAC_GAP", f"نقش {role.name} مجوز {code} دارد ولی {base} را ندارد."))
            failed = s.query(SecurityEvent).filter(SecurityEvent.success.is_(False)).count()
            if failed >= 10:
                findings.append(("High", "FAILED_SECURITY_EVENTS", f"تعداد رویدادهای امنیتی ناموفق: {failed}"))
        return findings

    def performance_scan(self):
        with SessionLocal() as s:
            rows = s.query(PerformanceMetric).order_by(PerformanceMetric.created_at.desc()).limit(500).all()
            by_name = {}
            for r in rows:
                by_name.setdefault(r.metric_name, []).append(float(r.duration_ms or 0))
            summary = []
            for name, vals in by_name.items():
                summary.append({"metric": name, "count": len(vals), "avg_ms": round(sum(vals)/len(vals), 2), "max_ms": round(max(vals), 2), "slow": sum(1 for v in vals if v >= 500)})
            summary.sort(key=lambda x: (x["max_ms"], x["avg_ms"]), reverse=True)
            return summary

    def index_status(self):
        with engine.begin() as conn:
            rows = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
            existing = {r[0] for r in rows}
        return [{"name": n, "table": t, "columns": ", ".join(cols), "status": "OK" if n in existing else "Missing"} for n, t, cols in RECOMMENDED_INDEXES]

    def apply_indexes(self, actor="system"):
        created = 0
        with engine.begin() as conn:
            tables = {r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            for name, table, columns in RECOMMENDED_INDEXES:
                if table not in tables:
                    continue
                cols = {r[1] for r in conn.exec_driver_sql(f'PRAGMA table_info("{table}")').fetchall()}
                if not all(c in cols for c in columns):
                    continue
                before = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='index' AND name=?", (name,)).fetchone()
                if not before:
                    quoted = ", ".join(f'"{c}"' for c in columns)
                    conn.exec_driver_sql(f'CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" ({quoted})')
                    created += 1
        with SessionLocal() as s:
            s.add(AuditLog(actor=actor, username=actor, action="SECURITY_PERFORMANCE_INDEXES", entity="Database", details=f"created={created}"))
            s.commit()
        return created

    def optimize(self, actor="system"):
        with engine.begin() as conn:
            conn.exec_driver_sql("PRAGMA optimize")
        created = self.apply_indexes(actor)
        return created

    def snapshot(self, actor="system"):
        security = self.security_scan()
        perf = self.performance_scan()
        indexes = self.index_status()
        score = max(0, 100 - sum(20 if x[0] == "Critical" else 10 if x[0] == "High" else 4 if x[0] == "Medium" else 1 for x in security))
        slow = sum(x["slow"] for x in perf)
        missing_indexes = sum(1 for x in indexes if x["status"] == "Missing")
        notes = f"security={score}; findings={len(security)}; slow={slow}; missing_indexes={missing_indexes}"
        with SessionLocal() as s:
            s.add(SecurityPerformanceSnapshot(security_score=score, finding_count=len(security), slow_operations=slow, missing_indexes=missing_indexes, notes=notes, created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="SECURITY_PERFORMANCE_SNAPSHOT", entity="SecurityPerformanceSnapshot", details=notes))
            s.commit()
        return {"security_score": score, "findings": security, "performance": perf, "indexes": indexes, "slow": slow, "missing_indexes": missing_indexes}
