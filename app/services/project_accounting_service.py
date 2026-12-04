from datetime import datetime, date
from sqlalchemy import func
from app.db.models import SessionLocal, Project, ProjectExpense, ProjectTask, PayrollLine, Employee, ProjectCostEntry, ProjectRevenueEntry, ProjectBudgetSnapshot

class ProjectAccountingService:
    def summary(self):
        with SessionLocal() as s:
            projects=s.query(Project).all()
            costs=s.query(ProjectCostEntry).filter(ProjectCostEntry.status=="Posted").all()
            revenues=s.query(ProjectRevenueEntry).filter(ProjectRevenueEntry.status=="Posted").all()
            return {
                "projects":len(projects),
                "cost":sum(x.amount for x in costs),
                "revenue":sum(x.amount for x in revenues),
                "profit":sum(x.amount for x in revenues)-sum(x.amount for x in costs),
                "margin": round(((sum(x.amount for x in revenues)-sum(x.amount for x in costs))/sum(x.amount for x in revenues))*100,2) if revenues and sum(x.amount for x in revenues) else 0,
            }

    def project_pnl(self, project_id):
        with SessionLocal() as s:
            p=s.get(Project, project_id)
            if not p: return None
            costs=s.query(ProjectCostEntry).filter_by(project_id=project_id,status="Posted").all()
            revenues=s.query(ProjectRevenueEntry).filter_by(project_id=project_id,status="Posted").all()
            legacy=s.query(ProjectExpense).filter_by(project_id=project_id).all()
            legacy_total=sum(x.amount for x in legacy)
            total_cost=sum(x.amount for x in costs)+legacy_total
            total_rev=sum(x.amount for x in revenues)
            return {"project":p,"costs":costs,"revenues":revenues,"legacy_expenses":legacy,"cost":total_cost,"revenue":total_rev,"profit":total_rev-total_cost,"margin":round(((total_rev-total_cost)/total_rev)*100,2) if total_rev else 0,"budget":p.budget,"budget_variance":p.budget-total_cost,"cost_to_budget_pct":round((total_cost/p.budget)*100,2) if p.budget else 0}

    def all_project_pnl(self):
        with SessionLocal() as s:
            projects=s.query(Project).order_by(Project.name).all()
            out=[]
            for p in projects:
                costs=sum(x.amount for x in s.query(ProjectCostEntry).filter_by(project_id=p.id,status="Posted").all())+sum(x.amount for x in s.query(ProjectExpense).filter_by(project_id=p.id).all())
                revenue=sum(x.amount for x in s.query(ProjectRevenueEntry).filter_by(project_id=p.id,status="Posted").all())
                out.append({"id":p.id,"code":p.code,"name":p.name,"budget":p.budget,"cost":costs,"revenue":revenue,"profit":revenue-costs,"progress":p.progress})
            return out

    def add_cost(self, project_id, cost_type, description, amount, quantity, unit_cost, cost_date, source_type, source_id, actor, notes=""):
        try:
            d=datetime.strptime(cost_date,"%Y-%m-%d"); amount=max(0,int(amount)); qty=max(1,int(quantity)); unit=max(0,int(unit_cost))
            if amount==0 and unit: amount=qty*unit
            with SessionLocal() as s:
                if not s.get(Project,project_id): return False,"پروژه پیدا نشد."
                s.add(ProjectCostEntry(project_id=project_id,cost_type=cost_type,description=description.strip(),amount=amount,quantity=qty,unit_cost=unit,cost_date=d,source_type=source_type,source_id=str(source_id or ""),created_by=actor,notes=notes.strip()))
                s.commit()
            return True,"هزینه پروژه ثبت شد."
        except (ValueError,TypeError): return False,"مبلغ، تعداد یا تاریخ نامعتبر است."

    def add_revenue(self, project_id, description, amount, revenue_date, source_type, source_id, actor, notes=""):
        try:
            d=datetime.strptime(revenue_date,"%Y-%m-%d"); amount=max(0,int(amount))
            if amount<=0: return False,"مبلغ درآمد باید بزرگ‌تر از صفر باشد."
            with SessionLocal() as s:
                if not s.get(Project,project_id): return False,"پروژه پیدا نشد."
                s.add(ProjectRevenueEntry(project_id=project_id,description=description.strip(),amount=amount,revenue_date=d,source_type=source_type,source_id=str(source_id or ""),created_by=actor,notes=notes.strip()))
                s.commit()
            return True,"درآمد پروژه ثبت شد."
        except (ValueError,TypeError): return False,"مبلغ یا تاریخ نامعتبر است."

    def record_task_labor(self, project_id, task_id, hours, hourly_rate, actor, work_date=None, employee_id=None):
        try:
            hours=max(0,int(hours)); rate=max(0,int(hourly_rate)); amount=hours*rate; d=datetime.strptime(work_date or date.today().strftime("%Y-%m-%d"),"%Y-%m-%d")
            with SessionLocal() as s:
                task=s.get(ProjectTask,task_id)
                if not task or task.project_id!=project_id: return False,"وظیفه انتخاب‌شده متعلق به این پروژه نیست."
                task.actual_hours=max(task.actual_hours,hours)
                s.add(ProjectCostEntry(project_id=project_id,cost_type="Labor",source_type="ProjectTask",source_id=str(task_id),description=f"نیروی انسانی: {task.title}",amount=amount,quantity=hours,unit_cost=rate,cost_date=d,created_by=actor,notes=(f"employee_id={employee_id}" if employee_id else "")))
                s.commit()
            return True,"هزینه نیروی انسانی پروژه ثبت شد."
        except (ValueError,TypeError): return False,"ساعت یا نرخ نامعتبر است."

    def snapshot(self, project_id, forecast_cost, forecast_revenue, actor, notes=""):
        with SessionLocal() as s:
            pnl=self.project_pnl(project_id)
            if not pnl: return False,"پروژه پیدا نشد."
            s.add(ProjectBudgetSnapshot(project_id=project_id,budget_amount=pnl["budget"],actual_cost=pnl["cost"],actual_revenue=pnl["revenue"],forecast_cost=max(0,int(forecast_cost)),forecast_revenue=max(0,int(forecast_revenue)),created_by=actor,notes=notes.strip()))
            s.commit()
        return True,"Snapshot مالی پروژه ثبت شد."

    def snapshots(self, project_id=None):
        with SessionLocal() as s:
            q=s.query(ProjectBudgetSnapshot)
            if project_id: q=q.filter_by(project_id=project_id)
            return q.order_by(ProjectBudgetSnapshot.snapshot_date.desc()).all()
