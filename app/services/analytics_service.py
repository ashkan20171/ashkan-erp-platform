from datetime import datetime
from datetime import date, datetime, time, timedelta
from sqlalchemy import func
from app.db.models import (SessionLocal, CommercialDocument, CommercialLine, BusinessPartner,
                           Product, Warehouse, StockMovement, FinanceAccount, JournalEntry,
                           JournalLine, CommercialPayment)


class AnalyticsService:
    """Read-only management analytics based on persisted ERP transactions."""

    @staticmethod
    def _date_bounds(start_date=None, end_date=None):
        start = datetime.combine(date.fromisoformat(start_date), time.min) if start_date else None
        end = datetime.combine(date.fromisoformat(end_date), time.max) if end_date else None
        if start and end and start > end:
            raise ValueError('تاریخ شروع نباید بعد از تاریخ پایان باشد.')
        return start, end

    def dashboard(self, start_date=None, end_date=None):
        start, end = self._date_bounds(start_date, end_date)
        with SessionLocal() as s:
            docs = s.query(CommercialDocument)
            if start: docs = docs.filter(CommercialDocument.document_date >= start)
            if end: docs = docs.filter(CommercialDocument.document_date <= end)
            sales_q = docs.filter(CommercialDocument.document_type == 'SalesInvoice')
            purchase_q = docs.filter(CommercialDocument.document_type == 'PurchaseInvoice')
            sales = int(sales_q.with_entities(func.coalesce(func.sum(CommercialDocument.total), 0)).scalar() or 0)
            purchases = int(purchase_q.with_entities(func.coalesce(func.sum(CommercialDocument.total), 0)).scalar() or 0)
            receivable = int(sales_q.with_entities(func.coalesce(func.sum(CommercialDocument.total-CommercialDocument.paid_amount), 0)).scalar() or 0)
            payable = int(purchase_q.with_entities(func.coalesce(func.sum(CommercialDocument.total-CommercialDocument.paid_amount), 0)).scalar() or 0)
            sales_count = sales_q.count(); purchase_count = purchase_q.count()
            paid_receipts = s.query(func.coalesce(func.sum(CommercialPayment.amount), 0)).filter(CommercialPayment.payment_type == 'Receipt')
            paid_payments = s.query(func.coalesce(func.sum(CommercialPayment.amount), 0)).filter(CommercialPayment.payment_type == 'Payment')
            if start: paid_receipts = paid_receipts.filter(CommercialPayment.paid_at >= start); paid_payments = paid_payments.filter(CommercialPayment.paid_at >= start)
            if end: paid_receipts = paid_receipts.filter(CommercialPayment.paid_at <= end); paid_payments = paid_payments.filter(CommercialPayment.paid_at <= end)
            receipts = int(paid_receipts.scalar() or 0); payments = int(paid_payments.scalar() or 0)

            stock_rows = []
            products = s.query(Product).filter_by(is_active=True).all()
            warehouses = s.query(Warehouse).filter_by(is_active=True).all()
            for p in products:
                qty_total = 0
                for w in warehouses:
                    q = s.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter_by(product_id=p.id, warehouse_id=w.id)
                    incoming = q.filter(StockMovement.movement_type.in_(['OPENING','RECEIPT','TRANSFER_IN','RETURN'])).scalar() or 0
                    outgoing = s.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter_by(product_id=p.id, warehouse_id=w.id).filter(StockMovement.movement_type.in_(['ISSUE','TRANSFER_OUT'])).scalar() or 0
                    qty_total += int(incoming)-int(outgoing)
                stock_rows.append((p.sku, p.name, qty_total, p.min_stock, qty_total < p.min_stock))
            low_stock = [r for r in stock_rows if r[4]]

            # Best sellers from invoice lines; only finalized sales invoices are included.
            best_q = (s.query(CommercialLine.description, func.sum(CommercialLine.quantity).label('qty'),
                              func.sum(CommercialLine.line_total).label('amount'))
                      .join(CommercialDocument, CommercialDocument.id == CommercialLine.document_id)
                      .filter(CommercialDocument.document_type == 'SalesInvoice'))
            if start: best_q = best_q.filter(CommercialDocument.document_date >= start)
            if end: best_q = best_q.filter(CommercialDocument.document_date <= end)
            best = [(str(n), int(q or 0), int(a or 0)) for n,q,a in best_q.group_by(CommercialLine.description).order_by(func.sum(CommercialLine.quantity).desc()).limit(8).all()]

            # Posted journal totals provide accounting activity, not a substitute for audited profit.
            journal = s.query(func.coalesce(func.sum(JournalLine.debit),0), func.coalesce(func.sum(JournalLine.credit),0)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id).filter(JournalEntry.status == 'Posted')
            if start: journal = journal.filter(JournalEntry.entry_date >= start)
            if end: journal = journal.filter(JournalEntry.entry_date <= end)
            debit, credit = journal.one()
            recent = s.query(CommercialDocument, BusinessPartner.name).join(BusinessPartner, BusinessPartner.id == CommercialDocument.partner_id).order_by(CommercialDocument.document_date.desc()).limit(8).all()
            return {
                'sales':sales, 'purchases':purchases, 'receivable':receivable, 'payable':payable,
                'sales_count':sales_count, 'purchase_count':purchase_count, 'receipts':receipts, 'payments':payments,
                'net_cash_movement':receipts-payments, 'active_products':len(products), 'low_stock_count':len(low_stock),
                'low_stock':[(r[0],r[1],r[2],r[3]) for r in low_stock[:30]], 'best_sellers':best,
                'journal_debit':int(debit or 0), 'journal_credit':int(credit or 0),
                'recent_documents':[(d.document_no,d.document_type,d.document_date.strftime('%Y-%m-%d'),partner,d.total,d.status) for d,partner in recent]
            }
