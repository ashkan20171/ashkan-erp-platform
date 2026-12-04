import csv
import importlib
import json
import time
from datetime import datetime
from pathlib import Path


class ModuleQATestService:
    """Phase 126: module-by-module, non-destructive QA and test reporting."""

    MODULES = [
        ("Core", "Authentication", "app.services.auth_service", "AuthService", "profile_security"),
        ("Security", "Security", "app.services.security_service", "SecurityService", "security_performance_page"),
        ("Security", "RBAC Governance", "app.services.security_governance_service", "SecurityGovernanceService", "security_governance_page"),
        ("Finance", "Finance", "app.services.finance_service", "FinanceService", "finance_page"),
        ("Finance", "Financial Reports", "app.services.financial_reports_service", "FinancialReportsService", "financial_reports_page"),
        ("Finance", "Fiscal Periods", "app.services.fiscal_period_service", "FiscalPeriodService", "fiscal_periods_page"),
        ("Finance", "General Ledger", "app.services.general_ledger_service", "GeneralLedgerService", "general_ledger_page"),
        ("Finance", "Tax & VAT", "app.services.tax_service", "TaxService", "tax_page"),
        ("Finance", "Treasury", "app.services.treasury_service", "TreasuryService", "treasury_page"),
        ("Finance", "Accounts Receivable", "app.services.ar_service", "ARAutomationService", "accounts_receivable_page"),
        ("Finance", "Accounts Payable", "app.services.ap_service", "APAutomationService", "purchases_page"),
        ("Commercial", "Commerce", "app.services.commerce_service", "CommerceService", "sales_page"),
        ("Commercial", "CRM", "app.services.crm_service", "CRMService", "crm_page"),
        ("Commercial", "Sales & Marketing", "app.services.sales_marketing_service", "SalesMarketingService", "sales_marketing_page"),
        ("Commercial", "Partners", "app.services.commerce_service", "CommerceService", "partners_page"),
        ("Operations", "Inventory", "app.services.inventory_service", "InventoryService", "inventory_page"),
        ("Operations", "Manufacturing", "app.services.manufacturing_service", "ManufacturingService", "manufacturing_page"),
        ("Operations", "Quality", "app.services.quality_service", "QualityService", "compliance_page"),
        ("Operations", "Supplier Quality", "app.services.supplier_quality_service", "SupplierQualityService", "procurement_planning_page"),
        ("Operations", "Planning", "app.services.planning_service", "PlanningService", "planning_page"),
        ("Operations", "Procurement Planning", "app.services.procurement_planning_service", "ProcurementPlanningService", "procurement_planning_page"),
        ("Operations", "Logistics", "app.services.logistics_service", "LogisticsService", "logistics_page"),
        ("Operations", "Fulfillment", "app.services.fulfillment_service", "FulfillmentService", "fulfillment_page"),
        ("Operations", "Fleet", "app.services.fleet_service", "FleetService", "fleet_page"),
        ("Enterprise", "HR & Payroll", "app.services.hr_service", "HRService", "hr_page"),
        ("Enterprise", "Projects", "app.services.project_service", "ProjectService", "projects_page"),
        ("Enterprise", "Project Accounting", "app.services.project_accounting_service", "ProjectAccountingService", "project_accounting_page"),
        ("Enterprise", "Contracts & Legal", "app.services.contract_service", "ContractService", "contracts_page"),
        ("Enterprise", "Maintenance / EAM", "app.services.maintenance_service", "MaintenanceService", "maintenance_page"),
        ("Enterprise", "Fixed Assets", "app.services.fixed_asset_service", "FixedAssetService", "fixed_assets_page"),
        ("Enterprise", "Workflow", "app.services.workflow_automation_service", "WorkflowAutomationService", "workflow"),
        ("Enterprise", "Document Management", "app.services.document_management_service", "DocumentManagementService", "documents"),
        ("Enterprise", "Reporting", "app.services.enterprise_reporting_service", "EnterpriseReportingService", "enterprise_reporting_page"),
        ("Enterprise", "Integration Hub", "app.services.integration_hub_service", "IntegrationHubService", "integration_hub_page"),
        ("Enterprise", "Multi-Company", "app.services.multi_company_service", "MultiCompanyService", "multi_company_page"),
        ("Enterprise", "Group Consolidation", "app.services.group_consolidation_service", "GroupConsolidationService", "group_consolidation_page"),
        ("Enterprise", "Compliance & Audit", "app.services.compliance_audit_service", "ComplianceAuditService", "compliance_page"),
        ("Enterprise", "Backup & DR", "app.services.backup_disaster_recovery_service", "BackupDisasterRecoveryService", "disaster_recovery_page"),
        ("Enterprise", "Data Integrity", "app.services.data_integrity_service", "DataIntegrityService", "data_integrity_page"),
    ]

    def __init__(self, root=None):
        self.root = Path(root) if root else Path(__file__).resolve().parents[2]

    @staticmethod
    def _error(exc):
        return f"{type(exc).__name__}: {exc}"

    def _run_check(self, module, title, fn):
        started = time.perf_counter()
        try:
            details = fn() or "OK"
            return {"module": module, "title": title, "status": "PASS", "details": str(details),
                    "duration_ms": int((time.perf_counter() - started) * 1000)}
        except ModuleNotFoundError as exc:
            return {"module": module, "title": title, "status": "BLOCKED", "details": f"Environment dependency missing: {exc.name}",
                    "duration_ms": int((time.perf_counter() - started) * 1000)}
        except Exception as exc:
            return {"module": module, "title": title, "status": "FAIL", "details": self._error(exc),
                    "duration_ms": int((time.perf_counter() - started) * 1000)}

    def _module_checks(self, category, name, import_name, class_name, page_method):
        def import_check():
            module = importlib.import_module(import_name)
            if not getattr(module, class_name, None):
                raise RuntimeError(f"{class_name} not found")
            return f"imported {import_name}"

        def service_check():
            cls = getattr(importlib.import_module(import_name), class_name)
            instance = cls()
            return f"initialized {type(instance).__name__}"

        def ui_check():
            source = (self.root / "app" / "ui" / "main_window.py").read_text(encoding="utf-8")
            if f"def {page_method}(" not in source:
                raise RuntimeError(f"MainWindow.{page_method} missing")
            return f"UI contract MainWindow.{page_method} present"

        return [
            self._run_check(name, "Service import", import_check) | {"category": category, "code": f"{name}.IMPORT"},
            self._run_check(name, "Service initialization", service_check) | {"category": category, "code": f"{name}.SERVICE"},
            self._run_check(name, "UI page contract", ui_check) | {"category": category, "code": f"{name}.UI"},
        ]

    def run(self, categories=None, module_names=None):
        wanted_categories = set(categories or {x[0] for x in self.MODULES})
        wanted_modules = set(module_names or {x[1] for x in self.MODULES})
        checks = []
        for category, name, import_name, class_name, page_method in self.MODULES:
            if category in wanted_categories and name in wanted_modules:
                checks.extend(self._module_checks(category, name, import_name, class_name, page_method))
        passed = sum(x["status"] == "PASS" for x in checks)
        failed = sum(x["status"] == "FAIL" for x in checks)
        blocked = sum(x["status"] == "BLOCKED" for x in checks)
        executable = passed + failed
        score = round(passed / executable * 100) if executable else 0
        status = "FAIL" if failed else ("PASS_WITH_WARNINGS" if blocked else "PASS")
        by_category = {}
        for item in checks:
            by_category.setdefault(item["category"], {"passed": 0, "failed": 0, "blocked": 0, "total": 0})
            by_category[item["category"]]["total"] += 1
            if item["status"] == "PASS":
                by_category[item["category"]]["passed"] += 1
            elif item["status"] == "BLOCKED":
                by_category[item["category"]]["blocked"] += 1
            else:
                by_category[item["category"]]["failed"] += 1
        return {
            "status": status,
            "score": score,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "total": len(checks),
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "categories": sorted(wanted_categories),
            "module_count": len({x["module"] for x in checks}),
            "category_summary": by_category,
            "checks": checks,
        }

    def export_json(self, result, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(target)

    def export_csv(self, result, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=["category", "module", "code", "title", "status", "details", "duration_ms"])
            writer.writeheader()
            writer.writerows(result.get("checks", []))
        return str(target)
