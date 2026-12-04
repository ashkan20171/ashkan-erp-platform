from datetime import datetime
from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import (SessionLocal, FixedAsset, MaintenancePlan, MaintenanceWorkOrder,
                           MaintenancePartUsage, Product, Warehouse, StockMovement, AuditLog)


class MaintenanceService:
    STATUSES = ("Open", "InProgress", "Completed", "Cancelled")
    PRIORITIES = ("Low", "Medium", "High", "Critical")

    def assets(self):
        with SessionLocal() as s:
            return [(a.id, a.asset_code, a.name) for a in s.query(FixedAsset)
                    .filter_by(status="Active").order_by(FixedAsset.name).all()]

    def plans(self):
        with SessionLocal() as s:
            return s.query(MaintenancePlan).order_by(MaintenancePlan.next_service_date).all()

    def work_orders(self):
        with SessionLocal() as s:
            return s.query(MaintenanceWorkOrder).order_by(MaintenanceWorkOrder.id.desc()).all()

    def create_plan(self, asset_id, title, interval_days, next_date, assigned_to, actor, notes=""):
        try:
            interval_days = int(interval_days)
            due = datetime.strptime(next_date, "%Y-%m-%d")
        except (TypeError, ValueError):
            return False, "فاصله سرویس باید عدد و تاریخ به شکل YYYY-MM-DD باشد."
        if interval_days < 1 or not title.strip():
            return False, "عنوان و فاصله سرویس معتبر الزامی است."
        with SessionLocal() as s:
            asset = s.get(FixedAsset, int(asset_id))
            if not asset or asset.status != "Active":
                return False, "دارایی فعال پیدا نشد."
            plan = MaintenancePlan(asset_id=asset.id, title=title.strip(),
                interval_days=interval_days, next_service_date=due,
                assigned_to=assigned_to.strip(), notes=notes.strip(), created_by=actor)
            s.add(plan)
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_MAINTENANCE_PLAN",
                entity="MaintenancePlan", details=f"{asset.asset_code} | {title} | {interval_days}"))
            s.commit()
            return True, "برنامه سرویس دوره‌ای ثبت شد."

    def create_work_order(self, asset_id, title, description, priority, assigned_to,
                          scheduled_date, actor, plan_id=None):
        try:
            scheduled = datetime.strptime(scheduled_date, "%Y-%m-%d") if scheduled_date.strip() else None
        except ValueError:
            return False, "تاریخ برنامه‌ریزی باید YYYY-MM-DD باشد."
        if priority not in self.PRIORITIES or not title.strip():
            return False, "عنوان یا اولویت درخواست معتبر نیست."
        with SessionLocal() as s:
            asset = s.get(FixedAsset, int(asset_id))
            if not asset or asset.status != "Active":
                return False, "دارایی فعال پیدا نشد."
            order_no = f"MT-{datetime.utcnow():%Y%m%d%H%M%S}-{asset.id}"
            order = MaintenanceWorkOrder(order_no=order_no, asset_id=asset.id,
                plan_id=int(plan_id) if plan_id else None, title=title.strip(),
                description=description.strip(), priority=priority, assigned_to=assigned_to.strip(),
                scheduled_at=scheduled, created_by=actor)
            s.add(order)
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_MAINTENANCE_ORDER",
                entity="MaintenanceWorkOrder", details=f"{order_no} | {asset.asset_code}"))
            s.commit()
            return True, f"درخواست تعمیر با شماره {order_no} ثبت شد."

    def complete_work_order(self, order_id, labor_cost, actor):
        try:
            labor = int(labor_cost)
        except (TypeError, ValueError):
            return False, "هزینه نیروی انسانی باید عدد صحیح باشد."
        if labor < 0:
            return False, "هزینه نمی‌تواند منفی باشد."
        with SessionLocal() as s:
            order = s.get(MaintenanceWorkOrder, int(order_id))
            if not order or order.status in ("Completed", "Cancelled"):
                return False, "درخواست فعال برای تکمیل پیدا نشد."
            order.status = "Completed"
            order.completed_at = datetime.utcnow()
            order.labor_cost = labor
            order.parts_cost = int(s.query(func.coalesce(func.sum(
                MaintenancePartUsage.quantity * MaintenancePartUsage.unit_cost), 0))
                .filter_by(work_order_id=order.id).scalar() or 0)
            if order.plan_id:
                plan = s.get(MaintenancePlan, order.plan_id)
                if plan:
                    plan.last_service_date = order.completed_at
                    plan.next_service_date = order.completed_at + timedelta(days=plan.interval_days)
            s.add(AuditLog(actor=actor, username=actor, action="COMPLETE_MAINTENANCE_ORDER",
                entity="MaintenanceWorkOrder", details=f"{order.order_no} | labor={labor} | parts={order.parts_cost}"))
            s.commit()
            return True, "درخواست تعمیر تکمیل شد."

    def update_status(self, order_id, status, actor):
        if status not in self.STATUSES:
            return False, "وضعیت نامعتبر است."
        with SessionLocal() as s:
            order = s.get(MaintenanceWorkOrder, int(order_id))
            if not order:
                return False, "درخواست پیدا نشد."
            if order.status == "Completed":
                return False, "درخواست تکمیل‌شده قابل تغییر نیست."
            order.status = status
            s.add(AuditLog(actor=actor, username=actor, action="UPDATE_MAINTENANCE_ORDER",
                entity="MaintenanceWorkOrder", details=f"{order.order_no} -> {status}"))
            s.commit()
            return True, "وضعیت درخواست به‌روزرسانی شد."

    def add_part_usage(self, order_id, product_id, warehouse_id, quantity, actor):
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            return False, "مقدار قطعه باید عدد صحیح باشد."
        if quantity <= 0:
            return False, "مقدار قطعه باید بیشتر از صفر باشد."
        with SessionLocal() as s:
            order = s.get(MaintenanceWorkOrder, int(order_id))
            product = s.get(Product, int(product_id))
            warehouse = s.get(Warehouse, int(warehouse_id))
            if not order or order.status in ("Completed", "Cancelled"):
                return False, "درخواست تعمیر فعال پیدا نشد."
            if not product or not warehouse:
                return False, "کالا یا انبار معتبر نیست."
            balance = int(s.query(func.coalesce(func.sum(
                func.case((StockMovement.movement_type.in_(["OPENING","RECEIPT","RETURN"]), StockMovement.quantity),
                          else_=-StockMovement.quantity)), 0))
                .filter_by(product_id=product.id, warehouse_id=warehouse.id).scalar() or 0)
            if balance < quantity:
                return False, f"موجودی کافی نیست؛ موجودی فعلی: {balance}"
            cost = int(product.purchase_price or 0)
            usage = MaintenancePartUsage(work_order_id=order.id, product_id=product.id,
                warehouse_id=warehouse.id, quantity=quantity, unit_cost=cost)
            s.add(usage)
            s.add(StockMovement(product_id=product.id, warehouse_id=warehouse.id,
                movement_type="ISSUE", quantity=quantity, unit_cost=cost,
                reference=order.order_no, notes="مصرف قطعه برای تعمیر و نگهداری",
                created_by=actor))
            order.parts_cost = int(order.parts_cost or 0) + quantity * cost
            s.add(AuditLog(actor=actor, username=actor, action="USE_MAINTENANCE_PART",
                entity="MaintenanceWorkOrder", details=f"{order.order_no} | {product.name} | {quantity}"))
            s.commit()
            return True, "قطعه از موجودی انبار به درخواست تعمیر تخصیص یافت."

    def due_plans(self, as_of=None):
        as_of = as_of or datetime.utcnow()
        with SessionLocal() as s:
            return s.query(MaintenancePlan).filter(
                MaintenancePlan.is_active.is_(True),
                MaintenancePlan.next_service_date <= as_of
            ).order_by(MaintenancePlan.next_service_date).all()

    def summary(self):
        with SessionLocal() as s:
            total = s.query(MaintenanceWorkOrder).count()
            open_count = s.query(MaintenanceWorkOrder).filter(
                MaintenanceWorkOrder.status.in_(["Open", "InProgress"])).count()
            total_cost = int(s.query(func.coalesce(func.sum(
                MaintenanceWorkOrder.labor_cost + MaintenanceWorkOrder.parts_cost), 0)).scalar() or 0)
            due = s.query(MaintenancePlan).filter(
                MaintenancePlan.is_active.is_(True),
                MaintenancePlan.next_service_date <= datetime.utcnow()).count()
            return {"total_orders": total, "open_orders": open_count,
                    "total_cost": total_cost, "due_plans": due}

# Phase 105 - Enterprise Asset Management extensions
from sqlalchemy import func as _func
from app.db.models import MaintenanceMeterReading, MaintenanceDowntime, MaintenanceCostEntry


def _eam_record_meter(self, asset_id, meter_type, reading_value, reading_date, actor, notes=""):
    try:
        value = int(reading_value)
        dt = datetime.strptime(reading_date, "%Y-%m-%d")
    except (TypeError, ValueError):
        return False, "عدد کنتور و تاریخ YYYY-MM-DD معتبر الزامی است."
    if value < 0:
        return False, "مقدار کنتور نمی‌تواند منفی باشد."
    with SessionLocal() as s:
        asset = s.get(FixedAsset, int(asset_id))
        if not asset:
            return False, "دارایی پیدا نشد."
        last = s.query(MaintenanceMeterReading).filter_by(asset_id=asset.id, meter_type=meter_type).order_by(MaintenanceMeterReading.reading_value.desc()).first()
        if last and value < last.reading_value:
            return False, "مقدار کنتور نباید از آخرین قرائت کمتر باشد."
        s.add(MaintenanceMeterReading(asset_id=asset.id, meter_type=meter_type, reading_value=value,
                                      reading_date=dt, notes=notes.strip(), created_by=actor))
        s.add(AuditLog(actor=actor, username=actor, action="RECORD_ASSET_METER",
                       entity="MaintenanceMeterReading", details=f"{asset.asset_code} | {meter_type} | {value}"))
        s.commit()
        return True, "قرائت کنتور ثبت شد."


def _eam_add_downtime(self, asset_id, work_order_id, started_date, ended_date, reason, actor):
    try:
        started = datetime.strptime(started_date, "%Y-%m-%d")
        ended = datetime.strptime(ended_date, "%Y-%m-%d") if ended_date.strip() else None
    except (TypeError, ValueError):
        return False, "تاریخ‌ها باید YYYY-MM-DD باشند."
    if ended and ended < started:
        return False, "تاریخ پایان نمی‌تواند قبل از شروع باشد."
    with SessionLocal() as s:
        asset = s.get(FixedAsset, int(asset_id))
        if not asset:
            return False, "دارایی پیدا نشد."
        if work_order_id:
            order = s.get(MaintenanceWorkOrder, int(work_order_id))
            if not order:
                return False, "درخواست تعمیر پیدا نشد."
        hours = int((ended - started).total_seconds() // 3600) if ended else 0
        s.add(MaintenanceDowntime(asset_id=asset.id, work_order_id=int(work_order_id) if work_order_id else None,
                                  started_at=started, ended_at=ended, reason=reason.strip(),
                                  downtime_hours=max(hours, 0), created_by=actor))
        s.add(AuditLog(actor=actor, username=actor, action="RECORD_ASSET_DOWNTIME",
                       entity="MaintenanceDowntime", details=f"{asset.asset_code} | {hours}h | {reason}"))
        s.commit()
        return True, "زمان توقف دارایی ثبت شد."


def _eam_add_cost(self, asset_id, work_order_id, cost_type, amount, reference, notes, actor):
    try:
        value = int(amount)
    except (TypeError, ValueError):
        return False, "مبلغ هزینه باید عدد صحیح باشد."
    if value < 0:
        return False, "هزینه نمی‌تواند منفی باشد."
    with SessionLocal() as s:
        asset = s.get(FixedAsset, int(asset_id))
        if not asset:
            return False, "دارایی پیدا نشد."
        if work_order_id and not s.get(MaintenanceWorkOrder, int(work_order_id)):
            return False, "درخواست تعمیر پیدا نشد."
        s.add(MaintenanceCostEntry(asset_id=asset.id, work_order_id=int(work_order_id) if work_order_id else None,
                                   cost_type=cost_type.strip() or "Other", amount=value,
                                   reference=reference.strip(), notes=notes.strip(), created_by=actor))
        s.add(AuditLog(actor=actor, username=actor, action="ADD_ASSET_COST",
                       entity="MaintenanceCostEntry", details=f"{asset.asset_code} | {cost_type} | {value}"))
        s.commit()
        return True, "هزینه دارایی ثبت شد."


def _eam_asset_tco(self, asset_id):
    with SessionLocal() as s:
        asset = s.get(FixedAsset, int(asset_id))
        if not asset:
            return None
        work_cost = int(s.query(_func.coalesce(_func.sum(MaintenanceWorkOrder.labor_cost + MaintenanceWorkOrder.parts_cost), 0)).filter_by(asset_id=asset.id).scalar() or 0)
        extra_cost = int(s.query(_func.coalesce(_func.sum(MaintenanceCostEntry.amount), 0)).filter_by(asset_id=asset.id).scalar() or 0)
        downtime = int(s.query(_func.coalesce(_func.sum(MaintenanceDowntime.downtime_hours), 0)).filter_by(asset_id=asset.id).scalar() or 0)
        orders = int(s.query(MaintenanceWorkOrder).filter_by(asset_id=asset.id).count())
        return {"asset_code": asset.asset_code, "name": asset.name, "acquisition_cost": int(asset.acquisition_cost or 0),
                "maintenance_cost": work_cost + extra_cost, "tco": int(asset.acquisition_cost or 0) + work_cost + extra_cost,
                "downtime_hours": downtime, "work_orders": orders}


def _eam_reliability_kpis(self):
    with SessionLocal() as s:
        assets = s.query(FixedAsset).filter(FixedAsset.status == "Active").count()
        orders = s.query(MaintenanceWorkOrder).count()
        completed = s.query(MaintenanceWorkOrder).filter_by(status="Completed").count()
        downtime = int(s.query(_func.coalesce(_func.sum(MaintenanceDowntime.downtime_hours), 0)).scalar() or 0)
        cost = int(s.query(_func.coalesce(_func.sum(MaintenanceWorkOrder.labor_cost + MaintenanceWorkOrder.parts_cost), 0)).scalar() or 0)
        cost += int(s.query(_func.coalesce(_func.sum(MaintenanceCostEntry.amount), 0)).scalar() or 0)
        mttr = round(downtime / completed, 1) if completed else 0
        return {"active_assets": assets, "work_orders": orders, "completed_orders": completed,
                "downtime_hours": downtime, "maintenance_cost": cost, "mttr": mttr}

MaintenanceService.record_meter = _eam_record_meter
MaintenanceService.add_downtime = _eam_add_downtime
MaintenanceService.add_asset_cost = _eam_add_cost
MaintenanceService.asset_tco = _eam_asset_tco
MaintenanceService.reliability_kpis = _eam_reliability_kpis
