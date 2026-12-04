from datetime import datetime
from sqlalchemy import func
from app.db.models import (
    SessionLocal, CommercialDocument, CommercialLine, BusinessPartner,
    Product, Warehouse, StockMovement, JournalEntry, JournalLine,
    FinanceAccount, AuditLog,
)
from app.services.inventory_service import InventoryService
from app.services.fiscal_period_service import FiscalPeriodService


class InventoryFinancialService:
    """Financial bridge for inventory valuation, COGS and profitability.

    Phase 62 deliberately keeps the existing accounting entries intact. When
    actual inventory costing differs from the basic purchase-price COGS already
    posted by the commercial module, the service can post an idempotent
    adjustment entry instead of duplicating COGS.
    """

    def __init__(self):
        self.inventory = InventoryService()

    def _account(self, session, code):
        account = session.query(FinanceAccount).filter_by(code=code, is_active=True).first()
        if not account:
            raise ValueError(f"حساب مالی با کد {code} تعریف نشده است.")
        return account

    def profitability(self, method="FIFO"):
        """Return profitability by product/customer/warehouse for issued sales invoices."""
        cost_by_ref = {}
        for item in self.inventory.sales_cogs(method):
            ref = item["movement"].reference
            cost_by_ref.setdefault(ref, 0)
            cost_by_ref[ref] += int(item["cost"] or 0)

        rows = []
        with SessionLocal() as s:
            docs = s.query(CommercialDocument).filter_by(document_type="SalesInvoice").order_by(CommercialDocument.id.desc()).all()
            for doc in docs:
                partner = s.get(BusinessPartner, doc.partner_id)
                lines = s.query(CommercialLine).filter_by(document_id=doc.id).all()
                for line in lines:
                    if not line.product_id:
                        continue
                    product = s.get(Product, line.product_id)
                    warehouse = s.get(Warehouse, line.warehouse_id) if line.warehouse_id else None
                    gross = int(line.line_total or (line.quantity * line.unit_price))
                    discount_share = int(round((doc.discount or 0) * gross / doc.subtotal)) if doc.subtotal else 0
                    revenue = max(0, gross - discount_share)
                    # In the current commercial model one invoice normally has one
                    # inventory line; allocate the document COGS proportionally when
                    # a future multi-line invoice is encountered.
                    doc_cogs = int(cost_by_ref.get(doc.document_no, 0))
                    total_line_gross = sum(int(x.line_total or (x.quantity * x.unit_price)) for x in lines if x.product_id)
                    cogs = int(round(doc_cogs * gross / total_line_gross)) if total_line_gross else 0
                    margin = revenue - cogs
                    rows.append({
                        "document": doc,
                        "partner": partner,
                        "product": product,
                        "warehouse": warehouse,
                        "quantity": int(line.quantity or 0),
                        "revenue": revenue,
                        "cogs": cogs,
                        "margin": margin,
                        "margin_pct": round((margin / revenue) * 100, 2) if revenue else 0,
                    })
        return rows

    def profitability_summary(self, method="FIFO"):
        rows = self.profitability(method)
        return {
            "revenue": sum(x["revenue"] for x in rows),
            "cogs": sum(x["cogs"] for x in rows),
            "margin": sum(x["margin"] for x in rows),
            "margin_pct": round(sum(x["margin"] for x in rows) / sum(x["revenue"] for x in rows) * 100, 2) if sum(x["revenue"] for x in rows) else 0,
            "rows": len(rows),
        }

    def costing_adjustments(self, method="FIFO"):
        """Compare posted SalesCost journals with actual inventory costing."""
        actual = {}
        for item in self.inventory.sales_cogs(method):
            actual.setdefault(item["movement"].reference, 0)
            actual[item["movement"].reference] += int(item["cost"] or 0)
        result = []
        with SessionLocal() as s:
            docs = s.query(CommercialDocument).filter_by(document_type="SalesInvoice").order_by(CommercialDocument.id.desc()).all()
            for doc in docs:
                entry = s.query(JournalEntry).filter_by(source_type="SalesCost", source_id=doc.id).first()
                posted = 0
                if entry:
                    posted = int(s.query(func.coalesce(func.sum(JournalLine.debit), 0)).filter_by(entry_id=entry.id).scalar() or 0)
                real = int(actual.get(doc.document_no, 0))
                delta = real - posted
                result.append((doc, posted, real, delta))
        return result

    def post_costing_adjustments(self, method="FIFO", actor="system"):
        """Post only the delta between actual costing and already-posted COGS."""
        adjustments = self.costing_adjustments(method)
        posted_count = 0
        skipped = 0
        with SessionLocal() as s:
            for doc, posted, real, delta in adjustments:
                if delta == 0:
                    skipped += 1
                    continue
                source_type = "InventoryCostAdjustment"
                if s.query(JournalEntry).filter_by(source_type=source_type, source_id=doc.id).first():
                    skipped += 1
                    continue
                try:
                    FiscalPeriodService().ensure_date_open(datetime.utcnow(), session=s)
                    cogs = self._account(s, "5100")
                    inventory = self._account(s, "1200")
                    entry_no = f"ICADJ-{datetime.utcnow():%Y%m%d%H%M%S%f}"
                    entry = JournalEntry(
                        entry_no=entry_no,
                        description=f"تعدیل بهای تمام‌شده {doc.document_no} ({method})",
                        status="Posted",
                        created_by=actor,
                        source_type=source_type,
                        source_id=doc.id,
                    )
                    s.add(entry); s.flush()
                    if delta > 0:
                        debit, credit = delta, 0
                        inv_debit, inv_credit = 0, delta
                    else:
                        debit, credit = 0, -delta
                        inv_debit, inv_credit = -delta, 0
                    s.add_all([
                        JournalLine(entry_id=entry.id, account_id=cogs.id, debit=debit, credit=credit, memo="تعدیل بهای تمام‌شده"),
                        JournalLine(entry_id=entry.id, account_id=inventory.id, debit=inv_debit, credit=inv_credit, memo="تعدیل موجودی کالا"),
                    ])
                    s.add(AuditLog(actor=actor, username=actor, action="INVENTORY_COST_ADJUSTMENT",
                                   entity="JournalEntry", details=f"{entry_no} invoice={doc.document_no} delta={delta} method={method}"))
                    posted_count += 1
                except ValueError:
                    raise
            s.commit()
        return True, f"{posted_count} تعدیل حسابداری ثبت شد؛ {skipped} مورد بدون نیاز به تعدیل بود."
