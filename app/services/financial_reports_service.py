from datetime import datetime
from datetime import datetime, date, time
from sqlalchemy import func
from app.db.models import SessionLocal, FinanceAccount, JournalEntry, JournalLine


class FinancialReportsService:
    """Read-only financial statements built from posted journal lines."""

    def _bounds(self, start_date=None, end_date=None):
        start = datetime.combine(date.fromisoformat(start_date), time.min) if start_date else None
        end = datetime.combine(date.fromisoformat(end_date), time.max) if end_date else None
        return start, end

    def _rows(self, start_date=None, end_date=None):
        start, end = self._bounds(start_date, end_date)
        with SessionLocal() as s:
            q = (s.query(FinanceAccount, func.coalesce(func.sum(JournalLine.debit), 0),
                         func.coalesce(func.sum(JournalLine.credit), 0))
                 .outerjoin(JournalLine, JournalLine.account_id == FinanceAccount.id)
                 .outerjoin(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                 .filter((JournalEntry.id.is_(None)) | (JournalEntry.status == "Posted")))
            if start:
                q = q.filter((JournalEntry.id.is_(None)) | (JournalEntry.entry_date >= start))
            if end:
                q = q.filter((JournalEntry.id.is_(None)) | (JournalEntry.entry_date <= end))
            q = q.group_by(FinanceAccount.id).order_by(FinanceAccount.code)
            return [(a.code, a.name, a.account_type, int(d or 0), int(c or 0)) for a, d, c in q.all()]

    def trial_balance(self, start_date=None, end_date=None):
        rows = self._rows(start_date, end_date)
        result = []
        for code, name, typ, debit, credit in rows:
            result.append((code, name, typ, debit, credit, max(debit-credit, 0), max(credit-debit, 0)))
        return result

    def ledger(self, account_code, start_date=None, end_date=None):
        start, end = self._bounds(start_date, end_date)
        with SessionLocal() as s:
            account = s.query(FinanceAccount).filter_by(code=account_code).first()
            if not account:
                return None, []
            base = (s.query(JournalEntry, JournalLine).join(JournalLine, JournalLine.entry_id == JournalEntry.id)
                    .filter(JournalLine.account_id == account.id, JournalEntry.status == "Posted"))
            balance = 0
            if start:
                opening_debit, opening_credit = (s.query(func.coalesce(func.sum(JournalLine.debit), 0),
                                                        func.coalesce(func.sum(JournalLine.credit), 0))
                    .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
                    .filter(JournalLine.account_id == account.id, JournalEntry.status == "Posted",
                            JournalEntry.entry_date < start).one())
                balance = int(opening_debit or 0) - int(opening_credit or 0)
            q = base
            if start: q = q.filter(JournalEntry.entry_date >= start)
            if end: q = q.filter(JournalEntry.entry_date <= end)
            q = q.order_by(JournalEntry.entry_date, JournalEntry.id, JournalLine.id)
            rows = []
            if start:
                rows.append((start.strftime("%Y-%m-%d"), "—", "مانده ابتدای دوره", 0, 0, balance))
            for entry, line in q.all():
                balance += int(line.debit or 0) - int(line.credit or 0)
                rows.append((entry.entry_date.strftime("%Y-%m-%d"), entry.entry_no,
                             entry.description, int(line.debit or 0), int(line.credit or 0), balance))
            return (account.code, account.name, account.account_type), rows

    def income_statement(self, start_date=None, end_date=None):
        rows = self._rows(start_date, end_date)
        revenue = sum(c-d for _, _, typ, d, c in rows if typ == "Revenue")
        expenses = sum(d-c for _, _, typ, d, c in rows if typ == "Expense")
        return {"revenue": revenue, "expenses": expenses, "net_profit": revenue-expenses,
                "details": [(code, name, (c-d) if typ == "Revenue" else (d-c))
                            for code, name, typ, d, c in rows if typ in ("Revenue", "Expense")]}

    def balance_sheet(self, as_of_date=None):
        rows = self._rows(None, as_of_date)
        assets = sum(d-c for _, _, typ, d, c in rows if typ == "Asset")
        liabilities = sum(c-d for _, _, typ, d, c in rows if typ == "Liability")
        equity = sum(c-d for _, _, typ, d, c in rows if typ == "Equity")
        revenue = sum(c-d for _, _, typ, d, c in rows if typ == "Revenue")
        expenses = sum(d-c for _, _, typ, d, c in rows if typ == "Expense")
        current_profit = revenue-expenses
        return {"assets": assets, "liabilities": liabilities, "equity": equity,
                "current_profit": current_profit, "liabilities_equity": liabilities+equity+current_profit,
                "difference": assets-(liabilities+equity+current_profit)}

    def journal_totals(self, start_date=None, end_date=None):
        rows = self._rows(start_date, end_date)
        return sum(x[3] for x in rows), sum(x[4] for x in rows)
