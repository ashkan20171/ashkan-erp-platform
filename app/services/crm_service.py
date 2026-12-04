from datetime import datetime
from types import SimpleNamespace
from sqlalchemy import or_
from app.db.models import (SessionLocal, CRMLead, CRMActivity, CRMCase, BusinessPartner,
                           SalesQuote, CommercialDocument, Contract, Project, CRMOpportunity,
                           CRMCampaignMember, CRMTask, SalesCampaign)
from app.services.commerce_service import CommerceService

class CRMService:
    def create_lead(self, name, company="", phone="", email="", source="", stage="جدید",
                    expected_value=0, score="معمولی", owner=""):
        if not (name or "").strip():
            return False, "نام مخاطب الزامی است."
        with SessionLocal() as s:
            row = CRMLead(name=name.strip(), company=company.strip(), phone=phone.strip(),
                email=email.strip(), source=source, stage=stage,
                expected_value=max(0, int(expected_value or 0)), score=score, owner=owner.strip())
            s.add(row); s.commit()
        return True, "سرنخ با موفقیت ثبت شد."

    def list_leads(self, search=""):
        with SessionLocal() as s:
            q = s.query(CRMLead)
            term = (search or "").strip()
            if term:
                like = f"%{term}%"
                q = q.filter(or_(CRMLead.name.ilike(like), CRMLead.company.ilike(like),
                    CRMLead.phone.ilike(like), CRMLead.stage.ilike(like)))
            return q.order_by(CRMLead.updated_at.desc(), CRMLead.id.desc()).all()

    def update_stage(self, lead_id, stage):
        with SessionLocal() as s:
            row = s.get(CRMLead, lead_id)
            if not row: return False, "سرنخ پیدا نشد."
            row.stage = stage; row.updated_at = datetime.utcnow(); s.commit()
        return True, "مرحله فروش به‌روزرسانی شد."

    def convert_to_partner(self, lead_id):
        with SessionLocal() as s:
            lead = s.get(CRMLead, lead_id)
            if not lead: return False, "سرنخ پیدا نشد."
            if lead.partner_id: return False, "این سرنخ قبلاً به مشتری تبدیل شده است."
            partner = BusinessPartner(name=lead.company or lead.name, partner_type="Customer",
                code=f"CRM{lead.id:06d}", phone=lead.phone, email=lead.email)
            s.add(partner); s.flush()
            lead.partner_id = partner.id; lead.stage = "برنده"; lead.updated_at = datetime.utcnow()
            s.commit()
        return True, "سرنخ به مشتری تبدیل شد و در فهرست اشخاص تجاری ثبت گردید."

    def add_activity(self, lead_id, activity_type, subject, due_date="", note="", created_by="system"):
        with SessionLocal() as s:
            if not s.get(CRMLead, lead_id): return False, "سرنخ پیدا نشد."
            s.add(CRMActivity(lead_id=lead_id, activity_type=activity_type, subject=subject,
                due_date=due_date, note=note, created_by=created_by)); s.commit()
        return True, "پیگیری ثبت شد."

    def list_activities(self):
        with SessionLocal() as s:
            rows = s.query(CRMActivity, CRMLead.name).join(CRMLead, CRMLead.id == CRMActivity.lead_id)\
                .order_by(CRMActivity.due_date.asc(), CRMActivity.id.desc()).all()
            # Return detached lightweight records safe for the UI.
            from types import SimpleNamespace
            return [SimpleNamespace(id=a.id, lead_name=name, activity_type=a.activity_type,
                subject=a.subject, due_date=a.due_date, note=a.note) for a, name in rows]

    def create_case(self, title, contact_name="", priority="عادی", status="باز", description=""):
        if not (title or "").strip(): return False, "عنوان درخواست الزامی است."
        with SessionLocal() as s:
            s.add(CRMCase(title=title.strip(), contact_name=contact_name.strip(),
                priority=priority, status=status, description=description.strip())); s.commit()
        return True, "درخواست مشتری ثبت شد."

    def list_cases(self):
        with SessionLocal() as s:
            return s.query(CRMCase).order_by(CRMCase.created_at.desc(), CRMCase.id.desc()).all()

    def dashboard(self, today=None):
        """Return CRM KPIs derived from the existing CRM tables."""
        from datetime import date
        today = today or date.today().isoformat()
        with SessionLocal() as s:
            total = s.query(CRMLead).count()
            won = s.query(CRMLead).filter(CRMLead.stage == "برنده").count()
            lost = s.query(CRMLead).filter(CRMLead.stage == "از دست رفته").count()
            open_cases = s.query(CRMCase).filter(CRMCase.status.notin_(["حل‌شده", "بسته"])).count()
            overdue = s.query(CRMActivity).filter(
                CRMActivity.due_date != "", CRMActivity.due_date < today
            ).count()
            pipeline = s.query(CRMLead).filter(
                CRMLead.stage.notin_(["برنده", "از دست رفته"])
            ).all()
            pipeline_value = sum(int(x.expected_value or 0) for x in pipeline)
            won_value = sum(
                int(x.expected_value or 0)
                for x in s.query(CRMLead).filter(CRMLead.stage == "برنده").all()
            )
            conversion = (won / total * 100) if total else 0
            return SimpleNamespace(
                total_leads=total, won=won, lost=lost, open_cases=open_cases,
                overdue_activities=overdue, pipeline_value=pipeline_value,
                won_value=won_value, conversion=conversion
            )

    def overdue_activities(self, today=None):
        from datetime import date
        today = today or date.today().isoformat()
        with SessionLocal() as s:
            rows = s.query(CRMActivity, CRMLead.name).join(
                CRMLead, CRMLead.id == CRMActivity.lead_id
            ).filter(
                CRMActivity.due_date != "", CRMActivity.due_date < today
            ).order_by(CRMActivity.due_date.asc(), CRMActivity.id.desc()).all()
            from types import SimpleNamespace
            return [
                SimpleNamespace(
                    id=a.id, lead_name=name, activity_type=a.activity_type,
                    subject=a.subject, due_date=a.due_date, note=a.note
                )
                for a, name in rows
            ]

    def update_case(self, case_id, status=None, priority=None):
        with SessionLocal() as s:
            row = s.get(CRMCase, case_id)
            if not row:
                return False, "درخواست مشتری پیدا نشد."
            if status:
                row.status = status
            if priority:
                row.priority = priority
            s.commit()
        return True, "وضعیت درخواست مشتری به‌روزرسانی شد."


    def customer_360(self, search):
        """Return a lightweight 360-degree customer view without changing legacy tables."""
        term = (search or "").strip()
        if not term:
            return None
        with SessionLocal() as s:
            partner = s.query(BusinessPartner).filter(
                or_(BusinessPartner.name.ilike(f"%{term}%"),
                    BusinessPartner.code.ilike(f"%{term}%"),
                    BusinessPartner.phone.ilike(f"%{term}%"),
                    BusinessPartner.email.ilike(f"%{term}%"))
            ).order_by(BusinessPartner.id.desc()).first()

            if not partner:
                lead = s.query(CRMLead).filter(
                    or_(CRMLead.name.ilike(f"%{term}%"),
                        CRMLead.company.ilike(f"%{term}%"),
                        CRMLead.phone.ilike(f"%{term}%"),
                        CRMLead.email.ilike(f"%{term}%"))
                ).order_by(CRMLead.id.desc()).first()
                if lead and lead.partner_id:
                    partner = s.get(BusinessPartner, lead.partner_id)

            if not partner:
                return None

            leads = s.query(CRMLead).filter(
                or_(CRMLead.partner_id == partner.id,
                    CRMLead.name.ilike(f"%{partner.name}%"),
                    CRMLead.company.ilike(f"%{partner.name}%"))
            ).order_by(CRMLead.updated_at.desc()).all()
            lead_ids = [x.id for x in leads]
            activities = s.query(CRMActivity).filter(
                CRMActivity.lead_id.in_(lead_ids)
            ).order_by(CRMActivity.due_date.asc(), CRMActivity.id.desc()).all() if lead_ids else []
            cases = s.query(CRMCase).filter(
                CRMCase.contact_name.ilike(f"%{partner.name}%")
            ).order_by(CRMCase.created_at.desc()).all()
            quotes = s.query(SalesQuote).filter(
                SalesQuote.partner_name.ilike(f"%{partner.name}%")
            ).order_by(SalesQuote.created_at.desc()).all()
            commercial_docs = s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == partner.id
            ).order_by(CommercialDocument.id.desc()).all()
            contracts = s.query(Contract).filter(
                Contract.party_name.ilike(f"%{partner.name}%")
            ).order_by(Contract.created_at.desc()).all()
            projects = s.query(Project).filter(
                Project.client_name.ilike(f"%{partner.name}%")
            ).order_by(Project.created_at.desc()).all()

            return SimpleNamespace(
                partner=partner, leads=leads, activities=activities, cases=cases,
                quotes=quotes, commercial_docs=commercial_docs,
                contracts=contracts, projects=projects
            )

    def create_sales_quote_from_lead(self, lead_id, title, amount, notes="", actor="system"):
        """Convert a lead to a customer when needed and create an official SalesQuote document."""
        if not (title or "").strip():
            return False, "عنوان پیشنهاد فروش الزامی است."
        try:
            amount = int(amount or 0)
        except (TypeError, ValueError):
            return False, "مبلغ پیشنهاد باید عددی باشد."
        if amount <= 0:
            return False, "مبلغ پیشنهاد باید بیشتر از صفر باشد."

        with SessionLocal() as s:
            lead = s.get(CRMLead, lead_id)
            if not lead:
                return False, "سرنخ پیدا نشد."

            partner = s.get(BusinessPartner, lead.partner_id) if lead.partner_id else None
            if not partner:
                partner = BusinessPartner(
                    name=lead.company or lead.name,
                    partner_type="Customer",
                    code=f"CRM{lead.id:06d}",
                    phone=lead.phone or "",
                    email=lead.email or "",
                )
                s.add(partner)
                s.flush()
                lead.partner_id = partner.id

            # Use the established commerce service for the official commercial document,
            # preserving accounting/period validation and the existing numbering rules.
            result = CommerceService().create_document(
                "SalesQuote", partner.id, title.strip(), 1, amount,
                discount=0, tax=0, actor=actor, notes=notes
            )
            if not result[0]:
                return result

            # Keep the legacy SalesQuote table synchronized for existing sales screens.
            s.add(SalesQuote(
                title=title.strip(), partner_name=partner.name,
                amount=amount, status="پیشنهاد ثبت‌شده"
            ))
            lead.stage = "پیشنهاد قیمت"
            lead.updated_at = datetime.utcnow()
            s.commit()
            return True, f"پیشنهاد فروش برای «{partner.name}» ثبت شد."

    def lead_sales_summary(self, lead_id):
        with SessionLocal() as s:
            lead = s.get(CRMLead, lead_id)
            if not lead:
                return None
            partner = s.get(BusinessPartner, lead.partner_id) if lead.partner_id else None
            if not partner:
                return SimpleNamespace(
                    partner_name="بدون مشتری", quote_count=0, invoice_count=0,
                    quote_value=0, invoice_value=0, paid_value=0, receivable=0
                )
            docs = s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == partner.id
            ).all()
            quotes = [d for d in docs if d.document_type == "SalesQuote"]
            invoices = [d for d in docs if d.document_type == "SalesInvoice"]
            return SimpleNamespace(
                partner_name=partner.name,
                quote_count=len(quotes),
                invoice_count=len(invoices),
                quote_value=sum(int(d.total or 0) for d in quotes),
                invoice_value=sum(int(d.total or 0) for d in invoices),
                paid_value=sum(int(d.paid_amount or 0) for d in invoices),
                receivable=sum(int(d.total or 0) - int(d.paid_amount or 0) for d in invoices)
            )


    # Phase 102 — advanced pipeline, campaign attribution and CRM task management
    def create_opportunity(self, title, amount=0, stage="Qualification", probability=10,
                           expected_close="", owner="", lead_id=None, customer_id=None, notes=""):
        if not (title or "").strip():
            return False, "عنوان فرصت فروش الزامی است."
        try:
            amount = max(0, int(amount or 0)); probability = min(100, max(0, int(probability or 0)))
        except (TypeError, ValueError):
            return False, "مبلغ و احتمال باید عددی باشند."
        with SessionLocal() as s:
            if lead_id and not s.get(CRMLead, lead_id): return False, "سرنخ انتخاب‌شده پیدا نشد."
            if customer_id and not s.get(BusinessPartner, customer_id): return False, "مشتری انتخاب‌شده پیدا نشد."
            row=CRMOpportunity(title=title.strip(), amount=amount, stage=stage, probability=probability,
                expected_close=expected_close.strip(), owner=owner.strip(), lead_id=lead_id,
                customer_id=customer_id, notes=notes.strip())
            s.add(row); s.commit()
        return True, "فرصت فروش با موفقیت ثبت شد."

    def list_opportunities(self, search=""):
        with SessionLocal() as s:
            q=s.query(CRMOpportunity)
            term=(search or "").strip()
            if term: q=q.filter(CRMOpportunity.title.ilike(f"%{term}%"))
            return q.order_by(CRMOpportunity.updated_at.desc(), CRMOpportunity.id.desc()).all()

    def update_opportunity(self, opportunity_id, stage=None, probability=None, status=None):
        with SessionLocal() as s:
            row=s.get(CRMOpportunity, opportunity_id)
            if not row: return False, "فرصت فروش پیدا نشد."
            if stage: row.stage=stage
            if probability is not None:
                try: row.probability=min(100,max(0,int(probability)))
                except ValueError: return False, "احتمال باید عددی باشد."
            if status: row.status=status
            row.updated_at=datetime.utcnow(); s.commit()
        return True, "فرصت فروش به‌روزرسانی شد."

    def pipeline_summary(self):
        with SessionLocal() as s:
            rows=s.query(CRMOpportunity).filter(CRMOpportunity.status=="Open").all()
            stages={}
            weighted=0
            for x in rows:
                stages.setdefault(x.stage, {"count":0,"amount":0,"weighted":0})
                stages[x.stage]["count"] += 1; stages[x.stage]["amount"] += int(x.amount or 0)
                stages[x.stage]["weighted"] += int((x.amount or 0) * (x.probability or 0) / 100)
                weighted += int((x.amount or 0) * (x.probability or 0) / 100)
            return stages, weighted

    def add_campaign_member(self, campaign_id, lead_id, status="Target", attributed_value=0):
        with SessionLocal() as s:
            if not s.get(SalesCampaign,campaign_id): return False, "کمپین پیدا نشد."
            if not s.get(CRMLead,lead_id): return False, "سرنخ پیدا نشد."
            exists=s.query(CRMCampaignMember).filter_by(campaign_id=campaign_id,lead_id=lead_id).first()
            if exists: return False, "این سرنخ قبلاً به کمپین اضافه شده است."
            s.add(CRMCampaignMember(campaign_id=campaign_id,lead_id=lead_id,status=status,
                attributed_value=max(0,int(attributed_value or 0))))
            s.commit()
        return True, "سرنخ به کمپین اضافه شد."

    def campaign_attribution(self):
        with SessionLocal() as s:
            rows=s.query(CRMCampaignMember, SalesCampaign.name, CRMLead.name).join(
                SalesCampaign, SalesCampaign.id==CRMCampaignMember.campaign_id).join(
                CRMLead, CRMLead.id==CRMCampaignMember.lead_id).order_by(CRMCampaignMember.id.desc()).all()
            return [SimpleNamespace(id=m.id,campaign=name,lead=lead,status=m.status,
                attributed_value=m.attributed_value,converted_at=m.converted_at) for m,name,lead in rows]

    def create_task(self, title, due_date="", priority="Normal", assigned_to="", lead_id=None, opportunity_id=None, notes=""):
        if not (title or "").strip(): return False, "عنوان کار الزامی است."
        with SessionLocal() as s:
            s.add(CRMTask(title=title.strip(),due_date=due_date.strip(),priority=priority,
                assigned_to=assigned_to.strip(),lead_id=lead_id,opportunity_id=opportunity_id,notes=notes.strip()))
            s.commit()
        return True, "کار CRM ثبت شد."

    def list_tasks(self, open_only=False):
        with SessionLocal() as s:
            q=s.query(CRMTask)
            if open_only: q=q.filter(CRMTask.status!="Done")
            return q.order_by(CRMTask.due_date.asc(),CRMTask.id.desc()).all()

    def update_task(self, task_id, status):
        with SessionLocal() as s:
            row=s.get(CRMTask,task_id)
            if not row: return False, "کار CRM پیدا نشد."
            row.status=status; s.commit()
        return True, "وضعیت کار به‌روزرسانی شد."

    def auto_score(self, lead_id):
        """Score a lead using deterministic local signals; no external AI/API required."""
        with SessionLocal() as s:
            lead = s.get(CRMLead, lead_id)
            if not lead:
                return False, "سرنخ پیدا نشد."
            points = 0
            points += 25 if lead.email else 0
            points += 20 if lead.phone else 0
            points += 20 if lead.company else 0
            points += min(25, int(lead.expected_value or 0) // 100000000 * 5)
            points += 10 if lead.source else 0
            score = "داغ" if points >= 70 else ("گرم" if points >= 40 else "معمولی")
            lead.score = score
            lead.updated_at = datetime.utcnow()
            s.commit()
            return True, score
