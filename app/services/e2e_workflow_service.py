import importlib
import json
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text

from app.db.models import engine


class E2EWorkflowService:
    """Phase 127: non-destructive end-to-end business workflow readiness checks.

    This phase validates cross-module workflow contracts and database prerequisites
    without creating, changing, or deleting business transactions.
    """

    WORKFLOWS = [
        {
            "code": "C2C",
            "name": "Customer → Quote → Order → Invoice → Payment → Accounting",
            "category": "Commercial → Finance",
            "steps": [
                ("Quote / Sales document", "app.services.commerce_service", "CommerceService", "create_document"),
                ("Quote → Sales Order", "app.services.commerce_service", "CommerceService", "create_sales_order_from_quote"),
                ("Sales Order → Invoice", "app.services.commerce_service", "CommerceService", "convert_sales_order_to_invoice"),
                ("Invoice → Payment", "app.services.commerce_service", "CommerceService", "record_payment"),
                ("Receivables", "app.services.ar_service", "ARAutomationService", "record_payment"),
                ("Journal Entry", "app.services.finance_service", "FinanceService", "create_two_line_entry"),
            ],
            "tables": ["business_partners", "commercial_documents", "journal_entries"],
        },
        {
            "code": "P2P",
            "name": "Supplier → RFQ → Quote → PO → Receipt → Invoice → Payable",
            "category": "Procurement → Finance",
            "steps": [
                ("Purchase RFQ", "app.services.commerce_service", "CommerceService", "create_purchase_rfq"),
                ("Supplier Quote", "app.services.commerce_service", "CommerceService", "add_supplier_quote"),
                ("Quote → Purchase Order", "app.services.commerce_service", "CommerceService", "convert_supplier_quote_to_po"),
                ("Purchase Receipt", "app.services.commerce_service", "CommerceService", "create_purchase_receipt"),
                ("3-Way Match", "app.services.ap_service", "APAutomationService", "match_invoice"),
                ("Payables", "app.services.commerce_service", "CommerceService", "payables_aging"),
            ],
            "tables": ["business_partners", "commercial_documents", "procurement_expected_receipts"],
        },
        {
            "code": "I2C",
            "name": "Product → Inventory → Pick → Pack → Delivery → Costing",
            "category": "Inventory → Logistics",
            "steps": [
                ("Inventory Movement", "app.services.inventory_service", "InventoryService", "move"),
                ("Reservation", "app.services.inventory_service", "InventoryService", "create_reservation"),
                ("Pick Plan", "app.services.inventory_service", "InventoryService", "fifo_fefo_pick_plan"),
                ("Warehouse Task", "app.services.inventory_service", "InventoryService", "create_warehouse_task"),
                ("Pack", "app.services.inventory_service", "InventoryService", "create_pack"),
                ("Inventory Valuation", "app.services.inventory_service", "InventoryService", "inventory_valuation"),
                ("COGS / Margin", "app.services.inventory_service", "InventoryService", "gross_margin_report"),
            ],
            "tables": ["products", "warehouses", "inventory_movements"],
        },
        {
            "code": "M2S",
            "name": "Demand → MRP → Work Order → Material Issue → Production Receipt",
            "category": "Planning → Manufacturing → Inventory",
            "steps": [
                ("MRP Plan", "app.services.manufacturing_service", "ManufacturingService", "create_mrp_plan"),
                ("Work Order", "app.services.manufacturing_service", "ManufacturingService", "create_work_order"),
                ("Issue Materials", "app.services.manufacturing_service", "ManufacturingService", "issue_materials"),
                ("Shop Floor Execution", "app.services.manufacturing_service", "ManufacturingService", "finish_operation"),
                ("Production Receipt", "app.services.manufacturing_service", "ManufacturingService", "receive_production"),
                ("Inventory Costing", "app.services.inventory_service", "InventoryService", "costing_snapshot"),
            ],
            "tables": ["manufacturing_work_orders", "products", "inventory_movements"],
        },
        {
            "code": "S2F",
            "name": "Service Request → Work Order → Parts/Labor → Closure",
            "category": "After-Sales → Field Service",
            "steps": [
                ("Service Request", "app.services.field_service_service", "FieldServiceService", "create_request"),
                ("Service Work Order", "app.services.field_service_service", "FieldServiceService", "create_work_order"),
                ("Part Usage", "app.services.field_service_service", "FieldServiceService", "add_part_usage"),
                ("Activity / Labor", "app.services.field_service_service", "FieldServiceService", "add_activity"),
            ],
            "tables": ["service_requests", "service_work_orders"],
        },
    ]

    def __init__(self, root=None):
        self.root = Path(root) if root else Path(__file__).resolve().parents[2]

    @staticmethod
    def _check_method(import_name, class_name, method_name):
        module = importlib.import_module(import_name)
        cls = getattr(module, class_name, None)
        if cls is None:
            raise RuntimeError(f"{class_name} not found")
        if not callable(getattr(cls, method_name, None)):
            raise RuntimeError(f"{class_name}.{method_name} missing")
        return "method contract present"

    def _table_check(self, tables):
        inspector = inspect(engine)
        existing = set(inspector.get_table_names())
        missing = [t for t in tables if t not in existing]
        if missing:
            raise RuntimeError("Missing tables: " + ", ".join(missing))
        return f"{len(tables)} required tables present"

    def _safe_counts(self, tables):
        inspector = inspect(engine)
        existing = set(inspector.get_table_names())
        counts = {}
        with engine.connect() as conn:
            for table in tables:
                if table in existing:
                    counts[table] = int(conn.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar() or 0)
        return counts

    def run(self):
        started = time.perf_counter()
        workflows = []
        total_steps = passed_steps = failed_steps = blocked_steps = 0
        for workflow in self.WORKFLOWS:
            checks = []
            wf_status = "PASS"
            for label, module_name, class_name, method_name in workflow["steps"]:
                step_started = time.perf_counter()
                try:
                    detail = self._check_method(module_name, class_name, method_name)
                    status = "PASS"
                    passed_steps += 1
                except ModuleNotFoundError as exc:
                    status = "BLOCKED"
                    detail = f"Environment dependency missing: {exc.name}"
                    blocked_steps += 1
                    wf_status = "PASS_WITH_WARNINGS"
                except Exception as exc:
                    status = "FAIL"
                    detail = f"{type(exc).__name__}: {exc}"
                    failed_steps += 1
                    wf_status = "FAIL"
                total_steps += 1
                checks.append({
                    "label": label, "status": status, "details": detail,
                    "duration_ms": int((time.perf_counter() - step_started) * 1000),
                })
            try:
                detail = self._table_check(workflow["tables"])
                counts = self._safe_counts(workflow["tables"])
                data_status = "PASS"
            except Exception as exc:
                detail = f"{type(exc).__name__}: {exc}"
                counts = {}
                data_status = "FAIL"
                wf_status = "FAIL"
            checks.append({"label": "Database prerequisites", "status": data_status, "details": detail, "counts": counts, "duration_ms": 0})
            workflows.append({
                "code": workflow["code"], "name": workflow["name"], "category": workflow["category"],
                "status": wf_status, "checks": checks,
            })
        executable = passed_steps + failed_steps
        score = round(passed_steps / executable * 100) if executable else 0
        status = "FAIL" if failed_steps else ("PASS_WITH_WARNINGS" if blocked_steps else "PASS")
        return {
            "status": status,
            "score": score,
            "workflow_count": len(workflows),
            "total_steps": total_steps,
            "passed_steps": passed_steps,
            "failed_steps": failed_steps,
            "blocked_steps": blocked_steps,
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "duration_ms": int((time.perf_counter() - started) * 1000),
            "non_destructive": True,
            "execution_note": "This phase validates cross-module contracts and prerequisites; it does not create business transactions.",
            "workflows": workflows,
        }

    @staticmethod
    def export_json(result, path):
        target = Path(path); target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(target)
