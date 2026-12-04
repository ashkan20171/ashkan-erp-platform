from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import (
    SessionLocal, BusinessPartner, CommercialDocument, CommercialLine,
    QualityInspection, QualityNonconformance, SupplierQualityProfile,
    SupplierQualityEvent, SupplierCAPAAction, SupplierApproval, AuditLog
)

class SupplierQualityService:
    def suppliers(self):
        with SessionLocal() as s:
            return s.query(BusinessPartner).filter(
                BusinessPartner.is_active == True,
                BusinessPartner.partner_type.in_(["Supplier", "Both"])
            ).order_by(BusinessPartner.name).all()

    def upsert_profile(self, supplier_id, target_pct=95, approved_status="Pending", risk_level="Medium", notes="", actor="system"):
        with SessionLocal() as s:
            supplier=s.get(BusinessPartner,supplier_id)
            if not supplier: return False,"تأمین‌کننده معتبر نیست."
            p=s.query(SupplierQualityProfile).filter_by(supplier_id=supplier_id).first()
            if not p:
                p=SupplierQualityProfile(supplier_id=supplier_id, created_by=actor); s.add(p)
            p.quality_target_pct=max(0,min(100,int(target_pct or 95))); p.approved_status=approved_status; p.risk_level=risk_level; p.notes=notes.strip(); p.last_reviewed_at=datetime.utcnow()
            s.commit(); return True,"پروفایل کیفیت تأمین‌کننده ذخیره شد."

    def create_incoming_inspection(self, supplier_id, quantity, rejected_quantity=0, purchase_order_id=None, inspector="", actor="system", notes=""):
        try: q=int(quantity); r=int(rejected_quantity)
        except: return False,"مقادیر نامعتبر است."
        if q<=0 or r<0 or r>q: return False,"مقدار ردشده نامعتبر است."
        with SessionLocal() as s:
            supplier=s.get(BusinessPartner,supplier_id)
            if not supplier: return False,"تأمین‌کننده معتبر نیست."
            if purchase_order_id and not s.get(CommercialDocument,purchase_order_id): return False,"سفارش خرید معتبر نیست."
            no=f"SQI-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            ins=QualityInspection(inspection_no=no,inspection_type="Supplier",entity_type="Supplier",entity_id=str(supplier_id),inspector=inspector.strip() or actor,notes=notes.strip(),result="Fail" if r else "Pass")
            s.add(ins); s.flush()
            defect=round(r/q*100)
            ev=SupplierQualityEvent(supplier_id=supplier_id,inspection_id=ins.id,purchase_order_id=purchase_order_id,event_type="IncomingInspection",severity="High" if defect>=10 else ("Medium" if defect>0 else "Low"),quantity=q,rejected_quantity=r,defect_rate=defect,status="Open" if r else "Closed",notes=notes.strip(),created_by=actor)
            s.add(ev); s.add(AuditLog(actor=actor,username=actor,action="SUPPLIER_QUALITY_INSPECTION",entity="SupplierQualityEvent",details=f"{supplier.name}:{defect}%")); s.commit(); return True,no

    def create_supplier_ncr(self,supplier_id,inspection_id=None,severity="Medium",category="Supplier Quality",root_cause="",corrective_action="",actor="system"):
        with SessionLocal() as s:
            if not s.get(BusinessPartner,supplier_id): return False,"تأمین‌کننده معتبر نیست."
            if inspection_id and not s.get(QualityInspection,inspection_id): return False,"بازرسی معتبر نیست."
            no=f"SNC-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            nc=QualityNonconformance(nc_no=no,inspection_id=inspection_id,severity=severity,category=category,root_cause=root_cause,corrective_action=corrective_action,status="Open")
            s.add(nc); s.flush(); s.add(SupplierQualityEvent(supplier_id=supplier_id,inspection_id=inspection_id,event_type="NCR",severity=severity,status="Open",notes=corrective_action,created_by=actor)); s.commit(); return True,no

    def create_supplier_capa(self,supplier_id,nonconformance_id=None,action_type="Corrective",owner="",action="",due_days=14,actor="system"):
        with SessionLocal() as s:
            if not s.get(BusinessPartner,supplier_id): return False,"تأمین‌کننده معتبر نیست."
            if nonconformance_id and not s.get(QualityNonconformance,nonconformance_id): return False,"NCR معتبر نیست."
            row=SupplierCAPAAction(supplier_id=supplier_id,nonconformance_id=nonconformance_id,action_type=action_type,owner=owner.strip(),action=action.strip(),due_date=datetime.utcnow()+timedelta(days=max(0,int(due_days or 0))),status="Open",created_by=actor)
            s.add(row); s.commit(); return True,"CAPA تأمین‌کننده ثبت شد."

    def request_approval(self,supplier_id,approval_type="Quality",actor="system",comment=""):
        with SessionLocal() as s:
            if not s.get(BusinessPartner,supplier_id): return False,"تأمین‌کننده معتبر نیست."
            row=SupplierApproval(supplier_id=supplier_id,approval_type=approval_type,status="Pending",requested_by=actor,comment=comment.strip())
            s.add(row); s.commit(); return True,row.id

    def decide_approval(self,approval_id,status,actor="system",comment=""):
        with SessionLocal() as s:
            row=s.get(SupplierApproval,approval_id)
            if not row: return False,"درخواست تأیید معتبر نیست."
            if status not in ("Approved","Rejected"): return False,"وضعیت نامعتبر است."
            row.status=status; row.approved_by=actor; row.decided_at=datetime.utcnow()
            if comment.strip(): row.comment=(row.comment+"\n"+comment.strip()).strip()
            p=s.query(SupplierQualityProfile).filter_by(supplier_id=row.supplier_id).first()
            if p: p.approved_status=status
            s.add(AuditLog(actor=actor,username=actor,action="SUPPLIER_APPROVAL",entity="SupplierApproval",details=f"{row.id}:{status}")); s.commit(); return True,"تصمیم تأیید ثبت شد."

    def scorecard(self):
        with SessionLocal() as s:
            suppliers=self.suppliers()
            rows=[]
            for sup in suppliers:
                events=s.query(SupplierQualityEvent).filter_by(supplier_id=sup.id).all()
                total=sum(e.quantity or 0 for e in events if e.event_type=="IncomingInspection")
                rejected=sum(e.rejected_quantity or 0 for e in events if e.event_type=="IncomingInspection")
                inspections=[e for e in events if e.event_type=="IncomingInspection"]
                fail_count=sum(1 for e in inspections if (e.rejected_quantity or 0)>0)
                defect_rate=(rejected/total*100) if total else 0
                pass_rate=100-defect_rate
                ncr=sum(1 for e in events if e.event_type=="NCR")
                open_capa=s.query(SupplierCAPAAction).filter_by(supplier_id=sup.id).filter(SupplierCAPAAction.status!="Closed").count()
                profile=s.query(SupplierQualityProfile).filter_by(supplier_id=sup.id).first()
                target=profile.quality_target_pct if profile else 95
                score=max(0,min(100,round(pass_rate*0.65 + max(0,100-ncr*10)*0.20 + max(0,100-open_capa*8)*0.15,1)))
                grade="A" if score>=95 else ("B" if score>=85 else ("C" if score>=70 else "D"))
                risk="Low" if score>=90 else ("Medium" if score>=75 else "High")
                rows.append({"supplier_id":sup.id,"supplier":sup.name,"code":sup.code,"inspections":len(inspections),"failures":fail_count,"rejected":rejected,"defect_rate":round(defect_rate,2),"pass_rate":round(pass_rate,2),"ncr":ncr,"open_capa":open_capa,"target":target,"score":score,"grade":grade,"risk":risk})
            return sorted(rows,key=lambda x:(-x["score"],x["supplier"]))

    def dashboard(self):
        rows=self.scorecard()
        return {"suppliers":len(rows),"approved":sum(1 for r in rows if r["score"]>=85),"high_risk":sum(1 for r in rows if r["risk"]=="High"),"avg_score":round(sum(r["score"] for r in rows)/len(rows),1) if rows else 0,"open_capa":sum(r["open_capa"] for r in rows),"ncr":sum(r["ncr"] for r in rows)}

    def approvals(self,limit=200):
        with SessionLocal() as s:
            return s.query(SupplierApproval).order_by(SupplierApproval.id.desc()).limit(limit).all()

    def cap_actions(self,limit=200):
        with SessionLocal() as s:
            return s.query(SupplierCAPAAction).order_by(SupplierCAPAAction.id.desc()).limit(limit).all()
