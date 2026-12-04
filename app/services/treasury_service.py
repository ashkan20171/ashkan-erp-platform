from datetime import datetime, timedelta
import csv
from sqlalchemy import func
from app.db.models import SessionLocal, TreasuryAccount, TreasuryTransaction, TreasuryCheck, BankStatementLine, BankMatchRule, CommercialPayment, AuditLog, PaymentGateway, PaymentTransaction, PaymentSettlement, TreasuryCashCommitment, TreasuryCashLimit, TreasuryForecastSnapshot, PaymentSchedule, CommercialDocument

class TreasuryService:
    def accounts(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(TreasuryAccount)
            if active_only: q=q.filter(TreasuryAccount.is_active==True)
            return q.order_by(TreasuryAccount.code).all()

    def create_account(self, code, name, account_type, bank_name='', account_number='', iban='', currency='IRR', opening_balance=0, finance_account_id=None, actor='system'):
        try: opening_balance=int(opening_balance or 0)
        except (TypeError,ValueError): return False,'موجودی افتتاحیه معتبر نیست.'
        if not code.strip() or not name.strip() or account_type not in ('Cash','Bank'): return False,'کد، نام و نوع حساب معتبر الزامی است.'
        with SessionLocal() as s:
            if s.query(TreasuryAccount).filter_by(code=code.strip()).first(): return False,'کد حساب خزانه تکراری است.'
            a=TreasuryAccount(code=code.strip(),name=name.strip(),account_type=account_type,bank_name=bank_name.strip(),account_number=account_number.strip(),iban=iban.strip(),currency=currency.strip() or 'IRR',opening_balance=opening_balance,finance_account_id=finance_account_id,created_by=actor)
            s.add(a); s.add(AuditLog(actor=actor,username=actor,action='CREATE_TREASURY_ACCOUNT',entity='TreasuryAccount',details=f'{code} - {name}')); s.commit(); return True,'حساب خزانه ایجاد شد.'

    def balances(self):
        with SessionLocal() as s:
            result=[]
            for a in s.query(TreasuryAccount).order_by(TreasuryAccount.code).all():
                dep=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==a.id,TreasuryTransaction.transaction_type.in_(['Deposit','TransferIn','Adjustment'])).scalar() or 0
                wd=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==a.id,TreasuryTransaction.transaction_type.in_(['Withdrawal','TransferOut'])).scalar() or 0
                result.append((a,int(a.opening_balance or 0)+int(dep)-int(wd)))
            return result

    def create_transaction(self, account_id, transaction_type, amount, reference='', description='', actor='system', source_type='', source_id=None):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,'مبلغ معتبر نیست.'
        if amount<=0 or transaction_type not in ('Deposit','Withdrawal','Adjustment'): return False,'نوع تراکنش یا مبلغ نامعتبر است.'
        with SessionLocal() as s:
            a=s.get(TreasuryAccount,account_id)
            if not a or not a.is_active: return False,'حساب خزانه معتبر نیست.'
            t=TreasuryTransaction(account_id=a.id,transaction_type=transaction_type,amount=amount,reference=reference.strip(),description=description.strip(),source_type=source_type,source_id=source_id,created_by=actor)
            s.add(t); s.add(AuditLog(actor=actor,username=actor,action='TREASURY_TRANSACTION',entity='TreasuryAccount',details=f'{a.code} {transaction_type} {amount}')); s.commit(); return True,'تراکنش خزانه ثبت شد.'

    def transfer(self, from_id, to_id, amount, reference='', description='', actor='system'):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,'مبلغ معتبر نیست.'
        if amount<=0 or from_id==to_id: return False,'مبلغ مثبت و دو حساب متفاوت الزامی است.'
        with SessionLocal() as s:
            src=s.get(TreasuryAccount,from_id); dst=s.get(TreasuryAccount,to_id)
            if not src or not dst or not src.is_active or not dst.is_active: return False,'حساب مبدأ یا مقصد معتبر نیست.'
            balance=self._balance_in_session(s,src.id)
            if balance<amount: return False,f'موجودی کافی نیست. موجودی: {balance:,}'
            ref=reference.strip() or f'TRF-{datetime.utcnow():%Y%m%d%H%M%S%f}'
            s.add(TreasuryTransaction(account_id=src.id,transaction_type='TransferOut',amount=amount,reference=ref,description=description or f'انتقال به {dst.name}',counter_account_id=dst.id,created_by=actor))
            s.add(TreasuryTransaction(account_id=dst.id,transaction_type='TransferIn',amount=amount,reference=ref,description=description or f'انتقال از {src.name}',counter_account_id=src.id,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='TREASURY_TRANSFER',entity='TreasuryAccount',details=f'{src.code}->{dst.code} {amount}')); s.commit(); return True,'انتقال بین حساب‌ها ثبت شد.'

    def _balance_in_session(self,s,account_id):
        a=s.get(TreasuryAccount,account_id)
        dep=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==account_id,TreasuryTransaction.transaction_type.in_(['Deposit','TransferIn','Adjustment'])).scalar() or 0
        wd=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==account_id,TreasuryTransaction.transaction_type.in_(['Withdrawal','TransferOut'])).scalar() or 0
        return int(a.opening_balance or 0)+int(dep)-int(wd)

    def transactions(self, account_id=None, limit=500):
        with SessionLocal() as s:
            q=s.query(TreasuryTransaction,TreasuryAccount).join(TreasuryAccount,TreasuryTransaction.account_id==TreasuryAccount.id)
            if account_id: q=q.filter(TreasuryTransaction.account_id==account_id)
            return q.order_by(TreasuryTransaction.transaction_date.desc(),TreasuryTransaction.id.desc()).limit(limit).all()

    def create_check(self, check_no, check_type, party_name, amount, issue_date, due_date, bank_name='', account_id=None, reference='', notes='', actor='system'):
        try: amount=int(amount); issue=datetime.strptime(issue_date.strip(),'%Y-%m-%d'); due=datetime.strptime(due_date.strip(),'%Y-%m-%d')
        except (TypeError,ValueError): return False,'مبلغ یا تاریخ چک معتبر نیست.'
        if amount<=0 or due<issue: return False,'مبلغ باید مثبت باشد و سررسید قبل از تاریخ صدور نباشد.'
        if check_type not in ('Received','Issued'): return False,'نوع چک نامعتبر است.'
        with SessionLocal() as s:
            if s.query(TreasuryCheck).filter_by(check_no=check_no.strip()).first(): return False,'شماره چک تکراری است.'
            s.add(TreasuryCheck(check_no=check_no.strip(),check_type=check_type,party_name=party_name.strip(),amount=amount,issue_date=issue,due_date=due,bank_name=bank_name.strip(),account_id=account_id,reference=reference.strip(),notes=notes.strip(),created_by=actor)); s.commit(); return True,'چک ثبت شد.'

    def update_check_status(self, check_id, status, actor='system'):
        allowed={'Pending','Deposited','Cleared','Bounced','Cancelled','Paid'}
        if status not in allowed: return False,'وضعیت چک نامعتبر است.'
        with SessionLocal() as s:
            c=s.get(TreasuryCheck,check_id)
            if not c: return False,'چک پیدا نشد.'
            c.status=status; s.add(AuditLog(actor=actor,username=actor,action='UPDATE_CHECK_STATUS',entity='TreasuryCheck',details=f'{c.check_no} -> {status}')); s.commit(); return True,'وضعیت چک به‌روزرسانی شد.'

    def checks(self, check_type=None, status=None, days=0):
        with SessionLocal() as s:
            q=s.query(TreasuryCheck,TreasuryAccount).outerjoin(TreasuryAccount,TreasuryCheck.account_id==TreasuryAccount.id)
            if check_type: q=q.filter(TreasuryCheck.check_type==check_type)
            if status: q=q.filter(TreasuryCheck.status==status)
            if days:
                end=datetime.utcnow()+timedelta(days=int(days)); q=q.filter(TreasuryCheck.due_date<=end,TreasuryCheck.status.in_(['Pending','Deposited']))
            return q.order_by(TreasuryCheck.due_date.asc(),TreasuryCheck.id.desc()).limit(500).all()

    def add_statement_line(self, account_id, statement_date, amount, reference='', description='', external_id='', actor='system'):
        try: dt=datetime.strptime(statement_date.strip(),'%Y-%m-%d'); amount=int(amount)
        except (TypeError,ValueError): return False,'تاریخ یا مبلغ صورت‌حساب نامعتبر است.'
        if not account_id or amount==0: return False,'حساب و مبلغ غیرصفر الزامی است.'
        with SessionLocal() as s:
            if external_id and s.query(BankStatementLine).filter_by(account_id=account_id,external_id=external_id).first(): return False,'این شناسه صورت‌حساب قبلاً ثبت شده است.'
            s.add(BankStatementLine(account_id=account_id,statement_date=dt,amount=amount,reference=reference.strip(),description=description.strip(),external_id=external_id.strip(),created_by=actor)); s.commit(); return True,'خط صورت‌حساب بانکی ثبت شد.'

    def statement_lines(self, account_id=None, unreconciled_only=False):
        with SessionLocal() as s:
            q=s.query(BankStatementLine,TreasuryAccount).join(TreasuryAccount,BankStatementLine.account_id==TreasuryAccount.id)
            if account_id: q=q.filter(BankStatementLine.account_id==account_id)
            if unreconciled_only: q=q.filter(BankStatementLine.reconciled==False)
            return q.order_by(BankStatementLine.statement_date.desc(),BankStatementLine.id.desc()).limit(500).all()

    def reconcile(self, statement_id, transaction_id, actor='system'):
        with SessionLocal() as s:
            st=s.get(BankStatementLine,statement_id); tx=s.get(TreasuryTransaction,transaction_id)
            if not st or not tx: return False,'رکورد صورت‌حساب یا تراکنش پیدا نشد.'
            if st.account_id!=tx.account_id or st.reconciled: return False,'حساب‌ها یکسان نیستند یا رکورد قبلاً تطبیق داده شده است.'
            signed_tx=tx.amount if tx.transaction_type in ('Deposit','TransferIn','Adjustment') else -tx.amount
            if signed_tx!=st.amount: return False,'مبلغ صورت‌حساب با تراکنش خزانه یکسان نیست.'
            st.matched_transaction_id=tx.id; st.reconciled=True; tx.reconciled=True
            s.add(AuditLog(actor=actor,username=actor,action='BANK_RECONCILIATION',entity='BankStatementLine',details=f'{statement_id} <-> {transaction_id}')); s.commit(); return True,'مغایرت با موفقیت تطبیق داده شد.'

    def create_match_rule(self, name, keyword="", direction="Any", min_amount=0, max_amount=0, target_transaction_type="Deposit", description="", actor="system"):
        try: min_amount=int(min_amount or 0); max_amount=int(max_amount or 0)
        except (TypeError, ValueError): return False,'محدوده مبلغ معتبر نیست.'
        if not name.strip() or direction not in ('Any','In','Out') or target_transaction_type not in ('Deposit','Withdrawal'): return False,'اطلاعات Rule نامعتبر است.'
        if min_amount<0 or max_amount<0 or (max_amount and max_amount<min_amount): return False,'محدوده مبلغ نامعتبر است.'
        with SessionLocal() as s:
            r=BankMatchRule(name=name.strip(),keyword=keyword.strip(),direction=direction,min_amount=min_amount,max_amount=max_amount,target_transaction_type=target_transaction_type,description=description.strip(),created_by=actor)
            s.add(r); s.add(AuditLog(actor=actor,username=actor,action='CREATE_BANK_MATCH_RULE',entity='BankMatchRule',details=name.strip())); s.commit(); return True,'Rule تطبیق بانکی ایجاد شد.'

    def match_rules(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(BankMatchRule)
            if active_only: q=q.filter(BankMatchRule.is_active==True)
            return q.order_by(BankMatchRule.id.desc()).all()

    def _rule_matches(self, rule, statement):
        amount=abs(int(statement.amount or 0))
        direction='In' if statement.amount>0 else 'Out'
        if rule.direction not in ('Any',direction): return False
        if rule.min_amount and amount<rule.min_amount: return False
        if rule.max_amount and amount>rule.max_amount: return False
        if rule.keyword:
            hay=f'{statement.reference} {statement.description}'.lower()
            if rule.keyword.lower() not in hay: return False
        return True

    def suggest_matches(self, account_id=None, limit=500):
        with SessionLocal() as s:
            q=s.query(BankStatementLine,TreasuryAccount).join(TreasuryAccount,BankStatementLine.account_id==TreasuryAccount.id).filter(BankStatementLine.reconciled==False)
            if account_id: q=q.filter(BankStatementLine.account_id==account_id)
            statements=q.order_by(BankStatementLine.statement_date.desc(),BankStatementLine.id.desc()).limit(limit).all()
            rules=s.query(BankMatchRule).filter(BankMatchRule.is_active==True).order_by(BankMatchRule.id.asc()).all()
            result=[]
            for st,a in statements:
                exact=s.query(TreasuryTransaction).filter(TreasuryTransaction.account_id==st.account_id,TreasuryTransaction.reconciled==False).all()
                exact_match=None
                for tx in exact:
                    signed=tx.amount if tx.transaction_type in ('Deposit','TransferIn','Adjustment') else -tx.amount
                    if signed==st.amount and (st.reference and st.reference in tx.reference or not st.reference):
                        exact_match=tx; break
                rule=next((r for r in rules if self._rule_matches(r,st)),None)
                result.append((st,a,exact_match,rule))
            return result

    def auto_match(self, account_id=None, actor='system', create_transactions=False):
        matched=0; suggested=0
        with SessionLocal() as s:
            q=s.query(BankStatementLine).filter(BankStatementLine.reconciled==False)
            if account_id: q=q.filter(BankStatementLine.account_id==account_id)
            statements=q.order_by(BankStatementLine.statement_date.asc(),BankStatementLine.id.asc()).all()
            rules=s.query(BankMatchRule).filter(BankMatchRule.is_active==True).order_by(BankMatchRule.id.asc()).all()
            for st in statements:
                txs=s.query(TreasuryTransaction).filter(TreasuryTransaction.account_id==st.account_id,TreasuryTransaction.reconciled==False).all()
                tx_match=None
                for tx in txs:
                    signed=tx.amount if tx.transaction_type in ('Deposit','TransferIn','Adjustment') else -tx.amount
                    if signed==st.amount and (not st.reference or st.reference in tx.reference): tx_match=tx; break
                if tx_match:
                    st.matched_transaction_id=tx_match.id; st.match_status='Matched'; st.match_note='تطبیق خودکار بر اساس مبلغ و مرجع'; st.reconciled=True; tx_match.reconciled=True; matched+=1; continue
                rule=next((r for r in rules if self._rule_matches(r,st)),None)
                if rule:
                    st.matched_rule_id=rule.id; st.match_status='Suggested'; st.match_note=f'Rule: {rule.name}' ; suggested+=1
                    if create_transactions:
                        typ=rule.target_transaction_type; amount=abs(int(st.amount))
                        tx=TreasuryTransaction(account_id=st.account_id,transaction_type=typ,amount=amount,reference=st.reference,description=rule.description or st.description,source_type='BankStatement',source_id=st.id,reconciled=True,created_by=actor)
                        s.add(tx); s.flush(); st.matched_transaction_id=tx.id; st.match_status='Matched'; st.reconciled=True; matched+=1
            s.add(AuditLog(actor=actor,username=actor,action='AUTO_BANK_MATCH',entity='BankStatementLine',details=f'matched={matched},suggested={suggested}')); s.commit()
        return matched,suggested

    def import_statement_csv(self, account_id, path, actor='system'):
        created=0; skipped=0; errors=[]
        with open(path,'r',encoding='utf-8-sig',newline='') as f:
            rows=csv.DictReader(f)
            required={'date','amount'}
            if not rows.fieldnames or not required.issubset({x.strip().lower() for x in rows.fieldnames}): return 0,0,['CSV باید ستون‌های date و amount را داشته باشد.']
            with SessionLocal() as s:
                for i,row in enumerate(rows,start=2):
                    norm={str(k).strip().lower(): (v or '').strip() for k,v in row.items()}
                    try: dt=datetime.strptime(norm['date'],'%Y-%m-%d'); amount=int(norm['amount'].replace(',',''))
                    except (ValueError,TypeError): errors.append(f'خط {i}: تاریخ یا مبلغ نامعتبر'); continue
                    ext=norm.get('external_id','')
                    if ext and s.query(BankStatementLine).filter_by(account_id=account_id,external_id=ext).first(): skipped+=1; continue
                    s.add(BankStatementLine(account_id=account_id,statement_date=dt,amount=amount,reference=norm.get('reference',''),description=norm.get('description',''),external_id=ext,match_status='Imported',created_by=actor)); created+=1
                if created: s.commit()
        return created,skipped,errors

    def cash_position(self):
        rows=self.balances(); return {'accounts':rows,'total':sum(b for _,b in rows),'cash':sum(b for a,b in rows if a.account_type=='Cash'),'bank':sum(b for a,b in rows if a.account_type=='Bank')}

    def due_checks(self, days=7):
        return self.checks(days=days)

    def sync_commercial_payments(self, actor='system'):
        created=0
        with SessionLocal() as s:
            default=s.query(TreasuryAccount).filter(TreasuryAccount.is_active==True).order_by(TreasuryAccount.id).first()
            if not default: return 0
            payments=s.query(CommercialPayment).all()
            for p in payments:
                exists=s.query(TreasuryTransaction).filter(TreasuryTransaction.source_type=='CommercialPayment',TreasuryTransaction.source_id==p.id).first()
                if exists: continue
                typ='Deposit' if p.payment_type=='Receipt' else 'Withdrawal'
                s.add(TreasuryTransaction(account_id=default.id,transaction_type=typ,amount=int(p.amount or 0),reference=p.reference or '',description=f'تسویه تجاری ({p.method})',source_type='CommercialPayment',source_id=p.id,created_by=actor)); created+=1
            if created: s.commit()
        return created

    # Phase 99 — Advanced Treasury & Cash Management
    def cash_commitments(self, status="Open", horizon_days=None):
        with SessionLocal() as s:
            q=s.query(TreasuryCashCommitment, TreasuryAccount).outerjoin(TreasuryAccount, TreasuryCashCommitment.account_id==TreasuryAccount.id)
            if status: q=q.filter(TreasuryCashCommitment.status==status)
            if horizon_days is not None:
                end=datetime.utcnow()+timedelta(days=int(horizon_days))
                q=q.filter(TreasuryCashCommitment.due_date<=end)
            return q.order_by(TreasuryCashCommitment.due_date.asc(), TreasuryCashCommitment.id.asc()).limit(1000).all()

    def create_cash_commitment(self, commitment_type, amount, due_date, reference='', category='Other', account_id=None, notes='', actor='system'):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,'مبلغ تعهد معتبر نیست.'
        if amount<=0 or commitment_type not in ('Inflow','Outflow'): return False,'نوع تعهد یا مبلغ نامعتبر است.'
        try: dt=datetime.strptime(str(due_date).strip(),'%Y-%m-%d')
        except ValueError: return False,'تاریخ سررسید باید YYYY-MM-DD باشد.'
        with SessionLocal() as s:
            if account_id and not s.get(TreasuryAccount,account_id): return False,'حساب خزانه معتبر نیست.'
            item=TreasuryCashCommitment(account_id=account_id,commitment_type=commitment_type,due_date=dt,amount=amount,reference=reference.strip(),category=category.strip() or 'Other',notes=notes.strip(),created_by=actor)
            s.add(item); s.add(AuditLog(actor=actor,username=actor,action='CREATE_TREASURY_COMMITMENT',entity='TreasuryCashCommitment',details=f'{commitment_type} {amount} {reference}')); s.commit(); return True,'تعهد نقدی ثبت شد.'

    def cash_limits(self, active_only=True):
        with SessionLocal() as s:
            q=s.query(TreasuryCashLimit,TreasuryAccount).join(TreasuryAccount,TreasuryCashLimit.account_id==TreasuryAccount.id)
            if active_only: q=q.filter(TreasuryCashLimit.is_active==True)
            return q.order_by(TreasuryAccount.code,TreasuryCashLimit.limit_type).all()

    def create_cash_limit(self, account_id, limit_type, amount, currency='IRR', notes='', actor='system'):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,'مبلغ حد خزانه معتبر نیست.'
        if amount<0 or limit_type not in ('MinimumBalance','DailyOutflow'): return False,'نوع یا مبلغ حد خزانه نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(TreasuryAccount,account_id): return False,'حساب خزانه معتبر نیست.'
            item=TreasuryCashLimit(account_id=account_id,limit_type=limit_type,amount=amount,currency=currency.strip() or 'IRR',notes=notes.strip(),created_by=actor)
            s.add(item); s.add(AuditLog(actor=actor,username=actor,action='CREATE_TREASURY_LIMIT',entity='TreasuryCashLimit',details=f'{account_id} {limit_type} {amount}')); s.commit(); return True,'حد کنترل خزانه ثبت شد.'

    def liquidity_alerts(self):
        rows=self.balances(); limits=self.cash_limits(True)
        balance_map={a.id:b for a,b in rows}
        alerts=[]
        for lim,acct in limits:
            balance=int(balance_map.get(acct.id,0))
            if lim.limit_type=='MinimumBalance' and balance < int(lim.amount):
                alerts.append({'account':acct.name,'code':acct.code,'balance':balance,'limit':int(lim.amount),'type':'MinimumBalance','severity':'High' if balance<=0 else 'Medium'})
        return alerts

    def _auto_forecast_items(self, horizon_days=30):
        end=datetime.utcnow()+timedelta(days=int(horizon_days))
        with SessionLocal() as s:
            rows=[]
            schedules=s.query(PaymentSchedule,CommercialDocument).join(CommercialDocument,PaymentSchedule.document_id==CommercialDocument.id).filter(PaymentSchedule.status.in_(['Open','Partial']),PaymentSchedule.due_date<=end).order_by(PaymentSchedule.due_date.asc()).all()
            for sch,doc in schedules:
                outstanding=max(0,int(sch.amount or 0)-int(sch.paid_amount or 0))
                if outstanding<=0: continue
                typ='Inflow' if doc.document_type=='SalesInvoice' else 'Outflow'
                rows.append({'date':sch.due_date,'type':typ,'amount':outstanding,'reference':doc.document_no,'category':'Receivable' if typ=='Inflow' else 'Payable'})
            commitments=s.query(TreasuryCashCommitment).filter(TreasuryCashCommitment.status=='Open',TreasuryCashCommitment.due_date<=end).order_by(TreasuryCashCommitment.due_date.asc()).all()
            for c in commitments:
                rows.append({'date':c.due_date,'type':c.commitment_type,'amount':int(c.amount or 0),'reference':c.reference,'category':c.category})
            return rows

    def cash_forecast(self, horizon_days=30, scenario='Base'):
        try: horizon_days=max(1,int(horizon_days))
        except (TypeError,ValueError): horizon_days=30
        scenario=scenario if scenario in ('Base','Conservative','Optimistic') else 'Base'
        opening=int(self.cash_position()['total'])
        inflow_factor,outflow_factor={'Base':(1.0,1.0),'Conservative':(0.8,1.15),'Optimistic':(1.1,0.95)}[scenario]
        items=self._auto_forecast_items(horizon_days)
        incoming=[]; outgoing=[]
        for x in items:
            item=dict(x); item['amount']=int(round(item['amount']*(inflow_factor if x['type']=='Inflow' else outflow_factor)))
            (incoming if x['type']=='Inflow' else outgoing).append(item)
        net=sum(x['amount'] for x in incoming)-sum(x['amount'] for x in outgoing)
        running=opening; points=[]
        for x in sorted(incoming+outgoing,key=lambda z:z['date']):
            running += x['amount'] if x['type']=='Inflow' else -x['amount']
            points.append((x['date'],running))
        minimum=min([opening]+[p[1] for p in points])
        risk='High' if minimum<0 else ('Medium' if minimum < max(0,opening*0.15) else 'Low')
        return {'scenario':scenario,'horizon_days':horizon_days,'opening_cash':opening,'incoming':incoming,'outgoing':outgoing,'expected_inflow':sum(x['amount'] for x in incoming),'expected_outflow':sum(x['amount'] for x in outgoing),'net':net,'closing_cash':opening+net,'minimum_projected_cash':minimum,'risk_level':risk}

    def save_forecast_snapshot(self, horizon_days=30, scenario='Base', actor='system'):
        data=self.cash_forecast(horizon_days,scenario)
        with SessionLocal() as s:
            item=TreasuryForecastSnapshot(forecast_date=datetime.utcnow(),horizon_days=data['horizon_days'],scenario=data['scenario'],opening_cash=data['opening_cash'],expected_inflow=data['expected_inflow'],expected_outflow=data['expected_outflow'],net_flow=data['net'],closing_cash=data['closing_cash'],minimum_projected_cash=data['minimum_projected_cash'],risk_level=data['risk_level'],created_by=actor)
            s.add(item); s.add(AuditLog(actor=actor,username=actor,action='SAVE_TREASURY_FORECAST',entity='TreasuryForecastSnapshot',details=f'{data["scenario"]} {data["horizon_days"]}d closing={data["closing_cash"]}')); s.commit(); return True,'Snapshot پیش‌بینی نقدینگی ذخیره شد.'

    def forecast_snapshots(self, limit=100):
        with SessionLocal() as s:
            return s.query(TreasuryForecastSnapshot).order_by(TreasuryForecastSnapshot.forecast_date.desc(),TreasuryForecastSnapshot.id.desc()).limit(limit).all()

    def treasury_control_dashboard(self, horizon_days=30, scenario='Base'):
        forecast=self.cash_forecast(horizon_days,scenario)
        return {'cash':self.cash_position(),'forecast':forecast,'alerts':self.liquidity_alerts(),'commitments':self.cash_commitments('Open',horizon_days)}

    # Phase 66 — Payment Gateway & Collection Management
    def payment_gateways(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(PaymentGateway)
            if active_only: q=q.filter(PaymentGateway.is_active==True)
            return q.order_by(PaymentGateway.name).all()

    def create_payment_gateway(self, name, provider='Generic', gateway_type='Online', merchant_id='', callback_url='', api_base_url='', fee_percent=0, fee_fixed=0, settlement_days=1, actor='system'):
        try: fp=int(fee_percent or 0); ff=int(fee_fixed or 0); sd=int(settlement_days or 1)
        except (TypeError,ValueError): return False,'کارمزد یا روزهای تسویه معتبر نیست.'
        if not name.strip() or fp<0 or ff<0 or sd<0: return False,'اطلاعات درگاه نامعتبر است.'
        with SessionLocal() as s:
            if s.query(PaymentGateway).filter_by(name=name.strip()).first(): return False,'نام درگاه تکراری است.'
            g=PaymentGateway(name=name.strip(),provider=provider.strip() or 'Generic',gateway_type=gateway_type.strip() or 'Online',merchant_id=merchant_id.strip(),callback_url=callback_url.strip(),api_base_url=api_base_url.strip(),fee_percent=fp,fee_fixed=ff,settlement_days=sd,created_by=actor)
            s.add(g); s.add(AuditLog(actor=actor,username=actor,action='CREATE_PAYMENT_GATEWAY',entity='PaymentGateway',details=g.name)); s.commit(); return True,'درگاه پرداخت ثبت شد.'

    def create_payment_request(self, gateway_id, amount, order_reference='', invoice_reference='', customer_name='', source_type='', source_id=None, actor='system'):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,'مبلغ معتبر نیست.'
        if amount<=0: return False,'مبلغ باید مثبت باشد.'
        with SessionLocal() as s:
            g=s.get(PaymentGateway,gateway_id)
            if not g or not g.is_active: return False,'درگاه فعال پیدا نشد.'
            authority=f'Ashkan-{datetime.utcnow():%Y%m%d%H%M%S%f}'
            url=f'{g.callback_url or "payment://checkout"}?authority={authority}'
            p=PaymentTransaction(gateway_id=g.id,amount=amount,order_reference=order_reference.strip(),invoice_reference=invoice_reference.strip(),customer_name=customer_name.strip(),authority=authority,status='Created',payment_url=url,source_type=source_type,source_id=source_id,created_by=actor)
            s.add(p); s.add(AuditLog(actor=actor,username=actor,action='CREATE_PAYMENT_REQUEST',entity='PaymentTransaction',details=f'{authority} {amount}')); s.commit(); return True,authority

    def payment_transactions(self, status=None, gateway_id=None, limit=500):
        with SessionLocal() as s:
            q=s.query(PaymentTransaction,PaymentGateway).join(PaymentGateway,PaymentTransaction.gateway_id==PaymentGateway.id)
            if status: q=q.filter(PaymentTransaction.status==status)
            if gateway_id: q=q.filter(PaymentTransaction.gateway_id==gateway_id)
            return q.order_by(PaymentTransaction.requested_at.desc(),PaymentTransaction.id.desc()).limit(limit).all()

    def verify_payment(self, payment_id, external_transaction_id='', callback_payload='', actor='system'):
        with SessionLocal() as s:
            p=s.get(PaymentTransaction,payment_id)
            if not p: return False,'تراکنش پرداخت پیدا نشد.'
            if p.status in ('Paid','Settled'): return True,'پرداخت قبلاً تأیید شده است.'
            if external_transaction_id and s.query(PaymentTransaction).filter(PaymentTransaction.external_transaction_id==external_transaction_id,PaymentTransaction.id!=p.id).first(): return False,'شناسه تراکنش خارجی تکراری است.'
            p.external_transaction_id=external_transaction_id.strip() or p.external_transaction_id
            p.callback_payload=callback_payload.strip(); p.status='Paid'; p.paid_at=datetime.utcnow()
            fee=(int(p.amount or 0)*int(p_gateway_fee:=s.get(PaymentGateway,p.gateway_id).fee_percent or 0))//100 + int(s.get(PaymentGateway,p.gateway_id).fee_fixed or 0)
            p.fee_amount=min(max(fee,0),int(p.amount or 0)); p.settlement_amount=int(p.amount or 0)-p.fee_amount
            s.add(AuditLog(actor=actor,username=actor,action='VERIFY_PAYMENT',entity='PaymentTransaction',details=f'{p.id} {p.external_transaction_id}')); s.commit(); return True,'پرداخت با موفقیت تأیید شد.'

    def payment_summary(self):
        with SessionLocal() as s:
            rows=s.query(PaymentTransaction).all()
            return {'count':len(rows),'created':sum(1 for x in rows if x.status=='Created'),'paid':sum(int(x.amount or 0) for x in rows if x.status=='Paid'),'settled':sum(int(x.settlement_amount or 0) for x in rows if x.status=='Settled'),'fees':sum(int(x.fee_amount or 0) for x in rows if x.status in ('Paid','Settled')),'pending':sum(int(x.amount or 0) for x in rows if x.status=='Created')}

    def create_settlement(self, payment_id, treasury_account_id, settlement_reference='', settlement_date=None, actor='system'):
        with SessionLocal() as s:
            p=s.get(PaymentTransaction,payment_id); a=s.get(TreasuryAccount,treasury_account_id)
            if not p or not a: return False,'پرداخت یا حساب خزانه پیدا نشد.'
            if p.status not in ('Paid','Settled'): return False,'فقط پرداخت تأییدشده قابل تسویه است.'
            if s.query(PaymentSettlement).filter_by(payment_id=p.id).first(): return False,'این پرداخت قبلاً برای تسویه ثبت شده است.'
            dt=datetime.strptime(settlement_date,'%Y-%m-%d') if settlement_date else datetime.utcnow()
            gross=int(p.amount or 0); fee=int(p.fee_amount or 0); net=int(p.settlement_amount or (gross-fee))
            t=TreasuryTransaction(account_id=a.id,transaction_type='Deposit',amount=net,transaction_date=dt,reference=settlement_reference.strip() or p.external_transaction_id or p.authority,description=f'تسویه درگاه {p.authority}',source_type='PaymentSettlement',source_id=p.id,created_by=actor)
            s.add(t); s.flush()
            st=PaymentSettlement(payment_id=p.id,treasury_account_id=a.id,gross_amount=gross,fee_amount=fee,net_amount=net,settlement_reference=settlement_reference.strip(),settlement_date=dt,status='Settled',treasury_transaction_id=t.id,created_by=actor)
            s.add(st); p.status='Settled'; p.settled_at=dt
            s.add(AuditLog(actor=actor,username=actor,action='PAYMENT_SETTLEMENT',entity='PaymentSettlement',details=f'{p.id} net={net}')); s.commit(); return True,'تسویه پرداخت ثبت شد.'

    def settlements(self, status=None, limit=300):
        with SessionLocal() as s:
            q=s.query(PaymentSettlement,PaymentTransaction,TreasuryAccount).join(PaymentTransaction,PaymentSettlement.payment_id==PaymentTransaction.id).join(TreasuryAccount,PaymentSettlement.treasury_account_id==TreasuryAccount.id)
            if status: q=q.filter(PaymentSettlement.status==status)
            return q.order_by(PaymentSettlement.settlement_date.desc(),PaymentSettlement.id.desc()).limit(limit).all()

