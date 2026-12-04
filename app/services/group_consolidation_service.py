from datetime import datetime, date, time
from sqlalchemy import func
from app.db.models import SessionLocal, LegalEntity, IntercompanyTransaction, ConsolidationRun, JournalEntry, JournalLine, FinanceAccount, AuditLog

class GroupConsolidationService:
    """Phase 109: group consolidation, intercompany elimination and run history."""

    def _bounds(self, start_date=None, end_date=None):
        start = datetime.combine(date.fromisoformat(start_date), time.min) if start_date else None
        end = datetime.combine(date.fromisoformat(end_date), time.max) if end_date else None
        return start, end

    def _financial_totals(self, s, start=None, end=None):
        q = (s.query(FinanceAccount.account_type,
                     func.coalesce(func.sum(JournalLine.debit), 0),
                     func.coalesce(func.sum(JournalLine.credit), 0))
             .join(JournalLine, JournalLine.account_id == FinanceAccount.id)
             .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
             .filter(JournalEntry.status == 'Posted'))
        if start: q = q.filter(JournalEntry.entry_date >= start)
        if end: q = q.filter(JournalEntry.entry_date <= end)
        revenue = expense = 0
        for account_type, debit, credit in q.group_by(FinanceAccount.account_type).all():
            d, c = int(debit or 0), int(credit or 0)
            t = (account_type or '').lower()
            if 'revenue' in t or 'income' in t or 'درآمد' in t: revenue += max(c - d, 0)
            elif 'expense' in t or 'هزینه' in t: expense += max(d - c, 0)
        return revenue, expense

    def dashboard(self, start_date=None, end_date=None):
        start, end = self._bounds(start_date, end_date)
        with SessionLocal() as s:
            revenue, expense = self._financial_totals(s, start, end)
            eq = s.query(LegalEntity).filter(LegalEntity.is_active.is_(True)).count()
            q = s.query(IntercompanyTransaction)
            if start: q = q.filter(IntercompanyTransaction.transaction_date >= start)
            if end: q = q.filter(IntercompanyTransaction.transaction_date <= end)
            tx = q.all()
            pending = [x for x in tx if x.elimination_status == 'Pending']
            return {
                'entities': eq, 'revenue': revenue, 'expense': expense,
                'profit_before_elimination': revenue - expense,
                'intercompany_count': len(tx),
                'intercompany_amount': sum(int(x.amount or 0) for x in tx),
                'pending_elimination': len(pending),
                'elimination_amount': sum(int(x.amount or 0) for x in pending),
                'consolidated_profit': revenue - expense - sum(int(x.amount or 0) for x in pending),
            }

    def pending_eliminations(self, start_date=None, end_date=None):
        start, end = self._bounds(start_date, end_date)
        with SessionLocal() as s:
            q = s.query(IntercompanyTransaction).filter(IntercompanyTransaction.elimination_status == 'Pending')
            if start: q = q.filter(IntercompanyTransaction.transaction_date >= start)
            if end: q = q.filter(IntercompanyTransaction.transaction_date <= end)
            return q.order_by(IntercompanyTransaction.transaction_date.desc(), IntercompanyTransaction.id.desc()).limit(500).all()

    def runs(self, limit=100):
        with SessionLocal() as s:
            return s.query(ConsolidationRun).order_by(ConsolidationRun.id.desc()).limit(limit).all()

    def execute(self, period_name, start_date, end_date, actor='system'):
        period_name = (period_name or '').strip()
        if not period_name or not start_date or not end_date:
            raise ValueError('نام دوره و بازه تاریخ الزامی است')
        start, end = self._bounds(start_date, end_date)
        if start > end:
            raise ValueError('تاریخ شروع باید قبل از تاریخ پایان باشد')
        with SessionLocal() as s:
            active_entities = s.query(LegalEntity).filter(LegalEntity.is_active.is_(True)).count()
            if active_entities == 0:
                raise ValueError('حداقل یک شرکت فعال برای Consolidation لازم است')
            revenue, expense = self._financial_totals(s, start, end)
            pending = (s.query(IntercompanyTransaction)
                       .filter(IntercompanyTransaction.elimination_status == 'Pending',
                               IntercompanyTransaction.transaction_date >= start,
                               IntercompanyTransaction.transaction_date <= end).all())
            elimination = sum(int(x.amount or 0) for x in pending)
            run_no = f'CON-{datetime.utcnow():%Y%m%d%H%M%S%f}'
            run = ConsolidationRun(run_no=run_no, period_name=period_name, entity_count=active_entities,
                                   status='Completed', total_revenue=revenue, total_expense=expense,
                                   elimination_amount=elimination)
            s.add(run)
            for tx in pending:
                tx.elimination_status = 'Eliminated'
                if tx.status == 'Open':
                    tx.status = 'Consolidated'
            s.add(AuditLog(actor=actor, username=actor, action='GROUP_CONSOLIDATION',
                            entity='ConsolidationRun', details=f'{run_no} | {period_name} | elimination={elimination}'))
            s.commit()
            return run_no
