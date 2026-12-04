from datetime import datetime
from sqlalchemy import or_
from app.db.models import SessionLocal, Contract, ContractObligation, ContractAttachment

class ContractService:
    def summary(self):
        today=datetime.utcnow().date()
        with SessionLocal() as s:
            rows=s.query(Contract).all()
            return {"total":len(rows),"active":sum(x.status=="Active" and x.end_date.date()>=today for x in rows),
                    "expiring":sum(x.status=="Active" and 0 <= (x.end_date.date()-today).days <= 30 for x in rows),
                    "pending":sum(x.status=="Pending" for x in rows),
                    "overdue":sum(x.status=="Active" and x.end_date.date()<today for x in rows)}
    def contracts(self, query=""):
        with SessionLocal() as s:
            q=s.query(Contract)
            if query.strip():
                term=f"%{query.strip()}%"
                q=q.filter(or_(Contract.contract_no.ilike(term),Contract.title.ilike(term),Contract.party_name.ilike(term)))
            return q.order_by(Contract.created_at.desc()).all()
    def create(self, contract_no,title,kind,party_name,start_date,end_date,amount,currency,owner,notes,actor):
        try:
            start=datetime.strptime(start_date,"%Y-%m-%d"); end=datetime.strptime(end_date,"%Y-%m-%d")
            if end < start: return False,"تاریخ پایان نمی‌تواند قبل از شروع باشد."
            if not contract_no.strip() or not title.strip() or not party_name.strip(): return False,"شماره، عنوان و طرف قرارداد الزامی است."
            with SessionLocal() as s:
                if s.query(Contract).filter_by(contract_no=contract_no.strip()).first(): return False,"شماره قرارداد تکراری است."
                row=Contract(contract_no=contract_no.strip(),title=title.strip(),contract_type=kind,party_name=party_name.strip(),
                    start_date=start,end_date=end,amount=max(0,int(amount or 0)),currency=currency,owner=owner.strip(),
                    notes=notes.strip(),status="Pending",created_by=actor)
                s.add(row); s.commit()
            return True,"قرارداد برای بررسی و تأیید ثبت شد."
        except ValueError: return False,"تاریخ‌ها باید با قالب YYYY-MM-DD و مبلغ به‌صورت عدد وارد شوند."
        except Exception as e: return False,f"خطا در ثبت قرارداد: {e}"
    def decide(self, contract_id, decision, actor):
        if decision not in ("Active","Rejected"): return False,"وضعیت نامعتبر است."
        with SessionLocal() as s:
            row=s.get(Contract,contract_id)
            if not row: return False,"قرارداد پیدا نشد."
            if row.status!="Pending": return False,"فقط قراردادهای در انتظار قابل تصمیم‌گیری هستند."
            row.status=decision; row.approved_by=actor; row.approved_at=datetime.utcnow(); s.commit()
        return True,"وضعیت قرارداد به‌روزرسانی شد."
    def add_obligation(self,contract_id,title,due_date,amount,notes=""):
        try:
            due=datetime.strptime(due_date,"%Y-%m-%d")
            with SessionLocal() as s:
                if not s.get(Contract,contract_id): return False,"قرارداد پیدا نشد."
                s.add(ContractObligation(contract_id=contract_id,title=title.strip(),due_date=due,
                    amount=max(0,int(amount or 0)),notes=notes.strip(),status="Open")); s.commit()
            return True,"تعهد مالی ثبت شد."
        except ValueError: return False,"تاریخ یا مبلغ نامعتبر است."
    def obligations(self,contract_id=None):
        with SessionLocal() as s:
            q=s.query(ContractObligation)
            if contract_id: q=q.filter_by(contract_id=contract_id)
            return q.order_by(ContractObligation.due_date).all()
    def settle_obligation(self,obligation_id):
        with SessionLocal() as s:
            row=s.get(ContractObligation,obligation_id)
            if not row: return False,"تعهد پیدا نشد."
            row.status="Settled"; row.settled_at=datetime.utcnow(); s.commit()
        return True,"تعهد تسویه شد."
    def add_attachment(self,contract_id,name,path,doc_type="General"):
        with SessionLocal() as s:
            if not s.get(Contract,contract_id): return False,"قرارداد پیدا نشد."
            s.add(ContractAttachment(contract_id=contract_id,name=name.strip(),path=path,document_type=doc_type)); s.commit()
        return True,"مشخصات پیوست ثبت شد."
    def attachments(self,contract_id):
        with SessionLocal() as s:
            return s.query(ContractAttachment).filter_by(contract_id=contract_id).order_by(ContractAttachment.created_at.desc()).all()
