from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import (
    SessionLocal, BusinessPartner, CommercialDocument, CommercialPayment,
    CustomerCreditProfile, CollectionCase, CollectionActivity, AuditLog
)
from app.services.commerce_service import CommerceService


class ARAutomationService:
    """Phase 96: customer billing, credit control and collection automation."""

    def __init__(self):
        self.commerce = CommerceService()

    def customers(self):
        with SessionLocal() as s:
            return s.query(BusinessPartner).filter(
                BusinessPartner.is_active == True,
                BusinessPartner.partner_type.in_(["Customer", "Both"])
            ).order_by(BusinessPartner.name.asc()).all()

    def _profile(self, s, customer_id):
        p = s.get(CustomerCreditProfile, customer_id)
        if p:
            return p
        partner = s.get(BusinessPartner, customer_id)
        if not partner:
            return None
        p = CustomerCreditProfile(customer_id=customer_id, credit_limit=int(partner.credit_limit or 0))
        s.add(p)
        s.flush()
        return p

    def credit_status(self, customer_id):
        with SessionLocal() as s:
            p = s.get(BusinessPartner, customer_id)
            if not p:
                return None
            profile = self._profile(s, customer_id)
            exposure = int(s.query(func.coalesce(func.sum(CommercialDocument.total - CommercialDocument.paid_amount), 0)).filter(
                CommercialDocument.partner_id == customer_id,
                CommercialDocument.document_type == "SalesInvoice",
                CommercialDocument.status != "Cancelled"
            ).scalar() or 0)
            available = max(0, int(profile.credit_limit or 0) - exposure) if int(profile.credit_limit or 0) > 0 else 0
            overdue = 0
            today = datetime.utcnow().date()
            for d in s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == customer_id,
                CommercialDocument.document_type == "SalesInvoice",
                CommercialDocument.status != "Cancelled"
            ).all():
                remaining = max(0, int(d.total or 0) - int(d.paid_amount or 0))
                due = (d.due_date or d.document_date).date()
                if remaining and due < today:
                    overdue += remaining
            if profile.credit_hold:
                status = "Hold"
            elif profile.credit_limit and exposure > profile.credit_limit:
                status = "Over Limit"
            elif overdue:
                status = "Overdue"
            else:
                status = "Normal"
            return {"customer": p.name, "exposure": exposure, "credit_limit": int(profile.credit_limit or 0),
                    "available": available, "overdue": overdue, "risk": profile.risk_level,
                    "credit_hold": bool(profile.credit_hold), "status": status}

    def update_credit_profile(self, customer_id, credit_limit, credit_days, risk_level, credit_hold, notes, actor):
        try:
            credit_limit = int(credit_limit); credit_days = int(credit_days)
        except (TypeError, ValueError):
            return False, "سقف اعتبار و مهلت پرداخت باید عدد صحیح باشند."
        if credit_limit < 0 or credit_days < 0:
            return False, "مقادیر اعتبار نمی‌توانند منفی باشند."
        with SessionLocal() as s:
            partner = s.get(BusinessPartner, customer_id)
            if not partner:
                return False, "مشتری پیدا نشد."
            profile = self._profile(s, customer_id)
            profile.credit_limit = credit_limit
            profile.credit_days = credit_days
            profile.risk_level = risk_level or "Normal"
            profile.credit_hold = bool(credit_hold)
            profile.notes = (notes or "").strip()
            profile.updated_by = actor
            profile.updated_at = datetime.utcnow()
            partner.credit_limit = credit_limit
            s.add(AuditLog(actor=actor, username=actor, action="UPDATE_CUSTOMER_CREDIT",
                            entity="CustomerCreditProfile", details=f"customer={partner.code}; limit={credit_limit}; hold={credit_hold}"))
            s.commit()
            return True, "پروفایل اعتباری مشتری به‌روزرسانی شد."

    def evaluate_credit(self, customer_id, order_amount):
        try:
            order_amount = int(order_amount)
        except (TypeError, ValueError):
            return False, "مبلغ سفارش معتبر نیست."
        if order_amount < 0:
            return False, "مبلغ سفارش نمی‌تواند منفی باشد."
        status = self.credit_status(customer_id)
        if not status:
            return False, "مشتری پیدا نشد."
        if status["credit_hold"]:
            return False, "مشتری در وضعیت Credit Hold است."
        if status["credit_limit"] and status["exposure"] + order_amount > status["credit_limit"]:
            return False, f"سقف اعتبار کافی نیست. اعتبار قابل استفاده: {status['available']:,} ریال"
        return True, f"اعتبار قابل قبول است. اعتبار پس از سفارش: {max(0, status['available'] - order_amount):,} ریال"

    def dashboard(self):
        with SessionLocal() as s:
            docs = s.query(CommercialDocument).filter(
                CommercialDocument.document_type == "SalesInvoice",
                CommercialDocument.status != "Cancelled"
            ).all()
            open_amount = sum(max(0, int(d.total or 0) - int(d.paid_amount or 0)) for d in docs)
            overdue = 0
            today = datetime.utcnow().date()
            for d in docs:
                rem = max(0, int(d.total or 0) - int(d.paid_amount or 0))
                if rem and (d.due_date or d.document_date).date() < today:
                    overdue += rem
            cases = s.query(CollectionCase).filter(CollectionCase.status.in_(["Open", "Promise", "Escalated"])).count()
            high_risk = s.query(CustomerCreditProfile).filter(CustomerCreditProfile.risk_level.in_(["High", "Critical"])).count()
            return {"invoices": len(docs), "open": open_amount, "overdue": overdue, "cases": cases, "high_risk": high_risk}

    def overdue_invoices(self, customer_id=None):
        with SessionLocal() as s:
            q = s.query(CommercialDocument, BusinessPartner).join(
                BusinessPartner, CommercialDocument.partner_id == BusinessPartner.id
            ).filter(CommercialDocument.document_type == "SalesInvoice", CommercialDocument.status != "Cancelled")
            if customer_id:
                q = q.filter(CommercialDocument.partner_id == int(customer_id))
            rows = []
            today = datetime.utcnow().date()
            for d, p in q.order_by(CommercialDocument.due_date.asc(), CommercialDocument.id.desc()).all():
                remaining = max(0, int(d.total or 0) - int(d.paid_amount or 0))
                due = (d.due_date or d.document_date).date()
                days = max(0, (today - due).days)
                if remaining and days > 0:
                    rows.append((d, p, remaining, days))
            return rows

    def collection_cases(self, open_only=False):
        with SessionLocal() as s:
            q = s.query(CollectionCase, BusinessPartner, CommercialDocument).join(
                BusinessPartner, CollectionCase.customer_id == BusinessPartner.id
            ).outerjoin(CommercialDocument, CollectionCase.invoice_id == CommercialDocument.id)
            if open_only:
                q = q.filter(CollectionCase.status.in_(["Open", "Promise", "Escalated"]))
            return q.order_by(CollectionCase.priority.desc(), CollectionCase.due_date.asc(), CollectionCase.id.desc()).limit(500).all()

    def create_collection_case(self, invoice_id, priority, assigned_to, actor, notes=""):
        with SessionLocal() as s:
            inv = s.get(CommercialDocument, invoice_id)
            if not inv or inv.document_type != "SalesInvoice":
                return False, "فاکتور فروش معتبر نیست."
            remaining = max(0, int(inv.total or 0) - int(inv.paid_amount or 0))
            if remaining <= 0:
                return False, "فاکتور مانده قابل وصول ندارد."
            existing = s.query(CollectionCase).filter(CollectionCase.invoice_id == invoice_id,
                                                       CollectionCase.status.in_(["Open", "Promise", "Escalated"])).first()
            if existing:
                return False, f"پرونده وصول فعال قبلاً ایجاد شده است: {existing.case_no}"
            case_no = f"AR-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            case = CollectionCase(case_no=case_no, customer_id=inv.partner_id, invoice_id=inv.id,
                                  status="Open", priority=priority or "Normal", assigned_to=(assigned_to or "").strip(),
                                  due_date=inv.due_date or inv.document_date, notes=(notes or "").strip(), created_by=actor)
            s.add(case); s.flush()
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_COLLECTION_CASE", entity="CollectionCase",
                            details=f"case={case_no}; invoice={inv.document_no}; remaining={remaining}"))
            s.commit()
            return True, f"پرونده وصول {case_no} ایجاد شد."

    def add_activity(self, case_id, activity_type, outcome, next_action, notes, actor):
        next_dt = None
        if (next_action or "").strip():
            try:
                next_dt = datetime.strptime(next_action.strip(), "%Y-%m-%d")
            except ValueError:
                return False, "تاریخ اقدام بعدی باید YYYY-MM-DD باشد."
        with SessionLocal() as s:
            case = s.get(CollectionCase, case_id)
            if not case:
                return False, "پرونده وصول پیدا نشد."
            s.add(CollectionActivity(case_id=case_id, activity_type=activity_type or "Call", outcome=(outcome or "").strip(),
                                     next_action_at=next_dt, notes=(notes or "").strip(), created_by=actor))
            if next_dt:
                case.updated_at = datetime.utcnow()
            s.commit()
            return True, "فعالیت وصول ثبت شد."

    def set_promise(self, case_id, promised_date, amount, actor, notes=""):
        try:
            dt = datetime.strptime(promised_date.strip(), "%Y-%m-%d"); amount = int(amount)
        except (ValueError, TypeError):
            return False, "تاریخ یا مبلغ وعده پرداخت معتبر نیست."
        if amount <= 0:
            return False, "مبلغ وعده باید مثبت باشد."
        with SessionLocal() as s:
            case = s.get(CollectionCase, case_id)
            if not case:
                return False, "پرونده وصول پیدا نشد."
            case.status = "Promise"; case.promised_date = dt; case.promised_amount = amount; case.notes = notes or case.notes; case.updated_at = datetime.utcnow()
            s.add(CollectionActivity(case_id=case_id, activity_type="Promise", outcome="Promise to Pay", notes=notes or "", created_by=actor))
            s.commit()
            return True, "وعده پرداخت ثبت شد."

    def record_payment(self, invoice_id, amount, method, reference, actor):
        return self.commerce.record_payment(invoice_id, amount, method, reference, actor)
