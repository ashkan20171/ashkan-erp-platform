from datetime import datetime
from sqlalchemy import func
from app.db.models import (
    SessionLocal, FinancialPlan, FinancialPlanLine, FinancialForecastSnapshot,
    JournalEntry, JournalLine, FinanceAccount, AuditLog
)


class FinancialPlanningService:
    """Enterprise financial planning, scenarios and rolling forecast."""

    SCENARIOS = ("Base", "Optimistic", "Conservative")
    STATUSES = ("Draft", "In Review", "Approved", "Archived")

    @staticmethod
    def _valid_year(year):
        try:
            year = int(year)
        except (TypeError, ValueError):
            return None
        return year if 1300 <= year <= 1600 else None

    @staticmethod
    def _amount(value):
        try:
            return int(str(value).replace(',', '').strip() or 0)
        except (TypeError, ValueError):
            return None

    def create_plan(self, name, year, scenario, actor='system', notes=''):
        year = self._valid_year(year)
        if not year or not name.strip():
            return False, 'نام برنامه و سال شمسی معتبر الزامی است.'
        if scenario not in self.SCENARIOS:
            return False, 'سناریوی برنامه نامعتبر است.'
        with SessionLocal() as s:
            existing = s.query(FinancialPlan).filter_by(fiscal_year=year, scenario=scenario, status='Draft').first()
            if existing:
                return False, 'برای این سال و سناریو یک برنامه پیش‌نویس موجود است.'
            plan = FinancialPlan(name=name.strip(), fiscal_year=year, scenario=scenario,
                                 status='Draft', notes=notes.strip(), created_by=actor, updated_at=datetime.utcnow())
            s.add(plan); s.flush()
            s.add(AuditLog(actor=actor, username=actor, action='CREATE_FINANCIAL_PLAN',
                           entity='FinancialPlan', details=f'{plan.name} | {year} | {scenario}'))
            s.commit()
            return True, f'برنامه مالی با شماره {plan.id} ایجاد شد.'

    def add_line(self, plan_id, month, department, category, revenue, expense, capex, actor='system', notes=''):
        try:
            month = int(month)
        except (TypeError, ValueError):
            return False, 'ماه نامعتبر است.'
        if not 1 <= month <= 12:
            return False, 'ماه باید بین ۱ تا ۱۲ باشد.'
        values = [self._amount(x) for x in (revenue, expense, capex)]
        if any(v is None or v < 0 for v in values):
            return False, 'مبالغ باید عدد صحیح غیرمنفی باشند.'
        with SessionLocal() as s:
            plan = s.get(FinancialPlan, int(plan_id))
            if not plan: return False, 'برنامه مالی پیدا نشد.'
            if plan.status != 'Draft': return False, 'فقط برنامه‌های پیش‌نویس قابل ویرایش هستند.'
            line = FinancialPlanLine(plan_id=plan.id, period_month=month,
                department=(department or 'عمومی').strip(), category=(category or 'عمومی').strip(),
                revenue_amount=values[0], expense_amount=values[1], capex_amount=values[2],
                notes=(notes or '').strip(), created_by=actor)
            s.add(line); plan.updated_at=datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action='ADD_FINANCIAL_PLAN_LINE',
                           entity='FinancialPlanLine', details=f'plan={plan.id}, month={month}'))
            s.commit()
            return True, 'ردیف برنامه مالی ثبت شد.'

    def plans(self, year=None, limit=200):
        with SessionLocal() as s:
            q=s.query(FinancialPlan).order_by(FinancialPlan.fiscal_year.desc(), FinancialPlan.id.desc())
            if year:
                y=self._valid_year(year)
                if y: q=q.filter(FinancialPlan.fiscal_year==y)
            return q.limit(limit).all()

    def lines(self, plan_id):
        with SessionLocal() as s:
            return s.query(FinancialPlanLine).filter_by(plan_id=int(plan_id)).order_by(FinancialPlanLine.period_month, FinancialPlanLine.id).all()

    def set_status(self, plan_id, status, actor='system'):
        if status not in self.STATUSES:
            return False, 'وضعیت نامعتبر است.'
        with SessionLocal() as s:
            plan=s.get(FinancialPlan,int(plan_id))
            if not plan: return False,'برنامه مالی پیدا نشد.'
            if status=='Approved':
                count=s.query(FinancialPlanLine).filter_by(plan_id=plan.id).count()
                if count==0: return False,'برنامه بدون ردیف قابل تأیید نیست.'
            plan.status=status; plan.updated_at=datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action='UPDATE_FINANCIAL_PLAN_STATUS',
                           entity='FinancialPlan', details=f'{plan.id} -> {status}'))
            s.commit(); return True, 'وضعیت برنامه به‌روزرسانی شد.'

    def clone_scenario(self, plan_id, scenario, actor='system'):
        if scenario not in self.SCENARIOS: return False, 'سناریوی نامعتبر.'
        with SessionLocal() as s:
            source=s.get(FinancialPlan,int(plan_id))
            if not source: return False,'برنامه مبنا پیدا نشد.'
            if s.query(FinancialPlan).filter_by(fiscal_year=source.fiscal_year, scenario=scenario, status='Draft').first():
                return False,'سناریوی مقصد دارای پیش‌نویس است.'
            target=FinancialPlan(name=f'{source.name} - {scenario}', fiscal_year=source.fiscal_year,
                scenario=scenario, version=source.version+1, status='Draft', base_plan_id=source.id,
                notes=f'کپی از برنامه #{source.id}', created_by=actor, updated_at=datetime.utcnow())
            s.add(target); s.flush()
            for x in s.query(FinancialPlanLine).filter_by(plan_id=source.id).all():
                factor=1.0
                if scenario=='Optimistic': factor=1.10
                elif scenario=='Conservative': factor=0.90
                s.add(FinancialPlanLine(plan_id=target.id, period_month=x.period_month, department=x.department,
                    category=x.category, revenue_amount=round(x.revenue_amount*factor),
                    expense_amount=round(x.expense_amount*(1.0 if scenario=='Base' else (1.05 if scenario=='Conservative' else 0.97))),
                    capex_amount=x.capex_amount, notes=f'Scenario copy from #{source.id}', created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action='CLONE_FINANCIAL_PLAN',
                           entity='FinancialPlan', details=f'{source.id} -> {target.id} ({scenario})'))
            s.commit(); return True, f'سناریوی {scenario} ایجاد شد.'

    def actuals_by_month(self, year):
        year=self._valid_year(year)
        if not year: return {}
        # Fiscal year is Jalali in the UI; the application already stores Gregorian journal dates.
        # For planning, use existing localized conversion utility.
        from app.core.localization import jalali_to_gregorian, gregorian_to_jalali
        start=jalali_to_gregorian(year,1,1); end=jalali_to_gregorian(year+1,1,1)
        with SessionLocal() as s:
            rows=s.query(JournalEntry.entry_date, FinanceAccount.account_type,
                         func.coalesce(func.sum(JournalLine.debit-JournalLine.credit),0))
            rows=rows.join(JournalLine, JournalLine.entry_id==JournalEntry.id).join(FinanceAccount, FinanceAccount.id==JournalLine.account_id)
            rows=rows.filter(JournalEntry.status=='Posted', JournalEntry.entry_date>=datetime.combine(start,datetime.min.time()),
                             JournalEntry.entry_date<datetime.combine(end,datetime.min.time()))
            rows=rows.group_by(JournalEntry.entry_date, FinanceAccount.account_type).all()
            # Keep the mapping intentionally simple and stable: Gregorian month -> fiscal month fallback.
            result={m:{'revenue':0,'expense':0} for m in range(1,13)}
            for dt, typ, amount in rows:
                _, month, _ = gregorian_to_jalali(dt)
                amount=int(amount or 0)
                if typ=='Revenue': result.setdefault(month,{'revenue':0,'expense':0})['revenue'] += abs(amount)
                elif typ=='Expense': result.setdefault(month,{'revenue':0,'expense':0})['expense'] += max(0,amount)
            return result

    def dashboard(self, plan_id):
        with SessionLocal() as s:
            plan=s.get(FinancialPlan,int(plan_id))
            if not plan: return None
            rows=s.query(FinancialPlanLine).filter_by(plan_id=plan.id).all()
            return {
                'plan':plan, 'lines':rows,
                'revenue':sum(x.revenue_amount for x in rows),
                'expense':sum(x.expense_amount for x in rows),
                'capex':sum(x.capex_amount for x in rows),
                'net':sum(x.revenue_amount-x.expense_amount-x.capex_amount for x in rows),
                'months':len(set(x.period_month for x in rows)),
            }

    def rolling_forecast(self, plan_id):
        with SessionLocal() as s:
            plan=s.get(FinancialPlan,int(plan_id))
            if not plan: return []
            lines=s.query(FinancialPlanLine).filter_by(plan_id=plan.id).all()
            actual=self.actuals_by_month(plan.fiscal_year)
            result=[]
            for m in range(1,13):
                planned_rev=sum(x.revenue_amount for x in lines if x.period_month==m)
                planned_exp=sum(x.expense_amount for x in lines if x.period_month==m)
                planned_cap=sum(x.capex_amount for x in lines if x.period_month==m)
                act=actual.get(m,{'revenue':0,'expense':0})
                # If accounting has actual activity, use it; otherwise use plan.
                rev=act['revenue'] if act['revenue'] or act['expense'] else planned_rev
                exp=act['expense'] if act['revenue'] or act['expense'] else planned_exp
                net=rev-exp-planned_cap
                result.append((m,rev,exp,planned_cap,net))
            return result

    def save_snapshot(self, plan_id, actor='system'):
        rows=self.rolling_forecast(plan_id)
        if not rows: return False,'برنامه مالی پیدا نشد.'
        with SessionLocal() as s:
            plan=s.get(FinancialPlan,int(plan_id))
            for m,rev,exp,cap,net in rows:
                s.add(FinancialForecastSnapshot(plan_id=plan.id,forecast_month=m,projected_revenue=rev,
                    projected_expense=exp,projected_capex=cap,projected_net=net,
                    confidence='High' if (rev or exp) else 'Medium',created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='SAVE_FINANCIAL_FORECAST',
                           entity='FinancialForecastSnapshot',details=f'plan={plan.id}, rows={len(rows)}'))
            s.commit(); return True,'Snapshot پیش‌بینی مالی ذخیره شد.'
