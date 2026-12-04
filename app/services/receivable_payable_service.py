from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import SessionLocal, BusinessPartner, CommercialDocument, CommercialPayment, PaymentSchedule, PromiseToPay, CollectionAction
from app.services.commerce_service import CommerceService

class ReceivablePayableService:
    def __init__(self):
        self.commerce = CommerceService()

    def _docs(self, kind):
        doc_type = "SalesInvoice" if kind == "receivable" else "PurchaseInvoice"
        with SessionLocal() as s:
            return s.query(CommercialDocument).filter(CommercialDocument.document_type == doc_type,
                CommercialDocument.status != "Cancelled").order_by(CommercialDocument.due_date.asc(), CommercialDocument.id.desc()).all()

    def portfolio(self):
        with SessionLocal() as s:
            result = {}
            for key, typ in (("receivable","SalesInvoice"),("payable","PurchaseInvoice")):
                rows=s.query(CommercialDocument).filter(CommercialDocument.document_type==typ,
                    CommercialDocument.status!="Cancelled").all()
                open_amount=sum(max(0,int(x.total or 0)-int(x.paid_amount or 0)) for x in rows)
                overdue=0
                today=datetime.utcnow().date()
                for x in rows:
                    rem=max(0,int(x.total or 0)-int(x.paid_amount or 0)); due=(x.due_date or x.document_date).date()
                    if rem and due < today: overdue += rem
                result[key] = {"open":open_amount,"overdue":overdue,"count":sum(1 for x in rows if int(x.total or 0)-int(x.paid_amount or 0)>0)}
            result["credit_exposure"] = self.credit_exposure()
            return result

    def credit_exposure(self):
        with SessionLocal() as s:
            partners=s.query(BusinessPartner).filter(BusinessPartner.is_active==True).all()
            rows=[]
            for p in partners:
                sales=s.query(func.coalesce(func.sum(CommercialDocument.total-CommercialDocument.paid_amount),0)).filter(
                    CommercialDocument.partner_id==p.id, CommercialDocument.document_type=="SalesInvoice",
                    CommercialDocument.status!="Cancelled").scalar() or 0
                credit_notes=s.query(func.coalesce(func.sum(CommercialDocument.total),0)).filter(
                    CommercialDocument.partner_id==p.id, CommercialDocument.document_type=="SalesCreditNote").scalar() or 0
                exposure=max(0,int(sales)-int(credit_notes))
                if exposure or p.credit_limit:
                    rows.append((p, exposure, int(p.credit_limit or 0), max(0,int(p.credit_limit or 0)-exposure)))
            return sorted(rows,key=lambda x:x[1],reverse=True)

    def aging(self, kind):
        return self.commerce.receivables_aging() if kind=="receivable" else self.commerce.payables_aging()

    def create_schedule(self, document_id, installments, first_due, interval_days, actor="system", notes=""):
        try: installments=int(installments); interval_days=int(interval_days); amount_date=datetime.strptime(first_due.strip(), "%Y-%m-%d")
        except (ValueError,TypeError): return False,"تعداد اقساط، فاصله و تاریخ سررسید معتبر نیست. تاریخ را YYYY-MM-DD وارد کنید."
        if installments<=0 or interval_days<0: return False,"تعداد اقساط باید مثبت و فاصله سررسید نمی‌تواند منفی باشد."
        with SessionLocal() as s:
            d=s.get(CommercialDocument,document_id)
            if not d or d.document_type not in ("SalesInvoice","PurchaseInvoice"): return False,"فقط فاکتور فروش یا خرید قابل برنامه‌ریزی است."
            open_amount=max(0,int(d.total or 0)-int(d.paid_amount or 0))
            if open_amount<=0: return False,"فاکتور مانده قابل پرداخت ندارد."
            s.query(PaymentSchedule).filter(PaymentSchedule.document_id==d.id,PaymentSchedule.status!="Paid").delete(synchronize_session=False)
            base=open_amount//installments; rem=open_amount%installments
            for i in range(installments):
                amount=base+(1 if i<rem else 0)
                s.add(PaymentSchedule(document_id=d.id,installment_no=i+1,due_date=amount_date+timedelta(days=i*interval_days),amount=amount,notes=notes or "",created_by=actor))
            s.commit()
            return True,f"برنامه {installments} قسطی برای {d.document_no} ایجاد شد."

    def schedules(self, kind=None, partner_id=None, limit=500):
        with SessionLocal() as s:
            q=s.query(PaymentSchedule,CommercialDocument,BusinessPartner).join(CommercialDocument,PaymentSchedule.document_id==CommercialDocument.id).join(BusinessPartner,CommercialDocument.partner_id==BusinessPartner.id)
            if kind: q=q.filter(CommercialDocument.document_type==("SalesInvoice" if kind=="receivable" else "PurchaseInvoice"))
            if partner_id: q=q.filter(CommercialDocument.partner_id==int(partner_id))
            return q.order_by(PaymentSchedule.due_date.asc(),PaymentSchedule.id.asc()).limit(limit).all()

    def promises(self, kind=None, open_only=False):
        with SessionLocal() as s:
            q=s.query(PromiseToPay,CommercialDocument,BusinessPartner).join(CommercialDocument,PromiseToPay.document_id==CommercialDocument.id).join(BusinessPartner,CommercialDocument.partner_id==BusinessPartner.id)
            if kind: q=q.filter(CommercialDocument.document_type==("SalesInvoice" if kind=="receivable" else "PurchaseInvoice"))
            if open_only: q=q.filter(PromiseToPay.status=="Open")
            return q.order_by(PromiseToPay.promised_date.asc(),PromiseToPay.id.desc()).limit(500).all()

    def create_promise(self, document_id, promised_date, amount, actor="system", notes=""):
        try: dt=datetime.strptime(promised_date.strip(), "%Y-%m-%d"); amount=int(amount)
        except (ValueError,TypeError): return False,"تاریخ یا مبلغ وعده پرداخت معتبر نیست."
        if amount<=0: return False,"مبلغ وعده پرداخت باید مثبت باشد."
        with SessionLocal() as s:
            d=s.get(CommercialDocument,document_id)
            if not d or d.document_type not in ("SalesInvoice","PurchaseInvoice"): return False,"فاکتور معتبر نیست."
            remaining=max(0,int(d.total or 0)-int(d.paid_amount or 0))
            open_promises=int(s.query(func.coalesce(func.sum(PromiseToPay.amount),0)).filter(PromiseToPay.document_id==d.id,PromiseToPay.status=="Open").scalar() or 0)
            if amount>max(0,remaining-open_promises): return False,"مبلغ وعده از مانده قابل تعهد بیشتر است."
            s.add(PromiseToPay(document_id=d.id,promised_date=dt,amount=amount,notes=notes or "",created_by=actor)); s.commit()
            return True,"وعده پرداخت با موفقیت ثبت شد."

    def add_collection_action(self, document_id, action_type, result, actor="system", notes=""):
        with SessionLocal() as s:
            d=s.get(CommercialDocument,document_id)
            if not d: return False,"سند پیدا نشد."
            s.add(CollectionAction(document_id=d.id,action_type=action_type,result=result,notes=notes or "",created_by=actor)); s.commit()
            return True,"اقدام وصول/پیگیری ثبت شد."

    def actions(self, kind=None, limit=300):
        with SessionLocal() as s:
            q=s.query(CollectionAction,CommercialDocument,BusinessPartner).join(CommercialDocument,CollectionAction.document_id==CommercialDocument.id).join(BusinessPartner,CommercialDocument.partner_id==BusinessPartner.id)
            if kind: q=q.filter(CommercialDocument.document_type==("SalesInvoice" if kind=="receivable" else "PurchaseInvoice"))
            return q.order_by(CollectionAction.action_date.desc(),CollectionAction.id.desc()).limit(limit).all()

    def cash_forecast(self, days=30):
        days=max(1,int(days)); start=datetime.utcnow().date(); end=start+timedelta(days=days)
        incoming=[]; outgoing=[]
        for kind, bucket in (("receivable",incoming),("payable",outgoing)):
            for sch,d,p in self.schedules(kind):
                rem=max(0,int(sch.amount or 0)-int(sch.paid_amount or 0))
                due=sch.due_date.date()
                if rem and start<=due<=end: bucket.append({"date":due,"amount":rem,"partner":p.name,"document":d.document_no})
        for kind,bucket in (("receivable",incoming),("payable",outgoing)):
            scheduled_docs={x["document"] for x in bucket}
            for d,p,rem in self.commerce.documents("SalesInvoice" if kind=="receivable" else "PurchaseInvoice"):
                if rem and d.document_no not in scheduled_docs:
                    due=(d.due_date or d.document_date).date()
                    if start<=due<=end: bucket.append({"date":due,"amount":int(rem),"partner":p,"document":d.document_no})
        incoming.sort(key=lambda x:x["date"]); outgoing.sort(key=lambda x:x["date"])
        return {"incoming":incoming,"outgoing":outgoing,"net":sum(x["amount"] for x in incoming)-sum(x["amount"] for x in outgoing)}
