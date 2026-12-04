from datetime import datetime, timedelta
from sqlalchemy import func, or_, and_
from app.db.models import SessionLocal, TaxCode, TaxTransaction, TaxExemption, TaxReturn, CommercialDocument, BusinessPartner, AuditLog

class TaxService:
    """Phase 97 — VAT/tax rules, exemptions, transaction ledger and returns."""
    def codes(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(TaxCode)
            if active_only: q=q.filter(TaxCode.active == True)
            return q.order_by(TaxCode.code.asc()).all()

    def create_code(self, code, name, rate, tax_type, recoverable_pct, actor):
        try: rate=int(rate); recoverable_pct=int(recoverable_pct)
        except: return False,"نرخ و درصد قابل استرداد باید عدد باشند."
        if not code.strip() or rate<0 or recoverable_pct<0 or recoverable_pct>100: return False,"اطلاعات Tax Code معتبر نیست."
        with SessionLocal() as s:
            if s.query(TaxCode).filter(func.lower(TaxCode.code)==code.strip().lower()).first(): return False,"این Tax Code قبلاً وجود دارد."
            s.add(TaxCode(code=code.strip(),name=name.strip(),rate=rate,tax_type=tax_type or "VAT",recoverable_pct=recoverable_pct,active=True))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_TAX_CODE",entity="TaxCode",details=code.strip()))
            s.commit(); return True,"Tax Code با موفقیت ایجاد شد."

    def set_code_active(self, code_id, active, actor):
        with SessionLocal() as s:
            c=s.get(TaxCode,code_id)
            if not c:return False,"Tax Code پیدا نشد."
            c.active=bool(active); s.add(AuditLog(actor=actor,username=actor,action="UPDATE_TAX_CODE",entity="TaxCode",details=f"{c.code} active={active}")); s.commit(); return True,"وضعیت Tax Code به‌روزرسانی شد."

    def exemptions(self):
        with SessionLocal() as s:
            return s.query(TaxExemption,BusinessPartner,TaxCode).outerjoin(BusinessPartner,TaxExemption.partner_id==BusinessPartner.id).outerjoin(TaxCode,TaxExemption.tax_code_id==TaxCode.id).order_by(TaxExemption.id.desc()).limit(500).all()

    def create_exemption(self, partner_id, tax_code_id, number, pct, valid_days, reason, actor):
        try: pct=int(pct); valid_days=int(valid_days)
        except: return False,"درصد و مدت اعتبار باید عدد باشند."
        if pct<0 or pct>100 or valid_days<0 or not number.strip(): return False,"اطلاعات معافیت معتبر نیست."
        with SessionLocal() as s:
            if s.query(TaxExemption).filter_by(exemption_no=number.strip()).first(): return False,"شماره معافیت تکراری است."
            now=datetime.utcnow(); s.add(TaxExemption(partner_id=partner_id,tax_code_id=tax_code_id,exemption_no=number.strip(),valid_from=now,valid_to=now+timedelta(days=valid_days) if valid_days else None,exemption_pct=pct,reason=reason.strip(),created_by=actor)); s.commit(); return True,"معافیت مالیاتی ثبت شد."

    def calculate(self, taxable_amount, rate, exemption_pct=0):
        taxable=max(0,int(taxable_amount or 0)); rate=max(0,int(rate or 0)); exemption=max(0,min(100,int(exemption_pct or 0)))
        effective=max(0,taxable*(100-exemption)//100); return effective*rate//100

    def apply_invoice_tax(self, invoice_id, tax_code_id, actor):
        with SessionLocal() as s:
            inv=s.get(CommercialDocument,invoice_id); code=s.get(TaxCode,tax_code_id)
            if not inv or inv.document_type!="SalesInvoice": return False,"فاکتور فروش معتبر نیست."
            if not code or not code.active:return False,"Tax Code فعال پیدا نشد."
            exemption=s.query(TaxExemption).filter(or_(TaxExemption.partner_id==inv.partner_id,TaxExemption.partner_id==None),TaxExemption.tax_code_id==tax_code_id,TaxExemption.status=="Active",TaxExemption.valid_from<=datetime.utcnow(),or_(TaxExemption.valid_to==None,TaxExemption.valid_to>=datetime.utcnow())).order_by(TaxExemption.id.desc()).first()
            pct=exemption.exemption_pct if exemption else 0
            tax=self.calculate(inv.subtotal-inv.discount,code.rate,pct)
            inv.tax_code_id=code.id; inv.tax=tax; inv.total=max(0,int(inv.subtotal or 0)-int(inv.discount or 0)+tax)
            existing=s.query(TaxTransaction).filter_by(source_type="SalesInvoice",source_id=str(inv.id)).all()
            for x in existing: s.delete(x)
            s.flush(); s.add(TaxTransaction(tax_code_id=code.id,source_type="SalesInvoice",source_id=str(inv.id),taxable_amount=max(0,int(inv.subtotal or 0)-int(inv.discount or 0)),tax_amount=tax,direction="Output",status="Open"))
            s.add(AuditLog(actor=actor,username=actor,action="APPLY_INVOICE_TAX",entity="CommercialDocument",details=f"invoice={inv.document_no}; tax={tax}; code={code.code}")); s.commit(); return True,f"مالیات فاکتور محاسبه شد: {tax:,} ریال"

    def sync_purchase_tax(self, invoice_id, tax_code_id, actor):
        with SessionLocal() as s:
            inv=s.get(CommercialDocument,invoice_id); code=s.get(TaxCode,tax_code_id)
            if not inv or inv.document_type!="PurchaseInvoice": return False,"فاکتور خرید معتبر نیست."
            if not code or not code.active:return False,"Tax Code فعال پیدا نشد."
            exemption=s.query(TaxExemption).filter(or_(TaxExemption.partner_id==inv.partner_id,TaxExemption.partner_id==None),TaxExemption.tax_code_id==tax_code_id,TaxExemption.status=="Active",TaxExemption.valid_from<=datetime.utcnow(),or_(TaxExemption.valid_to==None,TaxExemption.valid_to>=datetime.utcnow())).first()
            pct=exemption.exemption_pct if exemption else 0; tax=self.calculate(inv.subtotal-inv.discount,code.rate,pct)
            inv.tax_code_id=code.id; inv.tax=tax; inv.total=max(0,int(inv.subtotal or 0)-int(inv.discount or 0)+tax)
            for x in s.query(TaxTransaction).filter_by(source_type="PurchaseInvoice",source_id=str(inv.id)).all(): s.delete(x)
            s.flush(); s.add(TaxTransaction(tax_code_id=code.id,source_type="PurchaseInvoice",source_id=str(inv.id),taxable_amount=max(0,int(inv.subtotal or 0)-int(inv.discount or 0)),tax_amount=tax,direction="Input",status="Open")); s.commit(); return True,f"مالیات ورودی فاکتور خرید محاسبه شد: {tax:,} ریال"

    def vat_summary(self, start, end):
        with SessionLocal() as s:
            rows=s.query(TaxTransaction).filter(TaxTransaction.tax_date>=start,TaxTransaction.tax_date<=end).all()
            output=sum(x.tax_amount for x in rows if x.direction=="Output" and x.status!="Cancelled"); inp=sum(x.tax_amount for x in rows if x.direction=="Input" and x.status!="Cancelled")
            return {"transactions":len(rows),"output":output,"input":inp,"net":output-inp}

    def create_return(self, start, end, adjustments, actor, notes=""):
        data=self.vat_summary(start,end)
        try: adj=int(adjustments or 0)
        except: return False,"Adjustment معتبر نیست."
        with SessionLocal() as s:
            no=f"VAT-{start:%Y%m%d}-{end:%Y%m%d}"; old=s.query(TaxReturn).filter_by(return_no=no).first()
            if old:return False,f"اظهارنامه این بازه قبلاً ایجاد شده است: {no}"
            s.add(TaxReturn(return_no=no,period_start=start,period_end=end,output_tax=data["output"],input_tax=data["input"],adjustments=adj,net_tax=data["net"]+adj,status="Draft",notes=notes,created_at=datetime.utcnow())); s.commit(); return True,f"اظهارنامه {no} ایجاد شد."

    def returns(self):
        with SessionLocal() as s:return s.query(TaxReturn).order_by(TaxReturn.id.desc()).limit(200).all()

    def dashboard(self):
        with SessionLocal() as s:
            codes=s.query(TaxCode).filter(TaxCode.active==True).count(); tx=s.query(TaxTransaction).count(); open_tx=s.query(TaxTransaction).filter(TaxTransaction.status=="Open").count(); returns=s.query(TaxReturn).count();
            return {"codes":codes,"transactions":tx,"open":open_tx,"returns":returns}
