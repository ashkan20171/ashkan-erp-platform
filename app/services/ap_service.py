from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import SessionLocal, CommercialDocument, CommercialLine, BusinessPartner, SupplierInvoiceControl, SupplierInvoiceApproval, AuditLog
from app.services.commerce_service import CommerceService

class APAutomationService:
    def __init__(self):
        self.commerce = CommerceService()

    def purchase_orders(self):
        return self.commerce.documents("PurchaseOrder")

    def purchase_receipts(self):
        return self.commerce.documents("PurchaseReceipt")

    def purchase_invoices(self, open_only=False):
        with SessionLocal() as s:
            q=s.query(CommercialDocument,BusinessPartner).join(BusinessPartner,CommercialDocument.partner_id==BusinessPartner.id).filter(CommercialDocument.document_type=="PurchaseInvoice")
            if open_only: q=q.filter(CommercialDocument.status.notin_(["Paid","Cancelled"]))
            return q.order_by(CommercialDocument.id.desc()).limit(500).all()

    def _line(self, s, document_id):
        return s.query(CommercialLine).filter_by(document_id=document_id).order_by(CommercialLine.id).first()

    def create_control(self, invoice_id, po_id=None, receipt_id=None, supplier_invoice_no="", actor="system", notes=""):
        with SessionLocal() as s:
            inv=s.get(CommercialDocument, invoice_id)
            if not inv or inv.document_type!="PurchaseInvoice": return False,"فاکتور خرید معتبر نیست."
            existing=s.query(SupplierInvoiceControl).filter_by(invoice_id=invoice_id).first()
            if existing: return False,"کنترل پرداختنی برای این فاکتور قبلاً ایجاد شده است."
            po=s.get(CommercialDocument,po_id) if po_id else None
            receipt=s.get(CommercialDocument,receipt_id) if receipt_id else None
            if po and po.document_type!="PurchaseOrder": return False,"سند PO معتبر نیست."
            if receipt and receipt.document_type!="PurchaseReceipt": return False,"رسید خرید معتبر نیست."
            if po and po.partner_id!=inv.partner_id: return False,"تأمین‌کننده PO با فاکتور یکسان نیست."
            if receipt and receipt.partner_id!=inv.partner_id: return False,"تأمین‌کننده رسید با فاکتور یکسان نیست."
            il=self._line(s,inv.id); pl=self._line(s,po.id) if po else None; rl=self._line(s,receipt.id) if receipt else None
            iq=int(il.quantity or 0) if il else 0; pq=int(pl.quantity or 0) if pl else 0; rq=int(rl.quantity or 0) if rl else 0
            matched_qty=min(iq,pq or iq,rq or iq)
            po_total=int(po.total or 0) if po else 0; receipt_total=int(receipt.total or 0) if receipt else 0
            price_var=int(inv.subtotal or 0)-int(po.subtotal or 0) if po else 0
            qty_var=iq-(rq or pq or iq)
            tax_var=int(inv.tax or 0)-int(getattr(po,'tax',0) or 0) if po else 0
            variances=abs(price_var)+abs(qty_var)+abs(tax_var)
            status="Matched" if variances==0 else "Exception"
            c=SupplierInvoiceControl(invoice_id=inv.id,purchase_order_id=po.id if po else None,receipt_id=receipt.id if receipt else None,supplier_invoice_no=supplier_invoice_no.strip() or inv.document_no,received_at=datetime.utcnow(),due_date=inv.due_date,matched_quantity=matched_qty,ordered_quantity=pq,received_quantity=rq,invoice_subtotal=int(inv.subtotal or 0),po_subtotal=int(po.subtotal or 0) if po else 0,receipt_subtotal=receipt_total,price_variance=price_var,quantity_variance=qty_var,tax_variance=tax_var,match_status=status,approval_status="Pending" if status=="Exception" else "Pending",payment_status="Open",notes=notes.strip(),created_by=actor)
            s.add(c); s.flush(); s.add(AuditLog(actor=actor,username=actor,action="CREATE_AP_CONTROL",entity="SupplierInvoiceControl",details=f"invoice={inv.document_no}; status={status}")); s.commit()
            return True,f"کنترل فاکتور {inv.document_no} ایجاد شد: {status}"

    def match_invoice(self, control_id):
        with SessionLocal() as s:
            c=s.get(SupplierInvoiceControl,control_id)
            if not c: return False,"کنترل پیدا نشد."
            variance=abs(int(c.price_variance or 0))+abs(int(c.quantity_variance or 0))+abs(int(c.tax_variance or 0))
            c.match_status="Matched" if variance==0 else "Exception"
            if c.match_status=="Matched": c.approval_status="Ready"
            s.commit(); return True,c.match_status

    def approve(self, control_id, approver, note=""):
        with SessionLocal() as s:
            c=s.get(SupplierInvoiceControl,control_id)
            if not c: return False,"کنترل پیدا نشد."
            if c.match_status=="Exception": return False,"فاکتور دارای مغایرت است؛ ابتدا مغایرت را بررسی کنید."
            c.approval_status="Approved"
            s.add(SupplierInvoiceApproval(control_id=c.id,decision="Approved",approver=approver,approved_at=datetime.utcnow(),note=note.strip()))
            s.add(AuditLog(actor=approver,username=approver,action="APPROVE_SUPPLIER_INVOICE",entity="SupplierInvoiceControl",details=f"control={c.id}")); s.commit(); return True,"فاکتور تأمین‌کننده تأیید شد."

    def reject(self, control_id, approver, note=""):
        with SessionLocal() as s:
            c=s.get(SupplierInvoiceControl,control_id)
            if not c: return False,"کنترل پیدا نشد."
            c.approval_status="Rejected"
            s.add(SupplierInvoiceApproval(control_id=c.id,decision="Rejected",approver=approver,approved_at=datetime.utcnow(),note=note.strip()))
            s.commit(); return True,"فاکتور رد شد."

    def controls(self, status=None):
        with SessionLocal() as s:
            q=s.query(SupplierInvoiceControl,CommercialDocument,BusinessPartner).join(CommercialDocument, SupplierInvoiceControl.invoice_id==CommercialDocument.id).join(BusinessPartner,CommercialDocument.partner_id==BusinessPartner.id)
            if status: q=q.filter(SupplierInvoiceControl.match_status==status)
            return q.order_by(SupplierInvoiceControl.id.desc()).limit(500).all()

    def dashboard(self):
        with SessionLocal() as s:
            rows=s.query(SupplierInvoiceControl).all()
            return {"total":len(rows),"matched":sum(1 for x in rows if x.match_status=="Matched"),"exceptions":sum(1 for x in rows if x.match_status=="Exception"),"approved":sum(1 for x in rows if x.approval_status=="Approved"),"pending":sum(1 for x in rows if x.approval_status in ("Pending","Ready")),"open_amount":int(s.query(func.coalesce(func.sum(CommercialDocument.total-CommercialDocument.paid_amount),0)).filter(CommercialDocument.document_type=="PurchaseInvoice",CommercialDocument.status!="Cancelled").scalar() or 0)}

    def payment_ready(self):
        with SessionLocal() as s:
            return s.query(SupplierInvoiceControl,CommercialDocument,BusinessPartner).join(CommercialDocument,SupplierInvoiceControl.invoice_id==CommercialDocument.id).join(BusinessPartner,CommercialDocument.partner_id==BusinessPartner.id).filter(SupplierInvoiceControl.approval_status=="Approved",CommercialDocument.paid_amount<CommercialDocument.total).order_by(CommercialDocument.due_date.asc()).all()

    def payment_queue(self, days=30):
        end=datetime.utcnow()+timedelta(days=max(1,int(days)))
        rows=[]
        for c,d,p in self.payment_ready():
            due=d.due_date or d.document_date
            if due<=end: rows.append((c,d,p,max(0,int(d.total or 0)-int(d.paid_amount or 0))))
        return rows
