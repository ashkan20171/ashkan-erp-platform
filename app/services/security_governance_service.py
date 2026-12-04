from datetime import datetime, timedelta
from app.db.models import SessionLocal, User, Role, SecurityEvent, SecurityPolicy, SecurityAccessReview, SecurityGovernanceEvent, AuditLog

DEFAULT_POLICIES = [
    ("password_min_length", "حداقل طول رمز عبور", "8", "حداقل تعداد کاراکتر رمز عبور"),
    ("password_expiry_days", "انقضای رمز عبور (روز)", "90", "پس از این تعداد روز، تغییر رمز توصیه می‌شود"),
    ("max_failed_attempts", "حداکثر تلاش ناموفق", "5", "تعداد تلاش ناموفق پیش از قفل موقت"),
    ("session_timeout_minutes", "مهلت نشست (دقیقه)", "30", "سیاست سازمانی زمان نشست"),
    ("privileged_review_days", "دوره بازبینی دسترسی ویژه", "30", "دوره پیشنهادی برای Access Review"),
]

class SecurityGovernanceService:
    def seed_policies(self, actor="system"):
        with SessionLocal() as s:
            for key, title, value, desc in DEFAULT_POLICIES:
                if not s.query(SecurityPolicy).filter_by(policy_key=key).first():
                    s.add(SecurityPolicy(policy_key=key, title=title, value=value, description=desc, updated_by=actor))
            s.commit()

    def policies(self):
        self.seed_policies()
        with SessionLocal() as s:
            return s.query(SecurityPolicy).order_by(SecurityPolicy.id).all()

    def save_policy(self, policy_id, value, actor):
        with SessionLocal() as s:
            item=s.get(SecurityPolicy, policy_id)
            if not item: return False, "سیاست پیدا نشد."
            if not str(value).strip(): return False, "مقدار سیاست الزامی است."
            item.value=str(value).strip(); item.updated_by=actor; item.updated_at=datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action="UPDATE_SECURITY_POLICY", entity="SecurityPolicy", details=f"{item.policy_key}={item.value}"))
            s.commit(); return True, "سیاست امنیتی ذخیره شد."

    def dashboard(self):
        with SessionLocal() as s:
            users=s.query(User).all(); now=datetime.utcnow()
            locked=sum(1 for u in users if u.locked_until and u.locked_until>now)
            inactive=sum(1 for u in users if not u.is_active)
            password_expiry=90
            pol=s.query(SecurityPolicy).filter_by(policy_key="password_expiry_days").first()
            if pol:
                try: password_expiry=int(pol.value)
                except ValueError: pass
            stale=sum(1 for u in users if u.password_changed_at and (now-u.password_changed_at).days>=password_expiry)
            failed=s.query(SecurityEvent).filter(SecurityEvent.success.is_(False)).count()
            open_reviews=s.query(SecurityAccessReview).filter(SecurityAccessReview.status.in_(["Open","In Progress"])).count()
            open_gov=s.query(SecurityGovernanceEvent).filter(SecurityGovernanceEvent.status=="Open").count()
            score=max(0,100-(locked*8)-(stale*4)-(open_reviews*5)-(open_gov*7))
            return {"users":len(users),"locked":locked,"inactive":inactive,"stale_passwords":stale,"failed_events":failed,"open_reviews":open_reviews,"open_governance":open_gov,"score":score}

    def users(self):
        with SessionLocal() as s:
            rows=[]; now=datetime.utcnow()
            for u in s.query(User).order_by(User.username).all():
                role=s.get(Role,u.role_id) if u.role_id else None
                status="فعال" if u.is_active else "غیرفعال"
                if u.locked_until and u.locked_until>now: status="قفل موقت"
                rows.append((u.id,u.username,role.name if role else "-",status,u.failed_login_attempts or 0,u.password_changed_at))
            return rows

    def unlock(self,user_id,actor):
        with SessionLocal() as s:
            u=s.get(User,user_id)
            if not u:return False,"کاربر پیدا نشد."
            u.failed_login_attempts=0;u.locked_until=None
            s.add(SecurityEvent(user_id=u.id,username=u.username,event_type="ACCOUNT_UNLOCKED",details=f"Unlocked by {actor}"))
            s.add(AuditLog(actor=actor,username=actor,action="UNLOCK_ACCOUNT",entity="User",details=u.username))
            s.commit();return True,"حساب کاربر باز شد."

    def create_review(self, scope, reviewer, days=30):
        with SessionLocal() as s:
            no=f"AR-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
            item=SecurityAccessReview(review_no=no,scope=scope,reviewer=reviewer,due_date=datetime.utcnow()+timedelta(days=days))
            s.add(item);s.add(AuditLog(actor=reviewer,username=reviewer,action="CREATE_ACCESS_REVIEW",entity="SecurityAccessReview",details=f"{no} / {scope}"));s.commit();return item

    def reviews(self):
        with SessionLocal() as s:return s.query(SecurityAccessReview).order_by(SecurityAccessReview.created_at.desc()).all()

    def complete_review(self,review_id,findings,actor):
        with SessionLocal() as s:
            r=s.get(SecurityAccessReview,review_id)
            if not r:return False,"بازبینی پیدا نشد."
            r.status="Completed";r.findings=findings.strip();r.completed_at=datetime.utcnow()
            s.add(AuditLog(actor=actor,username=actor,action="COMPLETE_ACCESS_REVIEW",entity="SecurityAccessReview",details=r.review_no));s.commit();return True,"بازبینی تکمیل شد."

    def governance_events(self):
        with SessionLocal() as s:return s.query(SecurityGovernanceEvent).order_by(SecurityGovernanceEvent.created_at.desc()).limit(200).all()

    def detect(self,actor):
        created=0
        with SessionLocal() as s:
            now=datetime.utcnow()
            locked=[u for u in s.query(User).all() if u.locked_until and u.locked_until>now]
            for u in locked:
                exists=s.query(SecurityGovernanceEvent).filter_by(event_type="LOCKED_ACCOUNT",title=f"حساب قفل‌شده: {u.username}",status="Open").first()
                if not exists:
                    s.add(SecurityGovernanceEvent(event_type="LOCKED_ACCOUNT",severity="High",title=f"حساب قفل‌شده: {u.username}",details="حساب به علت تلاش‌های ناموفق قفل شده است.",owner="Administrator"));created+=1
            stale=[u for u in s.query(User).all() if u.password_changed_at and (now-u.password_changed_at).days>=90]
            for u in stale:
                title=f"رمز منقضی/قدیمی: {u.username}"
                if not s.query(SecurityGovernanceEvent).filter_by(event_type="STALE_PASSWORD",title=title,status="Open").first():
                    s.add(SecurityGovernanceEvent(event_type="STALE_PASSWORD",severity="Medium",title=title,details="رمز عبور نیازمند بازبینی است.",owner="Administrator"));created+=1
            s.add(AuditLog(actor=actor,username=actor,action="SECURITY_GOVERNANCE_SCAN",entity="SecurityGovernanceEvent",details=f"Created {created} findings"));s.commit()
        return created

    def resolve(self,event_id,actor):
        with SessionLocal() as s:
            e=s.get(SecurityGovernanceEvent,event_id)
            if not e:return False,"رویداد پیدا نشد."
            e.status="Resolved";e.resolved_at=datetime.utcnow();s.add(AuditLog(actor=actor,username=actor,action="RESOLVE_SECURITY_FINDING",entity="SecurityGovernanceEvent",details=e.title));s.commit();return True,"مورد امنیتی رفع شد."
