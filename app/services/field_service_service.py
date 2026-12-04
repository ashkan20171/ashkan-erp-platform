from datetime import datetime, timedelta
from types import SimpleNamespace
from sqlalchemy import func
from app.db.models import (
    SessionLocal, BusinessPartner, ServiceWarranty, ServiceRequest,
    ServiceWorkOrder, ServicePartUsage, ServiceActivity, ServiceSLA, AuditLog,
)


class FieldServiceService:
    PRIORITIES = ("Low", "Normal", "High", "Critical")
    REQUEST_STATUSES = ("Open", "InProgress", "Waiting", "Resolved", "Closed", "Cancelled")
    WORK_STATUSES = ("Planned", "Assigned", "InProgress", "Completed", "Cancelled")

    def customers(self):
        with SessionLocal() as s:
            return s.query(BusinessPartner).filter(
                BusinessPartner.partner_type.ilike("%Customer%")
            ).order_by(BusinessPartner.name).all()

    def summary(self):
        now = datetime.utcnow()
        with SessionLocal() as s:
            total = s.query(ServiceRequest).count()
            open_count = s.query(ServiceRequest).filter(ServiceRequest.status.in_(["Open", "InProgress", "Waiting"])).count()
            overdue = s.query(ServiceRequest).filter(
                ServiceRequest.sla_due_at.isnot(None),
                ServiceRequest.sla_due_at < now,
                ServiceRequest.status.notin_(["Resolved", "Closed", "Cancelled"]),
            ).count()
            active_wo = s.query(ServiceWorkOrder).filter(
                ServiceWorkOrder.status.in_(["Planned", "Assigned", "InProgress"])
            ).count()
            cost = sum((int(x.labor_cost or 0) + int(x.parts_cost or 0))
                       for x in s.query(ServiceWorkOrder).all())
            return {"total": total, "open": open_count, "overdue": overdue,
                    "active_wo": active_wo, "cost": cost}

    def warranties(self, customer_id=None):
        with SessionLocal() as s:
            q = s.query(ServiceWarranty)
            if customer_id:
                q = q.filter(ServiceWarranty.customer_id == int(customer_id))
            return q.order_by(ServiceWarranty.end_date.asc(), ServiceWarranty.id.desc()).all()

    def create_warranty(self, customer_id, product_name, serial_no, start_date, end_date, coverage, actor):
        if not product_name.strip():
            return False, "نام محصول الزامی است."
        if not start_date.strip() or not end_date.strip():
            return False, "تاریخ شروع و پایان گارانتی الزامی است."
        with SessionLocal() as s:
            customer = s.get(BusinessPartner, int(customer_id))
            if not customer:
                return False, "مشتری پیدا نشد."
            row = ServiceWarranty(customer_id=customer.id, product_name=product_name.strip(),
                                  serial_no=serial_no.strip(), start_date=start_date.strip(),
                                  end_date=end_date.strip(), coverage=coverage.strip())
            s.add(row)
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_SERVICE_WARRANTY",
                           entity="ServiceWarranty", details=f"{customer.name} | {product_name}"))
            s.commit()
            return True, "گارانتی با موفقیت ثبت شد."

    def create_request(self, customer_id, title, description, priority, channel, assigned_to, actor, sla_hours=72, warranty_id=None):
        if not title.strip():
            return False, "عنوان درخواست الزامی است."
        if priority not in self.PRIORITIES:
            priority = "Normal"
        try:
            sla_hours = max(1, int(sla_hours))
        except (TypeError, ValueError):
            sla_hours = 72
        with SessionLocal() as s:
            customer = s.get(BusinessPartner, int(customer_id))
            if not customer:
                return False, "مشتری پیدا نشد."
            if warranty_id:
                warranty = s.get(ServiceWarranty, int(warranty_id))
                if not warranty or warranty.customer_id != customer.id:
                    return False, "گارانتی انتخاب‌شده متعلق به این مشتری نیست."
            request_no = f"SR-{datetime.utcnow():%Y%m%d%H%M%S}-{customer.id}"
            row = ServiceRequest(request_no=request_no, customer_id=customer.id,
                                 warranty_id=int(warranty_id) if warranty_id else None,
                                 title=title.strip(), description=description.strip(), priority=priority,
                                 channel=channel.strip() or "Portal", assigned_to=assigned_to.strip(),
                                 sla_due_at=datetime.utcnow() + timedelta(hours=sla_hours), created_by=actor)
            s.add(row); s.flush()
            s.add(ServiceActivity(request_id=row.id, activity_type="Created",
                                  note="درخواست خدمات ایجاد شد.", created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_SERVICE_REQUEST",
                           entity="ServiceRequest", details=f"{request_no} | {title}"))
            s.commit()
            return True, f"درخواست {request_no} ثبت شد."

    def requests(self):
        with SessionLocal() as s:
            rows = s.query(ServiceRequest, BusinessPartner.name).join(
                BusinessPartner, BusinessPartner.id == ServiceRequest.customer_id
            ).order_by(ServiceRequest.created_at.desc(), ServiceRequest.id.desc()).all()
            return [SimpleNamespace(id=r.id, request_no=r.request_no, customer_name=name,
                title=r.title, priority=r.priority, status=r.status, assigned_to=r.assigned_to,
                sla_due_at=r.sla_due_at, warranty_id=r.warranty_id, description=r.description)
                for r, name in rows]

    def create_work_order(self, request_id, technician, scheduled_date, actor):
        with SessionLocal() as s:
            req = s.get(ServiceRequest, int(request_id))
            if not req:
                return False, "درخواست خدمات پیدا نشد."
            if req.status in ["Closed", "Cancelled"]:
                return False, "برای درخواست بسته یا لغوشده نمی‌توان Work Order ساخت."
            exists = s.query(ServiceWorkOrder).filter_by(request_id=req.id).filter(
                ServiceWorkOrder.status.notin_(["Completed", "Cancelled"])
            ).first()
            if exists:
                return False, "برای این درخواست یک Work Order فعال وجود دارد."
            no = f"WO-SV-{datetime.utcnow():%Y%m%d%H%M%S}-{req.id}"
            wo = ServiceWorkOrder(request_id=req.id, work_order_no=no,
                                  technician=technician.strip(), scheduled_date=scheduled_date.strip(),
                                  status="Assigned" if technician.strip() else "Planned")
            s.add(wo); req.status = "InProgress"; req.assigned_to = technician.strip() or req.assigned_to
            s.add(ServiceActivity(request_id=req.id, activity_type="Work Order",
                                  note=f"{no} ایجاد شد.", created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_SERVICE_WORK_ORDER",
                           entity="ServiceWorkOrder", details=no))
            s.commit()
            return True, f"Work Order {no} ایجاد شد."

    def work_orders(self):
        with SessionLocal() as s:
            rows = s.query(ServiceWorkOrder, ServiceRequest.request_no, BusinessPartner.name).join(
                ServiceRequest, ServiceRequest.id == ServiceWorkOrder.request_id
            ).join(BusinessPartner, BusinessPartner.id == ServiceRequest.customer_id).order_by(
                ServiceWorkOrder.created_at.desc(), ServiceWorkOrder.id.desc()).all()
            return [SimpleNamespace(id=w.id, work_order_no=w.work_order_no, request_no=req_no,
                customer_name=name, technician=w.technician, scheduled_date=w.scheduled_date,
                status=w.status, labor_cost=w.labor_cost, parts_cost=w.parts_cost,
                resolution=w.resolution) for w, req_no, name in rows]

    def add_part(self, work_order_id, part_name, quantity, unit_cost, actor):
        if not part_name.strip():
            return False, "نام قطعه الزامی است."
        try:
            quantity, unit_cost = int(quantity), int(unit_cost)
        except (TypeError, ValueError):
            return False, "تعداد و قیمت باید عدد باشند."
        if quantity <= 0 or unit_cost < 0:
            return False, "تعداد یا قیمت معتبر نیست."
        with SessionLocal() as s:
            wo = s.get(ServiceWorkOrder, int(work_order_id))
            if not wo:
                return False, "Work Order پیدا نشد."
            part = ServicePartUsage(work_order_id=wo.id, part_name=part_name.strip(),
                                    quantity=quantity, unit_cost=unit_cost)
            s.add(part); s.flush()
            wo.parts_cost = sum(int(x.quantity or 0) * int(x.unit_cost or 0)
                                for x in s.query(ServicePartUsage).filter_by(work_order_id=wo.id).all())
            s.add(AuditLog(actor=actor, username=actor, action="ADD_SERVICE_PART",
                           entity="ServicePartUsage", details=f"WO={wo.work_order_no} | {part_name} | {quantity}"))
            s.commit()
            return True, "قطعه و هزینه آن ثبت شد."

    def complete_work_order(self, work_order_id, resolution, labor_cost, actor):
        try:
            labor_cost = max(0, int(labor_cost or 0))
        except (TypeError, ValueError):
            return False, "هزینه نیروی انسانی باید عدد باشد."
        with SessionLocal() as s:
            wo = s.get(ServiceWorkOrder, int(work_order_id))
            if not wo:
                return False, "Work Order پیدا نشد."
            req = s.get(ServiceRequest, wo.request_id)
            wo.labor_cost = labor_cost; wo.resolution = resolution.strip(); wo.status = "Completed"
            wo.completed_at = datetime.utcnow()
            if req:
                req.status = "Resolved"; req.updated_at = datetime.utcnow()
                s.add(ServiceActivity(request_id=req.id, activity_type="Completed",
                                      note=resolution.strip() or "خدمت تکمیل شد.", created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="COMPLETE_SERVICE_WORK_ORDER",
                           entity="ServiceWorkOrder", details=wo.work_order_no))
            s.commit()
            return True, "Work Order تکمیل شد و درخواست خدمات به وضعیت حل‌شده رسید."

    def update_request_status(self, request_id, status, actor):
        if status not in self.REQUEST_STATUSES:
            return False, "وضعیت نامعتبر است."
        with SessionLocal() as s:
            req = s.get(ServiceRequest, int(request_id))
            if not req:
                return False, "درخواست خدمات پیدا نشد."
            req.status = status; req.updated_at = datetime.utcnow()
            s.add(ServiceActivity(request_id=req.id, activity_type="Status",
                                  note=f"وضعیت به {status} تغییر کرد.", created_by=actor))
            s.commit()
            return True, "وضعیت درخواست به‌روزرسانی شد."
