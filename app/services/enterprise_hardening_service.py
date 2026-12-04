import json
import shutil
import sqlite3
import time
import traceback
from datetime import datetime
from pathlib import Path
from sqlalchemy import inspect, text
from app.core.config import DB_PATH, DATA_DIR, BACKUP_DIR
from app.db.models import SessionLocal, Base, AuditLog, SystemHealthSnapshot, SystemBackupRecord, SystemErrorLog, PerformanceMetric, engine

class EnterpriseHardeningService:
    def diagnostics(self):
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        missing = [t.name for t in Base.metadata.sorted_tables if t.name not in tables]
        db_size = Path(DB_PATH).stat().st_size if Path(DB_PATH).exists() else 0
        integrity = self.integrity_checks()
        backup = self.latest_backup()
        score = 100
        if missing: score -= min(35, len(missing) * 5)
        if not integrity["ok"]: score -= 25
        if not backup: score -= 20
        elif backup["integrity_status"] != "Verified": score -= 15
        return {
            "health_score": max(score, 0), "database_status": "OK" if not missing else "MISSING TABLES",
            "integrity_status": "OK" if integrity["ok"] else "ISSUES",
            "backup_status": backup["integrity_status"] if backup else "NO BACKUP",
            "table_count": len(tables), "orm_tables": len(Base.metadata.tables),
            "missing_tables": missing, "db_size_mb": round(db_size/1024/1024, 2),
            "integrity": integrity, "latest_backup": backup
        }

    def integrity_checks(self):
        checks=[]
        ok=True
        with engine.connect() as conn:
            for table, column in [("users","role_id"),("role_permissions","role_id"),("role_permissions","permission_id")]:
                try:
                    count=conn.execute(text(f'SELECT COUNT(*) FROM "{table}" WHERE "{column}" IS NULL')).scalar()
                    passed = not count
                    ok = ok and passed
                    checks.append({"check": f"{table}.{column}", "status": "OK" if passed else f"{count} NULL"})
                except Exception as exc:
                    ok=False; checks.append({"check": f"{table}.{column}", "status": f"ERROR: {exc}"})
        return {"ok": ok, "checks": checks}

    def create_backup(self, actor="system"):
        BACKUP_DIR.mkdir(exist_ok=True)
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        target=BACKUP_DIR/f"ashkanerp_{stamp}.db"
        src=sqlite3.connect(str(DB_PATH)); dst=sqlite3.connect(str(target))
        try:
            src.backup(dst)
        finally:
            dst.close(); src.close()
        integrity="Verified"
        try:
            check=sqlite3.connect(str(target)); result=check.execute("PRAGMA integrity_check").fetchone()[0]; check.close()
            integrity="Verified" if result=="ok" else "Failed"
        except Exception:
            integrity="Failed"
        size=round(target.stat().st_size/1024/1024,2)
        with SessionLocal() as s:
            rec=SystemBackupRecord(backup_no=f"BKP-{stamp}",file_path=str(target),file_size_mb=size,integrity_status=integrity,created_by=actor)
            s.add(rec); s.add(AuditLog(actor=actor,username=actor,action="HARDENING_BACKUP_CREATED",entity="SystemBackupRecord",details=str(target))); s.commit()
        return target, integrity

    def latest_backup(self):
        with SessionLocal() as s:
            rec=s.query(SystemBackupRecord).order_by(SystemBackupRecord.created_at.desc()).first()
            if not rec: return None
            return {"backup_no":rec.backup_no,"file_path":rec.file_path,"file_size_mb":rec.file_size_mb,"integrity_status":rec.integrity_status,"created_at":rec.created_at}

    def restore_as_copy(self, backup_path, destination):
        source=Path(backup_path); target=Path(destination)
        if not source.exists(): return False, "فایل Backup پیدا نشد."
        try:
            conn=sqlite3.connect(str(source)); result=conn.execute("PRAGMA integrity_check").fetchone()[0]; conn.close()
            if result != "ok": return False, "Backup از نظر SQLite معتبر نیست."
            shutil.copy2(source,target)
            return True, str(target)
        except Exception as exc:
            return False, str(exc)

    def snapshot(self, actor="system"):
        d=self.diagnostics()
        notes=f"Missing tables: {len(d['missing_tables'])}; integrity: {d['integrity_status']}"
        with SessionLocal() as s:
            s.add(SystemHealthSnapshot(health_score=d["health_score"],database_status=d["database_status"],integrity_status=d["integrity_status"],backup_status=d["backup_status"],table_count=d["table_count"],db_size_mb=d["db_size_mb"],notes=notes,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="HARDENING_HEALTH_SNAPSHOT",entity="SystemHealthSnapshot",details=notes)); s.commit()
        return d

    def snapshots(self, limit=30):
        with SessionLocal() as s:
            return s.query(SystemHealthSnapshot).order_by(SystemHealthSnapshot.created_at.desc()).limit(limit).all()

    def errors(self, limit=50):
        with SessionLocal() as s:
            return s.query(SystemErrorLog).order_by(SystemErrorLog.created_at.desc()).limit(limit).all()

    def record_exception(self, exc, module="", severity="Error", traceback_text=""):
        with SessionLocal() as s:
            s.add(SystemErrorLog(error_type=type(exc).__name__,message=str(exc),traceback_text=traceback_text or traceback.format_exc(),module=module,severity=severity)); s.commit()

    def record_metric(self, metric_name, duration_ms, context=""):
        with SessionLocal() as s:
            s.add(PerformanceMetric(metric_name=metric_name,duration_ms=round(duration_ms,2),context=context)); s.commit()

    def performance_summary(self, limit=100):
        with SessionLocal() as s:
            rows=s.query(PerformanceMetric).order_by(PerformanceMetric.created_at.desc()).limit(limit).all()
            if not rows: return {"count":0,"avg_ms":0,"max_ms":0,"slow":0}
            vals=[r.duration_ms for r in rows]
            return {"count":len(vals),"avg_ms":round(sum(vals)/len(vals),2),"max_ms":round(max(vals),2),"slow":sum(1 for x in vals if x>=500)}

    def clear_resolved_errors(self, actor="system"):
        with SessionLocal() as s:
            count=s.query(SystemErrorLog).filter(SystemErrorLog.resolved.is_(True)).delete(synchronize_session=False)
            s.add(AuditLog(actor=actor,username=actor,action="HARDENING_CLEAR_ERRORS",entity="SystemErrorLog",details=f"deleted={count}")); s.commit()
            return count
