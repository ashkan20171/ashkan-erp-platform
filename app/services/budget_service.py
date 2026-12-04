from datetime import datetime
from sqlalchemy import func
from app.db.models import SessionLocal, Budget, FinanceAccount, JournalEntry, JournalLine, AuditLog
from app.core.localization import jalali_to_gregorian

class BudgetService:
    """Budget planning and variance analysis. Amounts are stored as integer Rial."""
    def add_budget(self, name, year, period_type, month, department, category, amount, actor, notes=''):
        try:
            year, amount = int(year), int(amount)
            month = int(month) if month not in (None, '') else None
        except (TypeError, ValueError):
            return False, 'سال، ماه و مبلغ باید عدد معتبر باشند.'
        if not name.strip() or amount <= 0 or year < 1300 or year > 1600:
            return False, 'نام بودجه، سال شمسی معتبر و مبلغ مثبت الزامی است.'
        if period_type not in ('Monthly', 'Annual'):
            return False, 'نوع دوره نامعتبر است.'
        if period_type == 'Monthly' and (month is None or not 1 <= month <= 12):
            return False, 'برای بودجه ماهانه، ماهی بین ۱ تا ۱۲ انتخاب کنید.'
        if period_type == 'Annual': month = None
        with SessionLocal() as s:
            duplicate = s.query(Budget).filter_by(fiscal_year=year, period_type=period_type,
                period_month=month, department=department.strip(), category=category.strip()).first()
            if duplicate:
                return False, 'برای این سال، دوره، واحد و سرفصل قبلاً بودجه ثبت شده است.'
            obj = Budget(name=name.strip(), fiscal_year=year, period_type=period_type,
                period_month=month, department=department.strip() or 'عمومی',
                category=category.strip() or 'هزینه‌های عملیاتی', planned_amount=amount,
                notes=notes.strip(), created_by=actor)
            s.add(obj)
            s.add(AuditLog(actor=actor, username=actor, action='CREATE_BUDGET', entity='Budget',
                           details=f'{name} | {year} | {amount}'))
            s.commit()
            return True, 'بودجه با موفقیت ثبت شد.'

    @staticmethod
    def _bounds(budget):
        if budget.period_type == 'Annual':
            start = jalali_to_gregorian(budget.fiscal_year, 1, 1)
            end = jalali_to_gregorian(budget.fiscal_year + 1, 1, 1)
        else:
            m = budget.period_month
            start = jalali_to_gregorian(budget.fiscal_year, m, 1)
            if m == 12:
                end = jalali_to_gregorian(budget.fiscal_year + 1, 1, 1)
            else:
                end = jalali_to_gregorian(budget.fiscal_year, m + 1, 1)
        return datetime.combine(start, datetime.min.time()), datetime.combine(end, datetime.min.time())

    def list_with_actuals(self, limit=300):
        with SessionLocal() as s:
            rows = []
            for b in s.query(Budget).order_by(Budget.fiscal_year.desc(), Budget.period_month.desc()).limit(limit).all():
                start, end = self._bounds(b)
                actual = (s.query(func.coalesce(func.sum(JournalLine.debit - JournalLine.credit), 0))
                    .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                    .join(FinanceAccount, FinanceAccount.id == JournalLine.account_id)
                    .filter(JournalEntry.status == 'Posted', JournalEntry.entry_date >= start,
                            JournalEntry.entry_date < end, FinanceAccount.account_type == 'Expense').scalar())
                actual = max(0, int(actual or 0))
                variance = b.planned_amount - actual
                ratio = (actual / b.planned_amount * 100) if b.planned_amount else 0
                rows.append((b, actual, variance, ratio))
            return rows

    def delete_budget(self, budget_id, actor):
        with SessionLocal() as s:
            obj = s.get(Budget, int(budget_id))
            if not obj: return False, 'بودجه پیدا نشد.'
            s.add(AuditLog(actor=actor, username=actor, action='DELETE_BUDGET', entity='Budget', details=obj.name))
            s.delete(obj); s.commit()
            return True, 'بودجه حذف شد.'
