from datetime import datetime, timedelta
from app.db.models import (SessionLocal, Workflow, WorkflowStep, WorkflowExecution,
    WorkflowActionLog, ApprovalRequest, Notification, AutomationRule, AutomationExecution, User, Role, WorkflowSLA)

class WorkflowAutomationService:
    def workflows(self):
        with SessionLocal() as s:
            return s.query(Workflow).order_by(Workflow.id.desc()).all()
    def steps(self, workflow_id):
        with SessionLocal() as s:
            return s.query(WorkflowStep).filter_by(workflow_id=workflow_id).order_by(WorkflowStep.step_no).all()
    def create_workflow(self,name,entity_type,steps):
        if not name.strip() or not entity_type.strip() or not steps: return False,"نام، نوع موجودیت و حداقل یک مرحله لازم است."
        with SessionLocal() as s:
            w=Workflow(name=name.strip(),entity_type=entity_type.strip(),active=True); s.add(w); s.flush()
            for i,(title,role) in enumerate(steps,1):
                if title.strip(): s.add(WorkflowStep(workflow_id=w.id,step_no=i,title=title.strip(),approver_role=role.strip() or "Administrator"))
            s.commit()
        return True,"گردش‌کار ایجاد شد."
    def start(self,workflow_id,entity_type,entity_id,title,requester):
        with SessionLocal() as s:
            w=s.get(Workflow,workflow_id)
            if not w or not w.active: return False,"گردش‌کار فعال پیدا نشد."
            steps=s.query(WorkflowStep).filter_by(workflow_id=workflow_id).order_by(WorkflowStep.step_no).all()
            if not steps: return False,"برای این گردش‌کار مرحله‌ای تعریف نشده است."
            sla=s.query(WorkflowSLA).filter_by(workflow_id=workflow_id,active=True).first()
            step_hours=(sla.step_hours if sla else getattr(steps[0], "sla_hours", 24))
            run=WorkflowExecution(workflow_id=workflow_id,entity_type=entity_type,entity_id=str(entity_id),
                entity_title=title.strip(),requester=requester,current_step=steps[0].step_no,status="Pending",
                due_at=datetime.utcnow()+timedelta(hours=max(1,step_hours)),priority="Normal")
            s.add(run); s.flush()
            s.add(ApprovalRequest(workflow_id=workflow_id,entity_type=entity_type,entity_id=str(entity_id),
                current_step=steps[0].step_no,status="Pending"))
            self._notify_role(s,steps[0].approver_role,"درخواست تأیید جدید",f"{title} در انتظار بررسی شماست.")
            s.add(WorkflowActionLog(execution_id=run.id,step_no=steps[0].step_no,actor=requester,action="Submitted"))
            s.commit()
            return True,f"درخواست با شناسه {run.id} ثبت شد."
    def _notify_role(self,s,role_name,title,message):
        users=s.query(User).join(Role,User.role_id==Role.id).filter(Role.name==role_name,User.is_active.is_(True)).all()
        for user in users: s.add(Notification(user_id=user.id,title=title,message=message))
    def executions(self, status=None):
        with SessionLocal() as s:
            q=s.query(WorkflowExecution)
            if status: q=q.filter_by(status=status)
            return q.order_by(WorkflowExecution.created_at.desc()).all()
    def decide(self,execution_id,actor,actor_role,decision,comment=""):
        if decision not in ("Approved","Rejected"): return False,"تصمیم نامعتبر است."
        with SessionLocal() as s:
            run=s.get(WorkflowExecution,execution_id)
            if not run or run.status!="Pending": return False,"درخواست در انتظار پیدا نشد."
            step=s.query(WorkflowStep).filter_by(workflow_id=run.workflow_id,step_no=run.current_step).first()
            if not step: return False,"مرحله جاری گردش‌کار پیدا نشد."
            if actor_role not in ("Administrator",step.approver_role): return False,"نقش شما مجاز به تأیید این مرحله نیست."
            s.add(WorkflowActionLog(execution_id=run.id,step_no=run.current_step,actor=actor,action=decision,comment=comment))
            if decision=="Rejected":
                run.status="Rejected"; run.completed_at=datetime.utcnow()
            else:
                next_step=s.query(WorkflowStep).filter(WorkflowStep.workflow_id==run.workflow_id,
                    WorkflowStep.step_no>run.current_step).order_by(WorkflowStep.step_no).first()
                if next_step:
                    run.current_step=next_step.step_no
                    sla=s.query(WorkflowSLA).filter_by(workflow_id=run.workflow_id,active=True).first()
                    step_hours=(sla.step_hours if sla else getattr(next_step, "sla_hours", 24))
                    run.due_at=datetime.utcnow()+timedelta(hours=max(1,step_hours))
                    run.escalated=False
                    self._notify_role(s,next_step.approver_role,"درخواست تأیید ارجاع شد",f"{run.entity_title} در انتظار بررسی شماست.")
                else:
                    run.status="Approved"; run.completed_at=datetime.utcnow()
            s.query(ApprovalRequest).filter_by(workflow_id=run.workflow_id,entity_type=run.entity_type,
                entity_id=run.entity_id).update({"status":run.status,"current_step":run.current_step})
            s.commit()
        return True,"تصمیم ثبت شد."
    def history(self,execution_id):
        with SessionLocal() as s:
            return s.query(WorkflowActionLog).filter_by(execution_id=execution_id).order_by(WorkflowActionLog.created_at).all()
    def rules(self):
        with SessionLocal() as s: return s.query(AutomationRule).order_by(AutomationRule.id.desc()).all()
    def create_rule(self,name,event_key,action_type,target_user,message,actor):
        if not name.strip() or not event_key.strip(): return False,"نام قانون و رویداد الزامی است."
        if action_type not in ("Notify","Audit"): return False,"نوع اقدام پشتیبانی نمی‌شود."
        with SessionLocal() as s:
            s.add(AutomationRule(name=name.strip(),event_key=event_key.strip(),action_type=action_type,
                target_user=target_user.strip(),message_template=message.strip(),created_by=actor))
            s.commit()
        return True,"قانون اتوماسیون ثبت شد."
    def toggle_rule(self,rule_id,enabled):
        with SessionLocal() as s:
            rule=s.get(AutomationRule,rule_id)
            if not rule: return False,"قانون پیدا نشد."
            rule.enabled=bool(enabled); s.commit()
        return True,"وضعیت قانون تغییر کرد."
    def emit_event(self,event_key,event_ref="",payload=None):
        payload=payload or {}; executed=0
        with SessionLocal() as s:
            rules=s.query(AutomationRule).filter_by(event_key=event_key,enabled=True).all()
            for rule in rules:
                try:
                    message=rule.message_template.format(**{k:str(v) for k,v in payload.items()}) if rule.message_template else f"رویداد {event_key} رخ داد."
                except (KeyError, ValueError, IndexError):
                    message=rule.message_template or f"رویداد {event_key} رخ داد."
                if rule.action_type=="Notify":
                    user=s.query(User).filter_by(username=rule.target_user,is_active=True).first() if rule.target_user else None
                    if user: s.add(Notification(user_id=user.id,title=rule.name,message=message))
                    else: s.add(Notification(title=rule.name,message=message))
                s.add(AutomationExecution(rule_id=rule.id,event_key=event_key,event_ref=str(event_ref),
                    result="Success",details=message)); executed+=1
            s.commit()
        return executed
    def automation_logs(self):
        with SessionLocal() as s: return s.query(AutomationExecution).order_by(AutomationExecution.executed_at.desc()).limit(200).all()
