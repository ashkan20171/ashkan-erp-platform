from datetime import datetime, timedelta
from math import ceil
from sqlalchemy import func
from app.db.models import (SessionLocal, SupplyPlan, ProcurementPlanRequest, ProcurementRFQ,
    ProcurementRFQSupplier, ProcurementSupplierQuote, ProcurementExpectedReceipt,
    BusinessPartner, Product, Warehouse, CommercialDocument, CommercialLine, AuditLog,
    SupplierQualityProfile)

class ProcurementPlanningService:
    def suppliers(self):
        with SessionLocal() as s:
            return s.query(BusinessPartner).filter(BusinessPartner.is_active==True,
                BusinessPartner.partner_type.in_(["Supplier","Both"])).order_by(BusinessPartner.name).all()

    def products(self):
        with SessionLocal() as s:
            return s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()

    def warehouses(self):
        with SessionLocal() as s:
            return s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all()

    def _next(self, prefix, model, field):
        with SessionLocal() as s:
            n=s.query(model).count()+1
            return f"{prefix}-{datetime.utcnow():%Y%m%d}-{n:04d}"

    def create_requisition_from_supply(self, supply_plan_id, actor="system"):
        with SessionLocal() as s:
            sp=s.get(SupplyPlan,supply_plan_id)
            if not sp: return False,"Supply Plan پیدا نشد."
            if sp.suggested_purchase_qty<=0: return False,"برای این Supply Plan نیاز خرید وجود ندارد."
            existing=s.query(ProcurementPlanRequest).filter_by(supply_plan_id=sp.id).filter(ProcurementPlanRequest.status.notin_(["Cancelled","Converted"])).first()
            if existing: return False,f"درخواست خرید {existing.request_no} قبلاً ایجاد شده است."
            no=f"PRP-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            r=ProcurementPlanRequest(request_no=no,supply_plan_id=sp.id,product_id=sp.product_id,warehouse_id=sp.warehouse_id,quantity=sp.suggested_purchase_qty,needed_by=datetime.utcnow()+timedelta(days=14),priority="High" if sp.net_requirement_qty>sp.safety_stock_qty else "Normal",created_by=actor)
            s.add(r); sp.status="Purchase Requested"; s.add(AuditLog(actor=actor,username=actor,action="PROCUREMENT_REQUISITION_CREATE",entity="ProcurementPlanRequest",details=f"{no} supply_plan={sp.id}")); s.commit(); return True,no

    def requisitions(self):
        with SessionLocal() as s:
            rows=s.query(ProcurementPlanRequest).order_by(ProcurementPlanRequest.id.desc()).limit(500).all()
            return [(r,s.get(Product,r.product_id),s.get(Warehouse,r.warehouse_id) if r.warehouse_id else None,s.get(BusinessPartner,r.selected_supplier_id) if r.selected_supplier_id else None) for r in rows]

    def create_rfq(self, request_id, supplier_ids, due_days=7, actor="system"):
        supplier_ids=[int(x) for x in supplier_ids if x]
        if not supplier_ids: return False,"حداقل یک تأمین‌کننده انتخاب کنید."
        with SessionLocal() as s:
            r=s.get(ProcurementPlanRequest,request_id)
            if not r: return False,"درخواست خرید پیدا نشد."
            no=f"RFQ-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            rfq=ProcurementRFQ(rfq_no=no,request_id=r.id,status="Issued",due_date=datetime.utcnow()+timedelta(days=int(due_days)),created_by=actor); s.add(rfq); s.flush()
            valid=0
            for sid in supplier_ids:
                sup=s.get(BusinessPartner,sid)
                if sup and sup.is_active and sup.partner_type in ("Supplier","Both"):
                    s.add(ProcurementRFQSupplier(rfq_id=rfq.id,supplier_id=sid)); valid+=1
            if not valid: s.rollback(); return False,"تأمین‌کننده معتبر انتخاب نشده است."
            r.status="RFQ Issued"; s.add(AuditLog(actor=actor,username=actor,action="PROCUREMENT_RFQ_CREATE",entity="ProcurementRFQ",details=f"{no} suppliers={valid}")); s.commit(); return True,no

    def add_quote(self, rfq_id, supplier_id, unit_price, quantity=None, lead_time_days=0, warranty_days=0, financing_cost=0, actor="system", notes=""):
        with SessionLocal() as s:
            rfq=s.get(ProcurementRFQ,rfq_id); sup=s.get(BusinessPartner,supplier_id)
            if not rfq or not sup: return False,"RFQ یا تأمین‌کننده معتبر نیست."
            r=s.get(ProcurementPlanRequest,rfq.request_id)
            if not r: return False,"درخواست خرید پیدا نشد."
            try: price=int(unit_price); qty=int(quantity or r.quantity); lead=int(lead_time_days); warranty=int(warranty_days); financing=int(financing_cost)
            except: return False,"مقادیر پیشنهاد باید عددی باشند."
            if price<0 or qty<=0 or lead<0 or warranty<0 or financing<0: return False,"مقادیر پیشنهاد معتبر نیستند."
            qscore=50
            profile=s.query(SupplierQualityProfile).filter_by(supplier_id=supplier_id).first()
            if profile:
                grade={"A":100,"B":85,"C":70,"D":50}.get(profile.quality_grade.upper(),60); approval=20 if profile.approved_status=="Approved" else 0; qscore=min(100,grade+approval)
            commercial=max(0,100-min(60,lead*5)-min(20,financing//max(1,price*qty//100)))
            quote=ProcurementSupplierQuote(rfq_id=rfq.id,supplier_id=supplier_id,quantity=qty,unit_price=price,lead_time_days=lead,warranty_days=warranty,financing_cost=financing,quality_score=qscore,commercial_score=commercial,total_score=int(qscore*.45+commercial*.55),notes=notes); s.add(quote); s.commit(); return True,f"پیشنهاد ثبت شد؛ امتیاز {quote.total_score}"

    def rfqs(self):
        with SessionLocal() as s:
            rows=s.query(ProcurementRFQ).order_by(ProcurementRFQ.id.desc()).limit(200).all(); out=[]
            for r in rows:
                req=s.get(ProcurementPlanRequest,r.request_id); p=s.get(Product,req.product_id) if req else None
                out.append((r,req,p))
            return out

    def quotes(self, rfq_id):
        with SessionLocal() as s:
            return [(q,s.get(BusinessPartner,q.supplier_id)) for q in s.query(ProcurementSupplierQuote).filter_by(rfq_id=rfq_id).order_by(ProcurementSupplierQuote.total_score.desc()).all()]

    def create_purchase_order(self, quote_id, actor="system"):
        with SessionLocal() as s:
            q=s.get(ProcurementSupplierQuote,quote_id)
            if not q: return False,"پیشنهاد پیدا نشد."
            if q.status in ("Selected","Converted"): return False,"این پیشنهاد قبلاً انتخاب شده است."
            rfq=s.get(ProcurementRFQ,q.rfq_id); r=s.get(ProcurementPlanRequest,rfq.request_id) if rfq else None
            product=s.get(Product,r.product_id) if r else None; supplier=s.get(BusinessPartner,q.supplier_id) if q else None
            if not rfq or not r or not product or not supplier: return False,"اطلاعات خرید ناقص است."
            number=f"PO-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            total=q.quantity*q.unit_price
            po=CommercialDocument(document_no=number,document_type="PurchaseOrder",partner_id=supplier.id,status="Confirmed",subtotal=total,discount=0,tax=0,total=total,created_by=actor,notes=f"Automated Procurement; rfq_id={rfq.id}; request_id={r.id}")
            s.add(po); s.flush(); s.add(CommercialLine(document_id=po.id,description=product.name,quantity=q.quantity,unit_price=q.unit_price,line_total=total,product_id=product.id,warehouse_id=r.warehouse_id))
            s.add(ProcurementExpectedReceipt(purchase_order_id=po.id,product_id=product.id,warehouse_id=r.warehouse_id,expected_qty=q.quantity,expected_date=q.delivery_date or datetime.utcnow()+timedelta(days=q.lead_time_days)))
            q.status="Selected"; r.status="Converted"; r.selected_supplier_id=supplier.id; rfq.status="Awarded"
            s.add(AuditLog(actor=actor,username=actor,action="PROCUREMENT_PO_CREATE",entity="PurchaseOrder",details=f"{number} quote={q.id}")); s.commit(); return True,number

    def dashboard(self):
        with SessionLocal() as s:
            req=s.query(func.count(ProcurementPlanRequest.id)).scalar() or 0; rfq=s.query(func.count(ProcurementRFQ.id)).scalar() or 0; quotes=s.query(func.count(ProcurementSupplierQuote.id)).scalar() or 0; po=s.query(func.count(CommercialDocument.id)).filter(CommercialDocument.document_type=="PurchaseOrder",CommercialDocument.notes.like("%Automated Procurement%")).scalar() or 0
            return {"requisitions":req,"rfqs":rfq,"quotes":quotes,"purchase_orders":po}
