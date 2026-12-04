from datetime import datetime, timedelta
from app.db.models import SessionLocal, Workflow, WorkflowStep, WorkflowExecution, WorkflowActionLog, WorkflowSLA, WorkflowDelegation, Notification, User, Role

class EnterpriseWorkflowService:
    def overview(self):
        with SessionLocal() as s:
            total=s.query(WorkflowExecution).count()
            pending=s.query(WorkflowExecution).filter_by(status="Pending").count()
            approved=s.query(WorkflowExecution).filter_by(status="Approved").count()
            rejected=s.query(WorkflowExecution).filter_by(status="Rejected").count()
            escalated=s.query(WorkflowExecution).filter_by(escalated=True).count()
            overdue=s.query(WorkflowExecution).filter(WorkflowExecution.status=="Pending", WorkflowExecution.due_at.is_not(None), WorkflowExecution.due_at < datetime.utcnow()).count()
            return dict(total=total,pending=pending,approved=approved,rejected=rejected,escalated=escalated,overdue=overdue)

    def executions(self, status=None):
        with SessionLocal() as s:
            q=s.query(WorkflowExecution)
            if status: q=q.filter_by(status=status)
            return q.order_by(WorkflowExecution.created_at.desc()).limit(500).all()

    def configure_sla(self, workflow_id, step_hours, escalation_hours, escalation_role, auto_approve, actor):
        if step_hours < 1 or escalation_hours < step_hours: return False,"زمان SLA نامعتبر است."
        with SessionLocal() as s:
            row=s.query(WorkflowSLA).filter_by(workflow_id=workflow_id).first()
            if not row:
                row=WorkflowSLA(workflow_id=workflow_id)
                s.add(row)
            row.step_hours=step_hours; row.escalation_hours=escalation_hours
            row.escalation_role=escalation_role.strip() or "Administrator"
            row.auto_approve=bool(auto_approve); row.active=True; row.updated_by=actor; row.updated_at=datetime.utcnow()
            s.commit()
        return True,"SLA گردش‌کار ذخیره شد."

    def slas(self):
        with SessionLocal() as s: return s.query(WorkflowSLA).order_by(WorkflowSLA.id.desc()).all()

    def scan_sla(self, actor):
        escalated=auto=0; now=datetime.utcnow()
        with SessionLocal() as s:
            runs=s.query(WorkflowExecution).filter_by(status="Pending").all()
            for run in runs:
                if not run.due_at or run.due_at > now: continue
                step=s.query(WorkflowStep).filter_by(workflow_id=run.workflow_id,step_no=run.current_step).first()
                sla=s.query(WorkflowSLA).filter_by(workflow_id=run.workflow_id,active=True).first()
                target=(sla.escalation_role if sla else (step.escalation_role if step else "Administrator"))
                if not run.escalated:
                    run.escalated=True
                    s.add(WorkflowActionLog(execution_id=run.id,step_no=run.current_step,actor=actor,action="Escalated",comment=f"SLA exceeded; escalated to {target}"))
                    s.add(WorkflowEscalation(execution_id=run.id,step_no=run.current_step,escalated_to=target,reason="SLA exceeded"))
                    self._notify_role(s,target,"Workflow Escalation",f"درخواست {run.entity_title} از SLA عبور کرده است.")
                    escalated+=1
                if sla and sla.auto_approve and step and step.allow_auto_approve:
                    run.status="Approved"; run.completed_at=now
                    s.add(WorkflowActionLog(execution_id=run.id,step_no=run.current_step,actor="system",action="AutoApproved",comment="Automatic approval after configured SLA"))
                    auto+=1
            s.commit()
        return escalated,auto

    def delegations(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(WorkflowDelegation)
            if active_only: q=q.filter_by(active=True)
            return q.order_by(WorkflowDelegation.id.desc()).all()

    def create_delegation(self, from_user, to_user, starts_at, ends_at, reason, actor):
        if not from_user.strip() or not to_user.strip(): return False,"مبدأ و مقصد Delegation الزامی است."
        if from_user.strip()==to_user.strip(): return False,"مبدأ و مقصد نمی‌توانند یکسان باشند."
        with SessionLocal() as s:
            s.add(WorkflowDelegation(from_user=from_user.strip(),to_user=to_user.strip(),starts_at=starts_at,ends_at=ends_at,reason=reason.strip(),created_by=actor))
            s.commit()
        return True,"Delegation ثبت شد."

    def toggle_delegation(self, delegation_id, active):
        with SessionLocal() as s:
            row=s.get(WorkflowDelegation,delegation_id)
            if not row: return False,"Delegation پیدا نشد."
            row.active=bool(active); s.commit()
        return True,"وضعیت Delegation تغییر کرد."

    def _notify_role(self,s,role_name,title,message):
        users=s.query(User).join(Role,User.role_id==Role.id).filter(Role.name==role_name,User.is_active.is_(True)).all()
        for user in users: s.add(Notification(user_id=user.id,title=title,message=message))
