import ast
import json
import time
import traceback
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.db.models import Base, SessionLocal, engine, AuditLog
from app.core.config import DB_PATH
from app.core.version import APP_VERSION, APP_PHASE


class StabilityService:
    """Phase 124: non-destructive regression and stability checks.

    Focuses on safe runtime contracts, transaction boundaries, service imports,
    exception normalization, and release consistency. It never creates or
    modifies business transactions.
    """

    def _run_check(self, code, area, title, fn):
        started = time.perf_counter()
        try:
            details = fn() or "OK"
            return {
                "code": code, "area": area, "title": title, "status": "PASS",
                "details": str(details),
                "duration_ms": int((time.perf_counter() - started) * 1000),
            }
        except Exception as exc:
            return {
                "code": code, "area": area, "title": title, "status": "FAIL",
                "details": self._safe_error(exc),
                "duration_ms": int((time.perf_counter() - started) * 1000),
            }

    @staticmethod
    def _safe_error(exc):
        if isinstance(exc, SQLAlchemyError):
            return f"DatabaseError: {type(exc).__name__}: {exc}"
        return f"{type(exc).__name__}: {exc}"

    def _checks(self):
        root = Path(__file__).resolve().parents[2]

        def release_contract():
            meta = root / "RELEASE_VERSION.json"
            if not meta.exists():
                raise RuntimeError("RELEASE_VERSION.json not found")
            data = json.loads(meta.read_text(encoding="utf-8"))
            if data.get("version") != APP_VERSION or int(data.get("phase")) != APP_PHASE:
                raise RuntimeError(f"release metadata mismatch: {data}")
            if data.get("ships_with_database") is not False:
                raise RuntimeError("release must not ship the live database")
            return f"release={APP_VERSION}; phase={APP_PHASE}; database packaged=false"

        def source_compile():
            files = list((root / "app").rglob("*.py")) + list((root / "qa").rglob("*.py")) + [root / "run.py"]
            bad = []
            for path in files:
                try:
                    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                except Exception as exc:
                    bad.append(f"{path.relative_to(root)}: {exc}")
            if bad:
                raise RuntimeError("AST errors: " + " | ".join(bad[:5]))
            return f"parsed {len(files)} Python files"

        def db_contract():
            with engine.connect() as conn:
                if conn.execute(text("SELECT 1")).scalar() != 1:
                    raise RuntimeError("SELECT 1 failed")
            actual = set(inspect(engine).get_table_names())
            expected = set(Base.metadata.tables.keys())
            missing = sorted(expected - actual)
            if missing:
                raise RuntimeError("missing ORM tables: " + ", ".join(missing[:10]))
            return f"database online; ORM tables={len(expected)}"

        def transaction_probe():
            # A real transaction boundary test without touching application data.
            with engine.connect() as conn:
                trans = conn.begin()
                try:
                    value = conn.execute(text("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")).scalar()
                    if value is None or value < 1:
                        raise RuntimeError("transaction read returned invalid value")
                finally:
                    trans.rollback()
            return "transaction begin/read/rollback completed safely"

        def session_probe():
            with SessionLocal() as session:
                session.execute(text("SELECT 1"))
                if session.in_transaction():
                    session.rollback()
            return "session open/query/rollback lifecycle is healthy"

        def critical_imports():
            modules = [
                "app.services.auth_service",
                "app.services.finance_service",
                "app.services.commerce_service",
                "app.services.inventory_service",
                "app.services.manufacturing_service",
                "app.services.hr_service",
                "app.services.crm_service",
                "app.services.enterprise_workflow_service",
                "app.services.enterprise_reporting_service",
                "app.services.backup_disaster_recovery_service",
                "app.services.data_integrity_service",
                "app.services.production_readiness_service",
                "app.services.functional_qa_service",
            ]
            import importlib
            failed = []
            for name in modules:
                try:
                    importlib.import_module(name)
                except Exception as exc:
                    failed.append(f"{name}: {self._safe_error(exc)}")
            if failed:
                raise RuntimeError("critical imports failed: " + " | ".join(failed[:5]))
            return f"imported {len(modules)} critical services"

        def core_services():
            from app.services.enterprise_service import EnterpriseService
            from app.services.finance_service import FinanceService
            from app.services.commerce_service import CommerceService
            from app.services.inventory_service import InventoryService
            from app.services.data_integrity_service import DataIntegrityService
            from app.services.backup_disaster_recovery_service import BackupDisasterRecoveryService
            services = [EnterpriseService(), FinanceService(), CommerceService(), InventoryService(), DataIntegrityService(), BackupDisasterRecoveryService()]
            return f"instantiated {len(services)} core services"

        def db_integrity():
            if not Path(DB_PATH).exists():
                raise RuntimeError("database not found")
            import sqlite3
            with sqlite3.connect(str(DB_PATH)) as conn:
                result = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise RuntimeError(result)
            return "PRAGMA integrity_check=ok"

        def audit_write_contract():
            cols = {c["name"] for c in inspect(engine).get_columns("audit_logs")}
            required = {"actor", "username", "action", "entity", "details"}
            missing = sorted(required - cols)
            if missing:
                raise RuntimeError("audit_logs missing: " + ", ".join(missing))
            return "AuditLog columns required by current services are present"

        return [
            self._run_check("REL-001", "Release", "Release metadata consistency", release_contract),
            self._run_check("SRC-001", "Source", "Python AST regression scan", source_compile),
            self._run_check("DB-001", "Database", "Database/ORM contract", db_contract),
            self._run_check("DB-002", "Database", "SQLite integrity", db_integrity),
            self._run_check("DB-003", "Database", "Transaction rollback probe", transaction_probe),
            self._run_check("DB-004", "Database", "Session lifecycle probe", session_probe),
            self._run_check("APP-001", "Runtime", "Critical service imports", critical_imports),
            self._run_check("APP-002", "Runtime", "Core service initialization", core_services),
            self._run_check("SEC-001", "Security", "AuditLog compatibility", audit_write_contract),
        ]

    def run(self, actor="system", persist=True):
        started = time.perf_counter()
        checks = self._checks()
        passed = sum(c["status"] == "PASS" for c in checks)
        failed = sum(c["status"] == "FAIL" for c in checks)
        score = round(passed / len(checks) * 100) if checks else 0
        status = "PASS" if failed == 0 else ("PASS_WITH_WARNINGS" if score >= 80 else "FAIL")
        result = {
            "status": status, "score": score, "passed": passed, "failed": failed,
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "duration_ms": int((time.perf_counter() - started) * 1000),
            "checks": checks,
        }
        if persist:
            try:
                with SessionLocal() as session:
                    session.add(AuditLog(
                        actor=actor, username=actor, action="STABILITY_QA_RUN",
                        entity="StabilityService",
                        details=f"status={status}; score={score}; passed={passed}; failed={failed}",
                    ))
                    session.commit()
            except Exception as exc:
                result["audit_warning"] = self._safe_error(exc)
        return result

    @staticmethod
    def recovery_hint(error):
        if isinstance(error, SQLAlchemyError):
            return "Rollback the active transaction/session, reopen a fresh SessionLocal, then retry the operation."
        return "Capture the exception context, keep the current business transaction unchanged, and retry only after the failing dependency is healthy."
