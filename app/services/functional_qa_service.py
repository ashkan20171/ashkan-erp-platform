import ast
import time
from datetime import datetime
from pathlib import Path
from sqlalchemy import inspect, text
from app.db.models import (
    SessionLocal, Base, User, Role, Permission, RolePermission, AuditLog,
    FunctionalQARun, FunctionalQACheck, engine
)
from app.core.config import DB_PATH
from app.core.security import verify_password

class FunctionalQAService:
    """Non-destructive final functional smoke suite for the ERP.

    The suite validates real application services and database contracts without
    creating business transactions or calling external integrations.
    """
    def _check(self, code, area, title, fn):
        started=time.perf_counter()
        try:
            details=fn() or "OK"
            return {"code":code,"area":area,"title":title,"status":"PASS","details":str(details),"duration_ms":int((time.perf_counter()-started)*1000)}
        except Exception as exc:
            return {"code":code,"area":area,"title":title,"status":"FAIL","details":f"{type(exc).__name__}: {exc}","duration_ms":int((time.perf_counter()-started)*1000)}

    def _checks(self):
        root=Path(__file__).resolve().parents[2]
        def db():
            with engine.connect() as conn:
                return "SELECT 1 => " + str(conn.execute(text("SELECT 1")).scalar())
        def schema():
            actual=set(inspect(engine).get_table_names()); expected=set(Base.metadata.tables.keys())
            missing=sorted(expected-actual)
            if missing: raise RuntimeError("Missing tables: "+", ".join(missing))
            return f"ORM tables={len(expected)}; DB tables={len(actual)}"
        def rbac():
            with SessionLocal() as s:
                admin=s.query(User).filter_by(username="admin").first()
                if not admin: raise RuntimeError("admin user not found")
                role=s.get(Role,admin.role_id)
                if not role or role.name!="Administrator": raise RuntimeError("admin role is not Administrator")
                count=(s.query(RolePermission).filter_by(role_id=role.id,granted=True).count())
                if count < 10: raise RuntimeError(f"Administrator permissions unexpectedly low: {count}")
                return f"admin role={role.name}; granted permissions={count}"
        def security_hash():
            with SessionLocal() as s:
                admin=s.query(User).filter_by(username="admin").first()
                if not admin or not admin.password_hash: raise RuntimeError("admin password hash missing")
                if len(admin.password_hash) < 20: raise RuntimeError("password hash looks invalid")
                return "admin password hash present (password not tested)"
        def modules():
            from app.services.enterprise_service import EnterpriseService
            from app.services.finance_service import FinanceService
            from app.services.commerce_service import CommerceService
            from app.services.inventory_service import InventoryService
            from app.services.bi_analytics_service import BIAnalyticsService
            from app.services.enterprise_reporting_service import EnterpriseReportingService
            from app.services.integration_hub_service import IntegrationHubService
            from app.services.enterprise_workflow_service import EnterpriseWorkflowService
            from app.services.backup_disaster_recovery_service import BackupDisasterRecoveryService
            services=[EnterpriseService(),FinanceService(),CommerceService(),InventoryService(),BIAnalyticsService(),EnterpriseReportingService(),IntegrationHubService(),EnterpriseWorkflowService(),BackupDisasterRecoveryService()]
            return f"instantiated {len(services)} critical services"
        def dashboards():
            from app.services.enterprise_service import EnterpriseService
            from app.services.bi_analytics_service import BIAnalyticsService
            from app.services.integration_hub_service import IntegrationHubService
            from app.services.enterprise_workflow_service import EnterpriseWorkflowService
            from app.services.compliance_audit_service import ComplianceAuditService
            results={
                "enterprise":EnterpriseService().health(),
                "bi":BIAnalyticsService().dashboard(30),
                "integration":IntegrationHubService().dashboard(),
                "workflow":EnterpriseWorkflowService().overview(),
                "compliance":ComplianceAuditService().dashboard(30),
            }
            return "critical dashboards returned successfully: "+", ".join(results.keys())
        def source_scan():
            files=list((root/"app").rglob("*.py"))+[root/"run.py"]
            errors=[]
            for f in files:
                try: ast.parse(f.read_text(encoding="utf-8"),filename=str(f))
                except Exception as exc: errors.append(f"{f.relative_to(root)}: {exc}")
            if errors: raise RuntimeError("AST errors: "+" | ".join(errors[:5]))
            return f"parsed {len(files)} Python files"
        def db_integrity():
            if not Path(DB_PATH).exists(): raise RuntimeError("Database not found")
            import sqlite3
            with sqlite3.connect(str(DB_PATH)) as conn:
                result=conn.execute("PRAGMA integrity_check").fetchone()[0]
            if result!="ok": raise RuntimeError(result)
            return "PRAGMA integrity_check=ok"
        def audit_contract():
            with SessionLocal() as s:
                cols={c["name"] for c in inspect(engine).get_columns("audit_logs")}
                required={"actor","username","action","entity","details"}
                missing=sorted(required-cols)
                if missing: raise RuntimeError("AuditLog missing columns: "+", ".join(missing))
                return "AuditLog contract is compatible with current services"
        return [
            self._check("DB-001","Core","Database connectivity",db),
            self._check("DB-002","Core","ORM schema contract",schema),
            self._check("DB-003","Core","SQLite integrity",db_integrity),
            self._check("SEC-001","Security","Administrator RBAC",rbac),
            self._check("SEC-002","Security","Password hash contract",security_hash),
            self._check("SEC-003","Security","Audit log contract",audit_contract),
            self._check("MOD-001","Modules","Critical service initialization",modules),
            self._check("MOD-002","Modules","Critical dashboard smoke tests",dashboards),
            self._check("QA-001","Quality","Python source parse",source_scan),
        ]

    def run(self, actor="system", persist=True):
        started=time.perf_counter(); checks=self._checks()
        passed=sum(x["status"]=="PASS" for x in checks); failed=sum(x["status"]=="FAIL" for x in checks)
        score=round(passed/len(checks)*100) if checks else 0
        status="PASS" if failed==0 else ("PASS_WITH_WARNINGS" if score>=80 else "FAIL")
        result={"status":status,"score":score,"passed":passed,"failed":failed,"skipped":0,"duration_ms":int((time.perf_counter()-started)*1000),"checked_at":datetime.now().isoformat(timespec="seconds"),"checks":checks}
        if persist:
            with SessionLocal() as s:
                run=FunctionalQARun(run_no="FQA-"+datetime.now().strftime("%Y%m%d%H%M%S%f"),status=status,score=score,passed=passed,failed=failed,skipped=0,duration_ms=result["duration_ms"],created_by=actor)
                s.add(run); s.flush()
                for c in checks:
                    s.add(FunctionalQACheck(run_id=run.id,code=c["code"],area=c["area"],title=c["title"],status=c["status"],details=c["details"],duration_ms=c["duration_ms"]))
                s.add(AuditLog(actor=actor,username=actor,action="FINAL_FUNCTIONAL_QA_RUN",entity="FunctionalQARun",details=f"status={status}; score={score}; passed={passed}; failed={failed}"))
                s.commit()
                result["run_id"]=run.id; result["run_no"]=run.run_no
        return result

    def history(self,limit=30):
        with SessionLocal() as s:
            return s.query(FunctionalQARun).order_by(FunctionalQARun.id.desc()).limit(limit).all()

    def checks(self,run_id):
        with SessionLocal() as s:
            return s.query(FunctionalQACheck).filter_by(run_id=run_id).order_by(FunctionalQACheck.id).all()
