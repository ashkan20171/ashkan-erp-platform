from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import SessionLocal, AuditLog, SecurityEvent, ComplianceReview, ComplianceEvidence

class ComplianceAuditService:
    """Phase 110: compliance controls, audit analytics and evidence tracking."""

    def dashboard(self, days=30):
        days = max(int(days or 30), 1)
        since = datetime.utcnow() - timedelta(days=days)
        with SessionLocal() as s:
            audit_count = s.query(AuditLog).filter(AuditLog.created_at >= since).count()
            security_count = s.query(SecurityEvent).filter(SecurityEvent.created_at >= since).count()
            failed_security = s.query(SecurityEvent).filter(SecurityEvent.created_at >= since, SecurityEvent.success.is_(False)).count()
            privileged = s.query(AuditLog).filter(
                AuditLog.created_at >= since,
                AuditLog.action.in_(["CHANGE_ROLE", "SET_USER_ACTIVE", "RESET_PASSWORD", "ACCOUNT_UNLOCKED", "GROUP_CONSOLIDATION", "INTERCOMPANY_ELIMINATION"])
            ).count()
            evidence = s.query(ComplianceEvidence).filter(ComplianceEvidence.created_at >= since).count()
            open_reviews = s.query(ComplianceReview).filter(ComplianceReview.status.in_(["Open", "In Review"])).count()
            risk = min(100, failed_security * 8 + open_reviews * 5 + max(privileged - 20, 0) * 2)
            return {
                "audit_events": audit_count, "security_events": security_count,
                "failed_security": failed_security, "privileged_actions": privileged,
                "evidence": evidence, "open_reviews": open_reviews,
                "compliance_risk": risk, "health_score": max(0, 100-risk)
            }

    def audit_events(self, days=30, limit=200):
        since = datetime.utcnow() - timedelta(days=max(int(days or 30), 1))
        with SessionLocal() as s:
            return s.query(AuditLog).filter(AuditLog.created_at >= since).order_by(AuditLog.created_at.desc()).limit(limit).all()

    def security_events(self, days=30, limit=200):
        since = datetime.utcnow() - timedelta(days=max(int(days or 30), 1))
        with SessionLocal() as s:
            return s.query(SecurityEvent).filter(SecurityEvent.created_at >= since).order_by(SecurityEvent.created_at.desc()).limit(limit).all()

    def privileged_actions(self, days=30, limit=100):
        actions = ["CHANGE_ROLE", "SET_USER_ACTIVE", "RESET_PASSWORD", "ACCOUNT_UNLOCKED", "GROUP_CONSOLIDATION", "INTERCOMPANY_ELIMINATION"]
        since = datetime.utcnow() - timedelta(days=max(int(days or 30), 1))
        with SessionLocal() as s:
            return s.query(AuditLog).filter(AuditLog.created_at >= since, AuditLog.action.in_(actions)).order_by(AuditLog.created_at.desc()).limit(limit).all()

    def reviews(self, limit=100):
        with SessionLocal() as s:
            return s.query(ComplianceReview).order_by(ComplianceReview.id.desc()).limit(limit).all()

    def evidence(self, limit=100):
        with SessionLocal() as s:
            return s.query(ComplianceEvidence).order_by(ComplianceEvidence.id.desc()).limit(limit).all()

    def create_review(self, scope, actor, notes=""):
        scope = (scope or "Enterprise").strip()
        with SessionLocal() as s:
            review = ComplianceReview(review_no=f"CMP-{datetime.utcnow():%Y%m%d%H%M%S%f}", scope=scope, status="Open", reviewed_by=actor, notes=notes)
            s.add(review)
            s.add(AuditLog(actor=actor, username=actor, action="COMPLIANCE_REVIEW_CREATED", entity="ComplianceReview", details=f"{review.review_no} | {scope}"))
            s.commit()
            return review.review_no

    def add_evidence(self, title, category, reference, actor, notes=""):
        with SessionLocal() as s:
            item = ComplianceEvidence(title=(title or "Evidence").strip(), category=(category or "General").strip(), reference=(reference or "").strip(), collected_by=actor, notes=notes or "")
            s.add(item)
            s.add(AuditLog(actor=actor, username=actor, action="COMPLIANCE_EVIDENCE_ADDED", entity="ComplianceEvidence", details=item.title))
            s.commit()
            return item.id
