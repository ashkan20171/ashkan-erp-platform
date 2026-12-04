from datetime import datetime
from datetime import datetime, timedelta
from app.db.models import SessionLocal, User, SecurityEvent, AuditLog
from app.core.security import hash_password, verify_password

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15

class SecurityService:
    def password_strength(self, password):
        score = 0
        if len(password) >= 8: score += 1
        if any(c.isupper() for c in password): score += 1
        if any(c.islower() for c in password): score += 1
        if any(c.isdigit() for c in password): score += 1
        if any(not c.isalnum() for c in password): score += 1
        return score

    def change_password(self, user_id, current_password, new_password):
        if self.password_strength(new_password) < 4:
            return False, "رمز جدید باید حداقل ۸ کاراکتر و ترکیبی از حروف بزرگ، کوچک، عدد و نماد باشد."
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user:
                return False, "کاربر پیدا نشد."
            if not verify_password(current_password, user.password_hash):
                s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="PASSWORD_CHANGE_FAILED", success=False, details="Current password mismatch"))
                s.commit()
                return False, "رمز فعلی صحیح نیست."
            user.password_hash = hash_password(new_password)
            user.password_changed_at = datetime.utcnow()
            user.require_password_change = False
            user.failed_login_attempts = 0
            s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="PASSWORD_CHANGED", details="User changed own password"))
            s.add(AuditLog(actor=user.username, username=user.username, action="CHANGE_PASSWORD", entity="User", details="Self password change"))
            s.commit()
            return True, "رمز عبور با موفقیت تغییر کرد."

    def profile(self, user_id):
        with SessionLocal() as s:
            return s.get(User, user_id)

    def update_profile(self, user_id, full_name, email, phone):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user or not full_name.strip():
                return False, "نام کامل الزامی است."
            user.full_name = full_name.strip()
            user.email = email.strip()
            user.phone = phone.strip()
            s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="PROFILE_UPDATED", details="User profile updated"))
            s.commit()
            return True, "پروفایل به‌روزرسانی شد."

    def security_events(self, user_id=None, limit=100):
        with SessionLocal() as s:
            q = s.query(SecurityEvent).order_by(SecurityEvent.created_at.desc())
            if user_id:
                q = q.filter(SecurityEvent.user_id == user_id)
            return q.limit(limit).all()

    def unlock_user(self, user_id):
        with SessionLocal() as s:
            user = s.get(User, user_id)
            if not user: return False
            user.failed_login_attempts = 0
            user.locked_until = None
            s.add(SecurityEvent(user_id=user.id, username=user.username, event_type="ACCOUNT_UNLOCKED", details="Administrator unlocked account"))
            s.commit()
            return True
