import ast
import importlib
import json
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import DB_PATH
from app.core.version import APP_PHASE, APP_VERSION
from app.db.models import Base, SessionLocal, User, RolePermission, engine


class RegressionTestService:
    """Phase 125: deterministic, non-destructive automated regression suite."""

    GROUPS = ("Core", "Security", "Finance", "Commercial", "Operations", "Enterprise")

    def _check(self, code, group, title, fn):
        started = time.perf_counter()
        try:
            details = fn() or "OK"
            return {"code": code, "group": group, "title": title, "status": "PASS",
                    "details": str(details), "duration_ms": int((time.perf_counter() - started) * 1000)}
        except Exception as exc:
            return {"code": code, "group": group, "title": title, "status": "FAIL",
                    "details": self._error(exc), "duration_ms": int((time.perf_counter() - started) * 1000)}

    @staticmethod
    def _error(exc):
        if isinstance(exc, SQLAlchemyError):
            return f"DatabaseError: {type(exc).__name__}: {exc}"
        return f"{type(exc).__name__}: {exc}"

    def _suite(self):
        root = Path(__file__).resolve().parents[2]

        def source_regression():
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

        def release_regression():
            data = json.loads((root / "RELEASE_VERSION.json").read_text(encoding="utf-8"))
            if data.get("version") != APP_VERSION or int(data.get("phase")) != APP_PHASE:
                raise RuntimeError(f"release mismatch: {data}")
            if data.get("ships_with_database") is not False:
                raise RuntimeError("live database must not be packaged")
            return f"{APP_VERSION} / Phase {APP_PHASE}"

        def db_contract():
            with engine.connect() as conn:
                if conn.execute(text("SELECT 1")).scalar() != 1:
                    raise RuntimeError("SELECT 1 failed")
            actual = set(inspect(engine).get_table_names())
            missing = sorted(set(Base.metadata.tables) - actual)
            if missing:
                raise RuntimeError("missing tables: " + ", ".join(missing[:8]))
            return f"database online; ORM tables={len(Base.metadata.tables)}"

        def transaction_safety():
            with engine.connect() as conn:
                tx = conn.begin()
                try:
                    value = conn.execute(text("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")).scalar()
                    if not value:
                        raise RuntimeError("no application tables found")
                finally:
                    tx.rollback()
            return "begin/read/rollback passed without business writes"

        def auth_rbac():
            with SessionLocal() as session:
                admin = session.query(User).filter_by(username="admin").first()
                if not admin:
                    raise RuntimeError("admin user not found")
                if not admin.role_id:
                    raise RuntimeError("admin role is missing")
                count = session.query(RolePermission).filter_by(role_id=admin.role_id, granted=True).count()
                if count < 10:
                    raise RuntimeError(f"administrator permissions unexpectedly low: {count}")
                return f"admin role_id={admin.role_id}; granted={count}"

        def critical_imports():
            modules = [
                "app.services.auth_service", "app.services.finance_service", "app.services.commerce_service",
                "app.services.inventory_service", "app.services.manufacturing_service", "app.services.crm_service",
                "app.services.hr_service", "app.services.enterprise_workflow_service", "app.services.enterprise_reporting_service",
                "app.services.backup_disaster_recovery_service", "app.services.regression_test_service",
            ]
            failed = []
            for name in modules:
                try:
                    importlib.import_module(name)
                except Exception as exc:
                    failed.append(f"{name}: {self._error(exc)}")
            if failed:
                raise RuntimeError("imports failed: " + " | ".join(failed[:5]))
            return f"imported {len(modules)} critical services"

        def core_services():
            from app.services.finance_service import FinanceService
            from app.services.commerce_service import CommerceService
            from app.services.inventory_service import InventoryService
            services = [FinanceService(), CommerceService(), InventoryService()]
            return f"initialized {len(services)} core business services"

        def finance_contract():
            from app.services.finance_service import FinanceService
            service = FinanceService()
            for name in ("dashboard", "list_accounts"):
                if not callable(getattr(service, name, None)):
                    raise RuntimeError(f"FinanceService.{name} contract missing")
            return "FinanceService public contracts present"

        def commercial_contract():
            from app.services.commerce_service import CommerceService
            service = CommerceService()
            methods = [x for x in ("dashboard", "create_sales_invoice", "create_purchase_invoice") if hasattr(service, x)]
            if not methods:
                raise RuntimeError("CommerceService public contracts missing")
            return f"CommerceService contracts={len(methods)}"

        def inventory_contract():
            from app.services.inventory_service import InventoryService
            service = InventoryService()
            methods = [x for x in ("dashboard", "stock_summary", "products") if callable(getattr(service, x, None))]
            if not methods:
                raise RuntimeError("InventoryService public contracts missing")
            return f"InventoryService contracts={len(methods)}"

        def enterprise_contract():
            modules = [
                ("app.services.crm_service", "CRMService"),
                ("app.services.hr_service", "HRService"),
                ("app.services.enterprise_workflow_service", "EnterpriseWorkflowService"),
                ("app.services.enterprise_reporting_service", "EnterpriseReportingService"),
                ("app.services.backup_disaster_recovery_service", "BackupDisasterRecoveryService"),
            ]
            failures = []
            for module, cls_name in modules:
                try:
                    cls = getattr(importlib.import_module(module), cls_name)
                    cls()
                except Exception as exc:
                    failures.append(f"{cls_name}: {self._error(exc)}")
            if failures:
                raise RuntimeError("enterprise services failed: " + " | ".join(failures))
            return f"initialized {len(modules)} enterprise services"

        def ui_contract():
            source = (root / "app" / "ui" / "main_window.py").read_text(encoding="utf-8")
            required = ["build_allowed_pages", "functional_qa_page", "stability_qa_page", "ux_ui_page"]
            missing = [name for name in required if f"def {name}(" not in source]
            if missing:
                raise RuntimeError("missing UI methods: " + ", ".join(missing))
            return f"MainWindow UI contracts={len(required)}"

        return [
            self._check("CORE-001", "Core", "Python source regression scan", source_regression),
            self._check("CORE-002", "Core", "Release metadata contract", release_regression),
            self._check("CORE-003", "Core", "Database and ORM contract", db_contract),
            self._check("CORE-004", "Core", "Transaction safety probe", transaction_safety),
            self._check("SEC-001", "Security", "Authentication/RBAC regression", auth_rbac),
            self._check("SEC-002", "Security", "Critical service imports", critical_imports),
            self._check("FIN-001", "Finance", "Finance service contract", finance_contract),
            self._check("COM-001", "Commercial", "Commercial service contract", commercial_contract),
            self._check("OPS-001", "Operations", "Inventory service contract", inventory_contract),
            self._check("ENT-001", "Enterprise", "Enterprise service initialization", enterprise_contract),
            self._check("ENT-002", "Enterprise", "Critical UI regression contracts", ui_contract),
        ]

    def run(self, groups=None):
        allowed = set(groups or self.GROUPS)
        checks = [x for x in self._suite() if x["group"] in allowed]
        passed = sum(x["status"] == "PASS" for x in checks)
        failed = sum(x["status"] == "FAIL" for x in checks)
        score = round(passed / len(checks) * 100) if checks else 0
        status = "PASS" if failed == 0 else ("PASS_WITH_WARNINGS" if score >= 80 else "FAIL")
        return {
            "status": status, "score": score, "passed": passed, "failed": failed,
            "checked_at": datetime.now().isoformat(timespec="seconds"), "groups": sorted(allowed),
            "checks": checks,
        }
