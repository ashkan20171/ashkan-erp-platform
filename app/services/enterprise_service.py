from sqlalchemy import text
from app.db.models import engine, SessionLocal, User, Workflow, AuditLog

class EnterpriseService:
    def health(self):
        checks = {}
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            checks["database"] = "OK"
        with SessionLocal() as s:
            checks["users"] = s.query(User).count()
            checks["workflows"] = s.query(Workflow).count()
            checks["audit_logs"] = s.query(AuditLog).count()
        return checks
