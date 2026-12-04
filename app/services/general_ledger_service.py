from datetime import datetime, date, time
from sqlalchemy import func
from app.db.models import (SessionLocal, FinanceAccount, JournalEntry, JournalLine,
                           FiscalPeriod, LedgerReconciliation, AuditLog)
from app.services.fiscal_period_service import FiscalPeriodService


class GeneralLedgerService:
    """Phase 98: advanced GL, posting controls, closing checks and reconciliation."""

    def _bounds(self, start_date=None, end_date=None):
        start = datetime.combine(date.fromisoformat(start_date), time.min) if start_date else None
        end = datetime.combine(date.fromisoformat(end_date), time.max) if end_date else None
        return start, end

    def _posted_lines(self, s, start=None, end=None):
        q = (s.query(JournalEntry, JournalLine, FinanceAccount)
             .join(JournalLine, JournalLine.entry_id == JournalEntry.id)
             .join(FinanceAccount, FinanceAccount.id == JournalLine.account_id)
             .filter(JournalEntry.status == "Posted"))
        if start: q=q.filter(JournalEntry.entry_date >= start)
        if end: q=q.filter(JournalEntry.entry_date <= end)
        return q

    def trial_balance(self, start_date=None, end_date=None):
        start,end=self._bounds(start_date,end_date)
        with SessionLocal() as s:
            q=(s.query(FinanceAccount,func.coalesce(func.sum(JournalLine.debit),0),func.coalesce(func.sum(JournalLine.credit),0))
               .outerjoin(JournalLine,JournalLine.account_id==FinanceAccount.id)
               .outerjoin(JournalEntry,JournalEntry.id==JournalLine.entry_id)
               .filter((JournalEntry.id.is_(None)) | (JournalEntry.status=="Posted")))
            if start: q=q.filter((JournalEntry.id.is_(None)) | (JournalEntry.entry_date>=start))
            if end: q=q.filter((JournalEntry.id.is_(None)) | (JournalEntry.entry_date<=end))
            rows=[]
            for a,d,c in q.group_by(FinanceAccount.id).order_by(FinanceAccount.code).all():
                d,c=int(d or 0),int(c or 0); rows.append((a.code,a.name,a.account_type,d,c,d-c))
            return rows

    def journal_control(self, start_date=None, end_date=None):
        start,end=self._bounds(start_date,end_date)
        with SessionLocal() as s:
            q=s.query(JournalEntry).order_by(JournalEntry.entry_date.desc(),JournalEntry.id.desc())
            if start:q=q.filter(JournalEntry.entry_date>=start)
            if end:q=q.filter(JournalEntry.entry_date<=end)
            result=[]
            for e in q.limit(500).all():
                d,c=s.query(func.coalesce(func.sum(JournalLine.debit),0),func.coalesce(func.sum(JournalLine.credit),0)).filter_by(entry_id=e.id).one()
                d,c=int(d or 0),int(c or 0)
                result.append((e.entry_no,e.entry_date.strftime('%Y-%m-%d'),e.description,e.status,d,c,d==c,e.created_by,e.source_type or ''))
            return result

    def account_ledger(self, account_id, start_date=None, end_date=None):
        start,end=self._bounds(start_date,end_date)
        with SessionLocal() as s:
            account=s.get(FinanceAccount,account_id)
            if not account:return None,[]
            opening=0
            if start:
                d,c=s.query(func.coalesce(func.sum(JournalLine.debit),0),func.coalesce(func.sum(JournalLine.credit),0)).join(JournalEntry,JournalEntry.id==JournalLine.entry_id).filter(JournalLine.account_id==account.id,JournalEntry.status=='Posted',JournalEntry.entry_date<start).one()
                opening=int(d or 0)-int(c or 0)
            q=self._posted_lines(s,start,end).filter(JournalLine.account_id==account.id).order_by(JournalEntry.entry_date,JournalEntry.id,JournalLine.id)
            balance=opening; rows=[]
            if start: rows.append((start.strftime('%Y-%m-%d'),'—','مانده ابتدای دوره',0,0,balance))
            for e,l,a in q.all():
                balance += int(l.debit or 0)-int(l.credit or 0)
                rows.append((e.entry_date.strftime('%Y-%m-%d'),e.entry_no,e.description,int(l.debit or 0),int(l.credit or 0),balance))
            return account,rows

    def closing_checklist(self, period_id):
        with SessionLocal() as s:
            p=s.get(FiscalPeriod,period_id)
            if not p:return {'ok':False,'error':'دوره مالی پیدا نشد.'}
            unbalanced=[]
            for e in s.query(JournalEntry).filter(JournalEntry.entry_date>=p.start_date,JournalEntry.entry_date<=p.end_date).all():
                d,c=s.query(func.coalesce(func.sum(JournalLine.debit),0),func.coalesce(func.sum(JournalLine.credit),0)).filter_by(entry_id=e.id).one()
                if int(d or 0)!=int(c or 0):unbalanced.append(e.entry_no)
            draft=s.query(JournalEntry).filter(JournalEntry.entry_date>=p.start_date,JournalEntry.entry_date<=p.end_date,JournalEntry.status!='Posted').count()
            posted_count=s.query(JournalEntry).filter(JournalEntry.entry_date>=p.start_date,JournalEntry.entry_date<=p.end_date,JournalEntry.status=='Posted').count()
            close_entry=s.query(JournalEntry).filter_by(source_type='fiscal_close',source_id=p.id).first()
            return {'ok':not unbalanced and draft==0,'period':p.name,'status':p.status,'posted':posted_count,'draft':draft,'unbalanced':unbalanced,'closing_entry':bool(close_entry)}

    def post_adjustment(self,debit_id,credit_id,amount,description,actor,entry_date=None):
        try:amount=int(amount)
        except (TypeError,ValueError):return False,'مبلغ باید عدد صحیح باشد.'
        if amount<=0 or debit_id==credit_id:return False,'مبلغ مثبت و دو حساب متفاوت الزامی است.'
        dt=datetime.combine(date.fromisoformat(entry_date),time.min) if entry_date else datetime.utcnow()
        try:FiscalPeriodService().ensure_date_open(dt)
        except ValueError as exc:return False,str(exc)
        with SessionLocal() as s:
            debit,credit=s.get(FinanceAccount,debit_id),s.get(FinanceAccount,credit_id)
            if not debit or not credit or not debit.is_active or not credit.is_active:return False,'حساب بدهکار/بستانکار معتبر یا فعال نیست.'
            no=f'ADJ-{datetime.utcnow():%Y%m%d%H%M%S%f}'
            e=JournalEntry(entry_no=no,entry_date=dt,description=(description or 'سند تعدیلی').strip(),status='Posted',created_by=actor,source_type='adjustment',source_id=None)
            s.add(e);s.flush()
            s.add_all([JournalLine(entry_id=e.id,account_id=debit.id,debit=amount,credit=0,memo='تعدیل بدهکار'),JournalLine(entry_id=e.id,account_id=credit.id,debit=0,credit=amount,memo='تعدیل بستانکار')])
            s.add(AuditLog(actor=actor,username=actor,action='POST_GL_ADJUSTMENT',entity='JournalEntry',details=f'{no} | {amount}'))
            s.commit();return True,f'سند تعدیلی {no} ثبت شد.'

    def reconcile(self,account_id,external_balance,as_of_date,actor,period_id=None,notes=''):
        try:external=int(external_balance); dt=datetime.combine(date.fromisoformat(as_of_date),time.max)
        except (TypeError,ValueError):return False,'تاریخ و مانده خارجی معتبر نیست.'
        with SessionLocal() as s:
            account=s.get(FinanceAccount,account_id)
            if not account:return False,'حساب پیدا نشد.'
            d,c=s.query(func.coalesce(func.sum(JournalLine.debit),0),func.coalesce(func.sum(JournalLine.credit),0)).join(JournalEntry,JournalEntry.id==JournalLine.entry_id).filter(JournalLine.account_id==account.id,JournalEntry.status=='Posted',JournalEntry.entry_date<=dt).one()
            book=int(d or 0)-int(c or 0); diff=external-book; status='Reconciled' if diff==0 else 'Open'
            r=LedgerReconciliation(period_id=period_id,account_id=account.id,as_of_date=dt,book_balance=book,external_balance=external,difference=diff,status=status,notes=notes or '',prepared_by=actor,updated_at=datetime.utcnow())
            s.add(r);s.add(AuditLog(actor=actor,username=actor,action='RECONCILE_LEDGER',entity='LedgerReconciliation',details=f'{account.code} | book={book} | external={external} | diff={diff}'));s.commit()
            return True,f'مغایرت‌گیری ثبت شد. مانده دفتر: {book} | اختلاف: {diff}'

    def reconciliations(self,limit=100):
        with SessionLocal() as s:
            q=(s.query(LedgerReconciliation,FinanceAccount).join(FinanceAccount,FinanceAccount.id==LedgerReconciliation.account_id).order_by(LedgerReconciliation.id.desc()).limit(limit))
            return [(r,a) for r,a in q.all()]
