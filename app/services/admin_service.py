import shutil
from datetime import datetime
from sqlalchemy import or_
from app.core.config import DB_PATH, BACKUP_DIR
from app.core.security import hash_password
from app.db.models import (
    SessionLocal, User, Role, Permission, Workflow, WorkflowStep,
    ApprovalRequest, Notification, Document, SystemSetting,
    ReportDefinition, ScheduledReport, AuditLog, RolePermission, SecurityEvent
)

class AdminService:
    def dashboard(self):
        with SessionLocal() as s:
            return {
                "users": s.query(User).count(),
                "roles": s.query(Role).count(),
                "workflows": s.query(Workflow).count(),
                "pending": s.query(ApprovalRequest).filter_by(status="Pending").count(),
                "notifications": s.query(Notification).filter_by(read=False).count(),
                "documents": s.query(Document).count(),
                "reports": s.query(ReportDefinition).count(),
            }

    def workflows(self):
        with SessionLocal() as s:
            return s.query(Workflow).order_by(Workflow.id.desc()).all()

    def add_workflow(self, name, entity, steps):
        with SessionLocal() as s:
            w = Workflow(name=name, entity_type=entity)
            s.add(w)
            s.flush()
            for i, (title, role) in enumerate(steps, 1):
                s.add(WorkflowStep(workflow_id=w.id, step_no=i, title=title, approver_role=role))
            s.add(AuditLog(actor="admin", username="admin", action="CREATE_WORKFLOW", entity="Workflow", details=name))
            s.commit()

    def notifications(self):
        with SessionLocal() as s:
            return s.query(Notification).order_by(Notification.created_at.desc()).all()

    def documents(self):
        with SessionLocal() as s:
            return s.query(Document).order_by(Document.id.desc()).all()

    def add_document(self, name, typ, path, tags):
        with SessionLocal() as s:
            s.add(Document(name=name, document_type=typ, path=path, tags=tags))
            s.commit()

    def settings(self):
        with SessionLocal() as s:
            return s.query(SystemSetting).order_by(SystemSetting.key).all()

    def set_setting(self, key, value):
        with SessionLocal() as s:
            item = s.query(SystemSetting).filter_by(key=key).first()
            if not item:
                item = SystemSetting(key=key)
                s.add(item)
            item.value = value
            s.add(AuditLog(actor="admin", username="admin", action="SET_SETTING", entity="SystemSetting",
                            details=f"{key}={value}"))
            s.commit()

    def search(self, q):
        with SessionLocal() as s:
            out = []
            sources = [
                (User, [User.username, User.full_name]),
                (Workflow, [Workflow.name, Workflow.entity_type]),
                (Document, [Document.name, Document.tags]),
                (ReportDefinition, [ReportDefinition.name, ReportDefinition.source]),
            ]
            for cls, fields in sources:
                condition = [f.ilike(f"%{q}%") for f in fields]
                for item in s.query(cls).filter(or_(*condition)).limit(30).all():
                    label = getattr(item, "name", getattr(item, "username", str(item.id)))
                    out.append(f"{cls.__name__}: {label}")
            return out

    def reports(self):
        with SessionLocal() as s:
            return s.query(ReportDefinition).order_by(ReportDefinition.id.desc()).all()

    def add_report(self, name, source, columns, filters):
        with SessionLocal() as s:
            s.add(ReportDefinition(name=name, source=source, columns=columns, filters=filters))
            s.commit()

    def schedule_report(self, report_id, frequency, recipients):
        with SessionLocal() as s:
            s.add(ScheduledReport(report_id=report_id, frequency=frequency, recipients=recipients))
            s.commit()

    def audit(self):
        with SessionLocal() as s:
            return s.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(200).all()

    def permissions(self):
        with SessionLocal() as s:
            return s.query(Permission).order_by(Permission.code).all()

    def backup(self):
        target = BACKUP_DIR / f"ashkanerp_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy2(DB_PATH, target)
        return target

    def users(self):
        with SessionLocal() as s:
            return s.query(User).order_by(User.id.desc()).all()

    def roles(self):
        with SessionLocal() as s:
            return s.query(Role).order_by(Role.id).all()

    def set_user_role(self, user_id, role_id):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            role = s.get(Role, role_id)
            if not user or not role:
                return False
            user.role_id = role.id
            s.add(AuditLog(actor="admin", username="admin", action="CHANGE_USER_ROLE", entity="User", details=f"{user.username} -> {role.name}"))
            s.commit()
            return True

    def set_user_active(self, user_id, active):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user:
                return False
            user.is_active = bool(active)
            s.add(AuditLog(actor="admin", username="admin", action="CHANGE_USER_STATUS", entity="User", details=f"{user.username} active={active}"))
            s.commit()
            return True

    def reset_password(self, user_id, new_password):
        if len(new_password) < 8:
            return False
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user:
                return False
            user.password_hash = hash_password(new_password)
            s.add(AuditLog(actor="admin", username="admin", action="RESET_PASSWORD", entity="User", details=user.username))
            s.commit()
            return True


    def unlock_user(self, user_id):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user:
                return False
            user.failed_login_attempts = 0
            user.locked_until = None
            s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="ACCOUNT_UNLOCKED", details="Administrator unlocked account"))
            s.add(AuditLog(actor="admin", username="admin", action="UNLOCK_USER", entity="User", details=user.username))
            s.commit()
            return True

    def role_permissions(self, role_id):
        with SessionLocal() as s:
            granted = {x.permission_id for x in s.query(RolePermission).filter_by(role_id=role_id, granted=True).all()}
            permissions = s.query(Permission).order_by(Permission.code).all()
            return [(p, p.id in granted) for p in permissions]

    def save_role_permissions(self, role_id, permission_ids):
        with SessionLocal() as s:
            s.query(RolePermission).filter_by(role_id=role_id).delete()
            for pid in permission_ids:
                s.add(RolePermission(role_id=role_id, permission_id=pid, granted=True))
            s.add(AuditLog(actor="admin", username="admin", action="UPDATE_ROLE_PERMISSIONS", entity="Role", details=str(role_id)))
            s.commit()
