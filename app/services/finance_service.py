from datetime import datetime
from sqlalchemy import func
from app.db.models import SessionLocal, FinanceAccount, JournalEntry, JournalLine, AuditLog
from app.services.fiscal_period_service import FiscalPeriodService

class FinanceService:
    ACCOUNT_TYPES = ("Asset", "Liability", "Equity", "Revenue", "Expense")

    def accounts(self, active_only=False):
        with SessionLocal() as s:
            q = s.query(FinanceAccount)
            if active_only:
                q = q.filter_by(is_active=True)
            return q.order_by(FinanceAccount.code).all()

    def add_account(self, code, name, account_type):
        code, name = code.strip(), name.strip()
        if not code or not name or account_type not in self.ACCOUNT_TYPES:
            return False, "کد، نام و نوع حساب معتبر الزامی است."
        with SessionLocal() as s:
            if s.query(FinanceAccount).filter_by(code=code).first():
                return False, "کد حساب تکراری است."
            s.add(FinanceAccount(code=code, name=name, account_type=account_type))
            s.add(AuditLog(actor="system", username="system", action="CREATE_FINANCE_ACCOUNT",
                           entity="FinanceAccount", details=f"{code} - {name}"))
            s.commit()
            return True, "حساب با موفقیت ایجاد شد."

    def create_two_line_entry(self, debit_account_id, credit_account_id, amount, description, actor):
        try:
            amount = int(amount)
        except (TypeError, ValueError):
            return False, "مبلغ باید عدد صحیح مثبت باشد."
        if amount <= 0 or not debit_account_id or not credit_account_id or debit_account_id == credit_account_id:
            return False, "مبلغ باید مثبت باشد و دو حساب متفاوت انتخاب شوند."
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)
        with SessionLocal() as s:
            debit = s.get(FinanceAccount, debit_account_id)
            credit = s.get(FinanceAccount, credit_account_id)
            if not debit or not credit or not debit.is_active or not credit.is_active:
                return False, "حساب انتخاب‌شده معتبر یا فعال نیست."
            entry_no = f"JV-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            entry = JournalEntry(entry_no=entry_no, description=description.strip(),
                                 status="Posted", created_by=actor)
            s.add(entry)
            s.flush()
            s.add_all([
                JournalLine(entry_id=entry.id, account_id=debit.id, debit=amount, credit=0, memo="بدهکار"),
                JournalLine(entry_id=entry.id, account_id=credit.id, debit=0, credit=amount, memo="بستانکار"),
            ])
            s.add(AuditLog(actor=actor, username=actor, action="POST_JOURNAL",
                           entity="JournalEntry", details=f"{entry_no} | {amount}"))
            s.commit()
            return True, f"سند {entry_no} با موفقیت ثبت شد."

    def entries(self, limit=200):
        with SessionLocal() as s:
            entries = s.query(JournalEntry).order_by(JournalEntry.id.desc()).limit(limit).all()
            result = []
            for e in entries:
                debit, credit = s.query(func.sum(JournalLine.debit), func.sum(JournalLine.credit)).filter_by(entry_id=e.id).one()
                result.append((e, int(debit or 0), int(credit or 0)))
            return result

    def account_balances(self):
        with SessionLocal() as s:
            result = []
            for a in s.query(FinanceAccount).order_by(FinanceAccount.code).all():
                debit, credit = s.query(func.sum(JournalLine.debit), func.sum(JournalLine.credit)).filter_by(account_id=a.id).one()
                d, c = int(debit or 0), int(credit or 0)
                result.append((a, d, c, d-c))
            return result

    def seed_accounts(self):
        defaults = [
            ("1000", "صندوق و بانک", "Asset"), ("1100", "حساب‌های دریافتنی", "Asset"),
            ("2000", "حساب‌های پرداختنی", "Liability"), ("3000", "سرمایه", "Equity"),
            ("4000", "درآمد فروش", "Revenue"), ("5000", "هزینه‌های عملیاتی", "Expense"),
            ("1200", "موجودی کالا", "Asset"), ("1300", "مالیات خرید", "Asset"),
            ("2100", "مالیات فروش", "Liability"), ("4100", "درآمد فروش کالا", "Revenue"),
            ("5100", "بهای تمام‌شده کالای فروش‌رفته", "Expense"),
        ]
        with SessionLocal() as s:
            for code, name, typ in defaults:
                if not s.query(FinanceAccount).filter_by(code=code).first():
                    s.add(FinanceAccount(code=code, name=name, account_type=typ))
            s.commit()
