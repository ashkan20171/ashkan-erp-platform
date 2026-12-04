from datetime import datetime
from sqlalchemy import func
from app.db.models import SessionLocal, Currency, ExchangeRate, FXRevaluation, TreasuryAccount, TreasuryTransaction, AuditLog

class FXService:
    BASE = "IRR"

    def seed_currencies(self):
        defaults=[("IRR","Iranian Rial","﷼",True),("USD","US Dollar","$",False),("EUR","Euro","€",False),("GBP","British Pound","£",False),("AED","UAE Dirham","د.إ",False)]
        with SessionLocal() as s:
            for code,name,symbol,is_base in defaults:
                if not s.query(Currency).filter_by(code=code).first():
                    s.add(Currency(code=code,name=name,symbol=symbol,is_base=is_base))
            s.commit()

    def currencies(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(Currency)
            if active_only: q=q.filter(Currency.is_active==True)
            return q.order_by(Currency.code).all()

    def add_currency(self, code, name, symbol='', is_base=False, actor='system'):
        code=(code or '').strip().upper(); name=(name or '').strip()
        if not code or not name: return False,'کد و نام ارز الزامی است.'
        with SessionLocal() as s:
            if s.query(Currency).filter_by(code=code).first(): return False,'کد ارز تکراری است.'
            if is_base and s.query(Currency).filter_by(is_base=True).first(): return False,'ارز پایه از قبل تعریف شده است.'
            s.add(Currency(code=code,name=name,symbol=(symbol or '').strip(),is_base=bool(is_base)))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_CURRENCY',entity='Currency',details=f'{code} - {name}')); s.commit()
            return True,'ارز ثبت شد.'

    def add_rate(self, quote_currency, rate, effective_date='', source='Manual', notes='', actor='system', base_currency='IRR', scale=1):
        quote=(quote_currency or '').strip().upper()
        try: rate=int(rate); scale=int(scale or 1)
        except (TypeError,ValueError): return False,'نرخ و مقیاس باید عدد صحیح باشند.'
        if quote==base_currency: return False,'برای ارز پایه نرخ جداگانه لازم نیست.'
        if rate<=0 or scale<=0: return False,'نرخ باید مثبت باشد.'
        try: dt=datetime.strptime((effective_date or '').strip(),'%Y-%m-%d') if effective_date else datetime.utcnow()
        except ValueError: return False,'تاریخ باید YYYY-MM-DD باشد.'
        with SessionLocal() as s:
            if not s.query(Currency).filter_by(code=quote,is_active=True).first(): return False,'ارز مقصد فعال نیست.'
            s.add(ExchangeRate(base_currency=base_currency,quote_currency=quote,rate=rate,rate_scale=scale,effective_date=dt,source=(source or 'Manual').strip(),notes=(notes or '').strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_EXCHANGE_RATE',entity='ExchangeRate',details=f'{base_currency}/{quote} {rate}/{scale}')); s.commit()
            return True,'نرخ ارز ثبت شد.'

    def rates(self, quote_currency=None, limit=200):
        with SessionLocal() as s:
            q=s.query(ExchangeRate)
            if quote_currency: q=q.filter(ExchangeRate.quote_currency==quote_currency.upper())
            return q.order_by(ExchangeRate.effective_date.desc(),ExchangeRate.id.desc()).limit(limit).all()

    def latest_rate(self, quote_currency, as_of=None):
        quote=(quote_currency or '').upper()
        if quote==self.BASE: return 1,1
        dt=as_of or datetime.utcnow()
        with SessionLocal() as s:
            r=s.query(ExchangeRate).filter(ExchangeRate.base_currency==self.BASE,ExchangeRate.quote_currency==quote,ExchangeRate.effective_date<=dt).order_by(ExchangeRate.effective_date.desc(),ExchangeRate.id.desc()).first()
            return ((int(r.rate),int(r.rate_scale)) if r else (None,None))

    def convert(self, amount, from_currency, to_currency, as_of=None):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,'مبلغ نامعتبر است.'
        src=(from_currency or self.BASE).upper(); dst=(to_currency or self.BASE).upper()
        if src==dst: return True,amount,1,1
        if src!=self.BASE and dst!=self.BASE: return False,'تبدیل مستقیم دو ارز غیربنیادی در این مرحله پشتیبانی نمی‌شود.'
        quote=src if src!=self.BASE else dst
        rate,scale=self.latest_rate(quote,as_of)
        if not rate: return False,f'نرخ {self.BASE}/{quote} پیدا نشد.'
        if src==self.BASE: return True,(amount*rate)//scale,rate,scale
        return True,(amount*scale)//rate,rate,scale

    def treasury_valuation(self, as_of=None):
        as_of=as_of or datetime.utcnow(); rows=[]; total=0
        with SessionLocal() as s:
            accounts=s.query(TreasuryAccount).filter(TreasuryAccount.is_active==True).order_by(TreasuryAccount.code).all()
            for a in accounts:
                dep=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==a.id,TreasuryTransaction.transaction_type.in_(['Deposit','TransferIn','Adjustment'])).scalar() or 0
                wd=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==a.id,TreasuryTransaction.transaction_type.in_(['Withdrawal','TransferOut'])).scalar() or 0
                bal=int(a.opening_balance or 0)+int(dep)-int(wd); rate,scale=self.latest_rate(a.currency,as_of)
                if rate is None: base=None; status='No Rate'
                else: base=bal if a.currency==self.BASE else (bal*rate)//scale; status='OK'
                if base is not None: total+=base
                rows.append((a,bal,rate,scale,base,status))
        return rows,total

    def revalue_treasury(self, as_of=None, actor='system'):
        as_of=as_of or datetime.utcnow(); created=0
        with SessionLocal() as s:
            accounts=s.query(TreasuryAccount).filter(TreasuryAccount.is_active==True,TreasuryAccount.currency!=self.BASE).all()
            for a in accounts:
                dep=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==a.id,TreasuryTransaction.transaction_type.in_(['Deposit','TransferIn','Adjustment'])).scalar() or 0
                wd=s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.account_id==a.id,TreasuryTransaction.transaction_type.in_(['Withdrawal','TransferOut'])).scalar() or 0
                bal=int(a.opening_balance or 0)+int(dep)-int(wd); rate,scale=self.latest_rate(a.currency,as_of)
                if not rate: continue
                base=(bal*rate)//scale
                prev=s.query(FXRevaluation).filter(FXRevaluation.account_id==a.id).order_by(FXRevaluation.valuation_date.desc(),FXRevaluation.id.desc()).first()
                previous=int(prev.base_value) if prev else 0; gain=base-previous
                if prev and prev.valuation_date.date()==as_of.date(): continue
                s.add(FXRevaluation(account_id=a.id,currency=a.currency,base_currency=self.BASE,balance=bal,rate=rate,rate_scale=scale,base_value=base,previous_base_value=previous,gain_loss=gain,valuation_date=as_of,status='Calculated',created_by=actor)); created+=1
            if created:
                s.add(AuditLog(actor=actor,username=actor,action='FX_REVALUATION',entity='FXRevaluation',details=f'created={created}'))
            s.commit()
        return created

    def revaluations(self, limit=200):
        with SessionLocal() as s:
            return s.query(FXRevaluation,TreasuryAccount).join(TreasuryAccount,FXRevaluation.account_id==TreasuryAccount.id).order_by(FXRevaluation.valuation_date.desc(),FXRevaluation.id.desc()).limit(limit).all()

    def summary(self):
        rows,total=self.treasury_valuation(); missing=sum(1 for *_,status in rows if status!='OK'); gains=sum((r.gain_loss for r,a in self.revaluations(500)),0)
        return {'total_base':total,'accounts':len(rows),'missing_rates':missing,'revaluation_gain_loss':gains}
