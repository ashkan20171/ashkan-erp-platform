from datetime import datetime
from datetime import datetime, timedelta
from app.db.models import SessionLocal, User, Role, Permission, RolePermission, AuditLog, SecurityEvent
from app.core.security import hash_password, verify_password

class AuthService:
    def authenticate(self, username, password):
        username = username.strip()
        with SessionLocal() as s:
            user = s.query(User).filter_by(username=username).first()
            if not user:
                s.add(SecurityEvent(username=username or "unknown", event_type="LOGIN_FAILED", success=False, details="Unknown username"))
                s.commit()
                return None
            now = datetime.utcnow()
            if user.locked_until and user.locked_until > now:
                s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="LOGIN_BLOCKED", success=False, details="Account temporarily locked"))
                s.commit()
                return None
            if not user.is_active or not verify_password(password, user.password_hash):
                user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
                if user.failed_login_attempts >= 5:
                    user.locked_until = now + timedelta(minutes=15)
                    event = "ACCOUNT_LOCKED"
                else:
                    event = "LOGIN_FAILED"
                s.add(SecurityEvent(user_id=user.id, username=user.username, event_type=event, success=False, details=f"Failed attempts: {user.failed_login_attempts}"))
                s.commit()
                return None
            user.failed_login_attempts = 0
            user.locked_until = None
            user.last_login = now
            if not user.password_changed_at:
                user.password_changed_at = now
            s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="LOGIN_SUCCESS", details="Successful login"))
            s.add(AuditLog(actor=user.username, username=user.username, action="LOGIN", entity="User", details="Successful login"))
            s.commit()
            return {"id": user.id, "username": user.username, "full_name": user.full_name, "role_id": user.role_id, "require_password_change": user.require_password_change}

    def register(self, username, full_name, password):
        username = username.strip()
        full_name = full_name.strip()
        if len(username) < 3 or len(password) < 8 or not full_name:
            return False, "نام کاربری، نام کامل و رمز عبور معتبر الزامی است."
        with SessionLocal() as s:
            if s.query(User).filter_by(username=username).first():
                return False, "این نام کاربری قبلاً ثبت شده است."
            role = s.query(Role).filter_by(name="User").first()
            user = User(username=username, full_name=full_name, password_hash=hash_password(password), role_id=role.id if role else None)
            s.add(user)
            s.flush()
            s.add(AuditLog(actor=username, username=username, action="REGISTER", entity="User", details="New user registration"))
            s.commit()
            return True, "ثبت‌نام با موفقیت انجام شد. اکنون می‌توانید وارد شوید."

    def permissions(self, user_id):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user or not user.role_id:
                return set()
            rows = (
                s.query(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .filter(RolePermission.role_id == user.role_id, RolePermission.granted.is_(True))
                .all()
            )
            return {r[0] for r in rows}

    def role_title(self, user_id):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            role = s.get(Role, user.role_id) if user and user.role_id else None
            return role.title_fa if role else "کاربر"
