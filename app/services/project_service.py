from datetime import datetime
from datetime import datetime, date
from sqlalchemy import or_
from app.db.models import SessionLocal, Project, ProjectTask, ProjectMilestone, ProjectExpense

class ProjectService:
    def summary(self):
        today=date.today()
        with SessionLocal() as s:
            projects=s.query(Project).all()
            tasks=s.query(ProjectTask).all()
            return {
                "total":len(projects),
                "active":sum(p.status=="Active" for p in projects),
                "completed":sum(p.status=="Completed" for p in projects),
                "overdue":sum(p.status!="Completed" and p.end_date.date()<today for p in projects),
                "tasks_open":sum(t.status!="Done" for t in tasks),
                "budget":sum(p.budget for p in projects),
                "spent":sum(e.amount for e in s.query(ProjectExpense).all())
            }
    def projects(self, query=""):
        with SessionLocal() as s:
            q=s.query(Project)
            if query.strip():
                term=f"%{query.strip()}%"
                q=q.filter(or_(Project.code.ilike(term),Project.name.ilike(term),Project.client_name.ilike(term)))
            return q.order_by(Project.created_at.desc()).all()
    def create_project(self,code,name,client,manager,start,end,budget,description,actor):
        try:
            a=datetime.strptime(start,"%Y-%m-%d"); b=datetime.strptime(end,"%Y-%m-%d")
            if b<a: return False,"تاریخ پایان باید بعد از تاریخ شروع باشد."
            if not code.strip() or not name.strip(): return False,"کد و نام پروژه الزامی است."
            with SessionLocal() as s:
                if s.query(Project).filter_by(code=code.strip()).first(): return False,"کد پروژه تکراری است."
                s.add(Project(code=code.strip(),name=name.strip(),client_name=client.strip(),manager=manager.strip(),
                    start_date=a,end_date=b,budget=max(0,int(budget or 0)),description=description.strip(),
                    created_by=actor,status="Planning",progress=0))
                s.commit()
            return True,"پروژه با موفقیت ایجاد شد."
        except ValueError: return False,"تاریخ‌ها باید YYYY-MM-DD و بودجه عددی باشد."
        except Exception as e: return False,f"خطا در ایجاد پروژه: {e}"
    def update_project(self,project_id,status,progress):
        try: progress=max(0,min(100,int(progress)))
        except ValueError: return False,"درصد پیشرفت نامعتبر است."
        if status not in ("Planning","Active","On Hold","Completed","Cancelled"): return False,"وضعیت نامعتبر است."
        with SessionLocal() as s:
            p=s.get(Project,project_id)
            if not p: return False,"پروژه پیدا نشد."
            p.status=status; p.progress=progress
            s.commit()
        return True,"وضعیت و پیشرفت پروژه به‌روزرسانی شد."
    def tasks(self,project_id=None):
        with SessionLocal() as s:
            q=s.query(ProjectTask)
            if project_id: q=q.filter_by(project_id=project_id)
            return q.order_by(ProjectTask.due_date).all()
    def create_task(self,project_id,title,assignee,priority,start,due,estimate):
        try:
            a=datetime.strptime(start,"%Y-%m-%d"); b=datetime.strptime(due,"%Y-%m-%d")
            if b<a: return False,"موعد تحویل نمی‌تواند قبل از شروع باشد."
            with SessionLocal() as s:
                if not s.get(Project,project_id): return False,"پروژه پیدا نشد."
                s.add(ProjectTask(project_id=project_id,title=title.strip(),assignee=assignee.strip(),
                    priority=priority,status="Todo",start_date=a,due_date=b,estimated_hours=max(0,int(estimate or 0))))
                s.commit()
            return True,"وظیفه ثبت شد."
        except ValueError: return False,"تاریخ یا ساعت تخمینی نامعتبر است."
    def update_task(self,task_id,status,actual_hours=None):
        if status not in ("Todo","In Progress","Blocked","Done"): return False,"وضعیت نامعتبر است."
        with SessionLocal() as s:
            t=s.get(ProjectTask,task_id)
            if not t: return False,"وظیفه پیدا نشد."
            t.status=status
            if actual_hours is not None: t.actual_hours=max(0,int(actual_hours))
            s.commit()
        return True,"وظیفه به‌روزرسانی شد."
    def milestones(self,project_id=None):
        with SessionLocal() as s:
            q=s.query(ProjectMilestone)
            if project_id: q=q.filter_by(project_id=project_id)
            return q.order_by(ProjectMilestone.due_date).all()
    def add_milestone(self,project_id,title,due,notes=""):
        try:
            d=datetime.strptime(due,"%Y-%m-%d")
            with SessionLocal() as s:
                if not s.get(Project,project_id): return False,"پروژه پیدا نشد."
                s.add(ProjectMilestone(project_id=project_id,title=title.strip(),due_date=d,notes=notes.strip()))
                s.commit()
            return True,"نقطه عطف ثبت شد."
        except ValueError: return False,"تاریخ باید YYYY-MM-DD باشد."
    def add_expense(self,project_id,title,amount,expense_date,category="General",notes=""):
        try:
            d=datetime.strptime(expense_date,"%Y-%m-%d"); value=max(0,int(amount))
            with SessionLocal() as s:
                if not s.get(Project,project_id): return False,"پروژه پیدا نشد."
                s.add(ProjectExpense(project_id=project_id,title=title.strip(),amount=value,expense_date=d,
                    category=category,notes=notes.strip()))
                s.commit()
            return True,"هزینه پروژه ثبت شد."
        except ValueError: return False,"تاریخ یا مبلغ نامعتبر است."
    def expenses(self,project_id=None):
        with SessionLocal() as s:
            q=s.query(ProjectExpense)
            if project_id: q=q.filter_by(project_id=project_id)
            return q.order_by(ProjectExpense.expense_date.desc()).all()
