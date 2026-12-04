from datetime import datetime
from datetime import datetime, date, time, timedelta
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from app.db.models import (SessionLocal, FiscalPeriod, FinanceAccount, JournalEntry,
                           JournalLine, AuditLog)


class FiscalPeriodService:
    """Fiscal-period lifecycle, closing journals and opening balances."""

    def list_periods(self):
        with SessionLocal() as s:
            return s.query(FiscalPeriod).order_by(FiscalPeriod.start_date.desc()).all()

    @staticmethod
    def _parse(value):
        return datetime.combine(date.fromisoformat(value), time.min)

    def create_period(self, name, start_date, end_date, actor):
        name = (name or "").strip()
        try:
            start, end = self._parse(start_date), self._parse(end_date)
        except (TypeError, ValueError):
            return False, "تاریخ‌ها باید با قالب YYYY-MM-DD وارد شوند."
        if not name or end < start:
            return False, "نام دوره و بازه زمانی معتبر الزامی است."
        end = end.replace(hour=23, minute=59, second=59, microsecond=999999)
        with SessionLocal() as s:
            if s.query(FiscalPeriod).filter(FiscalPeriod.start_date <= end,
                                             FiscalPeriod.end_date >= start).first():
                return False, "بازه این دوره با یک دوره مالی دیگر هم‌پوشانی دارد."
            period = FiscalPeriod(name=name, start_date=start, end_date=end, status="Open")
            s.add(period)
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_FISCAL_PERIOD",
                           entity="FiscalPeriod", details=f"{name} | {start_date} - {end_date}"))
            try:
                s.commit()
            except IntegrityError:
                s.rollback()
                return False, "نام دوره مالی تکراری است."
        return True, "دوره مالی ایجاد شد."

    def period_for_date(self, value=None, session=None):
        value = value or datetime.utcnow()
        own = session is None
        s = session or SessionLocal()
        try:
            return s.query(FiscalPeriod).filter(FiscalPeriod.start_date <= value,
                                                FiscalPeriod.end_date >= value).first()
        finally:
            if own:
                s.close()

    def ensure_date_open(self, value=None, session=None):
        period = self.period_for_date(value, session)
        if period and period.status == "Closed":
            raise ValueError(f"دوره مالی «{period.name}» بسته است و ثبت سند در آن مجاز نیست.")
        return period

    def close_period(self, period_id, retained_earnings_code="3000", actor="system"):
        with SessionLocal() as s:
            period = s.get(FiscalPeriod, period_id)
            if not period:
                return False, "دوره مالی پیدا نشد."
            if period.status == "Closed":
                return False, "این دوره قبلاً بسته شده است."
            retained = s.query(FinanceAccount).filter_by(code=retained_earnings_code, is_active=True).first()
            if not retained or retained.account_type != "Equity":
                return False, "حساب سود و زیان انباشته باید حساب فعال از نوع Equity باشد."
            # Close only posted journal balances in this period; source entries remain immutable.
            rows = (s.query(FinanceAccount, func.coalesce(func.sum(JournalLine.debit), 0),
                            func.coalesce(func.sum(JournalLine.credit), 0))
                    .join(JournalLine, JournalLine.account_id == FinanceAccount.id)
                    .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                    .filter(JournalEntry.status == "Posted",
                            JournalEntry.entry_date >= period.start_date,
                            JournalEntry.entry_date <= period.end_date,
                            FinanceAccount.account_type.in_(["Revenue", "Expense"]))
                    .group_by(FinanceAccount.id).all())
            lines = []
            total_debit = total_credit = 0
            for account, debit, credit in rows:
                debit, credit = int(debit or 0), int(credit or 0)
                if account.account_type == "Revenue":
                    balance = credit - debit
                    if balance > 0:
                        lines.append(JournalLine(account_id=account.id, debit=balance, credit=0,
                                                 memo="بستن حساب درآمد")); total_debit += balance
                    elif balance < 0:
                        lines.append(JournalLine(account_id=account.id, debit=0, credit=-balance,
                                                 memo="بستن مانده غیرعادی درآمد")); total_credit += -balance
                else:
                    balance = debit - credit
                    if balance > 0:
                        lines.append(JournalLine(account_id=account.id, debit=0, credit=balance,
                                                 memo="بستن حساب هزینه")); total_credit += balance
                    elif balance < 0:
                        lines.append(JournalLine(account_id=account.id, debit=-balance, credit=0,
                                                 memo="بستن مانده غیرعادی هزینه")); total_debit += -balance
            net = total_debit - total_credit
            if net > 0:
                lines.append(JournalLine(account_id=retained.id, debit=0, credit=net,
                                         memo="انتقال سود خالص دوره")); total_credit += net
            elif net < 0:
                lines.append(JournalLine(account_id=retained.id, debit=-net, credit=0,
                                         memo="انتقال زیان خالص دوره")); total_debit += -net
            if total_debit != total_credit:
                return False, "سند اختتامیه تراز نیست؛ دوره بسته نشد."
            if lines:
                entry = JournalEntry(entry_no=f"CLOSE-{period.id}-{datetime.utcnow():%Y%m%d%H%M%S%f}",
                    entry_date=period.end_date, description=f"سند اختتامیه دوره {period.name}",
                    status="Posted", created_by=actor, source_type="fiscal_close", source_id=period.id)
                s.add(entry); s.flush()
                for line in lines:
                    line.entry_id = entry.id
                    s.add(line)
            period.status = "Closed"
            period.closed_at = datetime.utcnow()
            period.closed_by = actor
            s.add(AuditLog(actor=actor, username=actor, action="CLOSE_FISCAL_PERIOD",
                           entity="FiscalPeriod", details=f"{period.name}; closing debit={total_debit}; credit={total_credit}"))
            s.commit()
            return True, "دوره مالی بسته شد و سند اختتامیه ثبت گردید."

    def create_opening_entry(self, previous_period_id, next_period_id, actor="system"):
        with SessionLocal() as s:
            previous, nxt = s.get(FiscalPeriod, previous_period_id), s.get(FiscalPeriod, next_period_id)
            if not previous or not nxt:
                return False, "دوره مالی انتخاب‌شده معتبر نیست."
            if previous.status != "Closed":
                return False, "ابتدا باید دوره قبلی بسته شود."
            if nxt.status != "Open":
                return False, "دوره مقصد باید باز باشد."
            if nxt.start_date <= previous.end_date:
                return False, "دوره جدید باید پس از پایان دوره قبلی آغاز شود."
            if s.query(JournalEntry).filter_by(source_type="fiscal_opening", source_id=nxt.id).first():
                return False, "سند افتتاحیه این دوره قبلاً ثبت شده است."
            rows = (s.query(FinanceAccount, func.coalesce(func.sum(JournalLine.debit), 0),
                            func.coalesce(func.sum(JournalLine.credit), 0))
                    .join(JournalLine, JournalLine.account_id == FinanceAccount.id)
                    .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                    .filter(JournalEntry.status == "Posted", JournalEntry.entry_date <= previous.end_date,
                            FinanceAccount.account_type.in_(["Asset", "Liability", "Equity"]))
                    .group_by(FinanceAccount.id).all())
            lines=[]; debit_total=credit_total=0
            for account, debit, credit in rows:
                balance=int(debit or 0)-int(credit or 0)
                if balance > 0:
                    lines.append(JournalLine(account_id=account.id,debit=balance,credit=0,memo="مانده افتتاحیه")); debit_total+=balance
                elif balance < 0:
                    lines.append(JournalLine(account_id=account.id,debit=0,credit=-balance,memo="مانده افتتاحیه")); credit_total+=-balance
            if not lines:
                return False, "مانده‌ای برای انتقال به دوره جدید وجود ندارد."
            if debit_total != credit_total:
                return False, "مانده‌های افتتاحیه تراز نیستند؛ ابتدا اسناد و بستن حساب‌ها را بررسی کنید."
            entry=JournalEntry(entry_no=f"OPEN-{nxt.id}-{datetime.utcnow():%Y%m%d%H%M%S%f}",
                entry_date=nxt.start_date,description=f"سند افتتاحیه دوره {nxt.name}",status="Posted",
                created_by=actor,source_type="fiscal_opening",source_id=nxt.id)
            s.add(entry); s.flush()
            for line in lines:
                line.entry_id=entry.id; s.add(line)
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_FISCAL_OPENING",
                           entity="JournalEntry",details=f"{entry.entry_no}; debit={debit_total}; credit={credit_total}"))
            s.commit()
            return True, f"سند افتتاحیه {entry.entry_no} ثبت شد."
