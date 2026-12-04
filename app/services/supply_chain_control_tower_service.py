from datetime import datetime
from sqlalchemy import func, case
from app.db.models import (
    SessionLocal, AuditLog, SupplyPlan, ReplenishmentPlan, ProcurementPlanRequest,
    ProcurementExpectedReceipt, CommercialDocument, Product, Warehouse, StockMovement,
    StockReservation, ManufacturingWorkOrder, LogisticsShipment, FulfillmentBackorder,
    DeliveryException, MaintenancePlan, SupplyChainException, SupplyChainSnapshot
)

class SupplyChainControlTowerService:
    def _stock(self, s):
        rows = s.query(StockMovement.product_id, StockMovement.warehouse_id,
                       func.sum(case((StockMovement.movement_type.in_(["OPENING", "RECEIPT", "RETURN"]), StockMovement.quantity), else_=-StockMovement.quantity))).group_by(StockMovement.product_id, StockMovement.warehouse_id).all()
        return {(p,w): int(q or 0) for p,w,q in rows}

    def dashboard(self):
        now=datetime.utcnow()
        with SessionLocal() as s:
            stock=self._stock(s)
            products={p.id:p for p in s.query(Product).filter_by(is_active=True).all()}
            low_stock=0
            for (pid,_), qty in stock.items():
                p=products.get(pid)
                if p and qty <= int(p.min_stock or 0): low_stock += 1
            for p in products.values():
                if not any(pid==p.id for pid,_ in stock): low_stock += 1 if int(p.min_stock or 0)>0 else 0
            net_need=int(s.query(func.coalesce(func.sum(SupplyPlan.net_requirement_qty),0)).filter(SupplyPlan.net_requirement_qty>0).scalar() or 0)
            purchase_need=int(s.query(func.coalesce(func.sum(SupplyPlan.suggested_purchase_qty),0)).filter(SupplyPlan.suggested_purchase_qty>0).scalar() or 0)
            overdue_receipts=s.query(ProcurementExpectedReceipt).filter(
                ProcurementExpectedReceipt.expected_date.is_not(None),
                ProcurementExpectedReceipt.expected_date < now,
                ProcurementExpectedReceipt.status.notin_(["Received","Cancelled"]),
                ProcurementExpectedReceipt.expected_qty > ProcurementExpectedReceipt.received_qty
            ).count()
            open_reqs=s.query(ProcurementPlanRequest).filter(ProcurementPlanRequest.status.notin_(["Converted","Cancelled"])).count()
            open_po=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseOrder", CommercialDocument.status.notin_(["Completed","Cancelled"])).count()
            production=s.query(ManufacturingWorkOrder).filter(ManufacturingWorkOrder.status.in_(["Planned","Released","InProgress"])).count()
            delayed_shipments=s.query(LogisticsShipment).filter(
                LogisticsShipment.status.notin_(["Delivered","Cancelled"]),
                LogisticsShipment.estimated_arrival.is_not(None),
                LogisticsShipment.estimated_arrival < now
            ).count()
            backorders=s.query(FulfillmentBackorder).filter(FulfillmentBackorder.status=="Open").count()
            delivery_exceptions=s.query(DeliveryException).filter(DeliveryException.status.in_(["Open","Escalated"])).count()
            maintenance_due=s.query(MaintenancePlan).filter(MaintenancePlan.is_active.is_(True), MaintenancePlan.next_service_date <= now).count()
            active_exceptions=s.query(SupplyChainException).filter(SupplyChainException.status=="Open").count()
            return {
                "low_stock":low_stock, "net_need":net_need, "purchase_need":purchase_need,
                "overdue_receipts":overdue_receipts, "open_requisitions":open_reqs,
                "open_purchase_orders":open_po, "production_orders":production,
                "delayed_shipments":delayed_shipments, "backorders":backorders,
                "delivery_exceptions":delivery_exceptions, "maintenance_due":maintenance_due,
                "open_exceptions":active_exceptions,
            }

    def risk(self):
        d=self.dashboard()
        inventory=min(100,d["low_stock"]*8 + d["backorders"]*5)
        procurement=min(100,d["overdue_receipts"]*12 + d["open_requisitions"]*2)
        logistics=min(100,d["delayed_shipments"]*15 + d["delivery_exceptions"]*8)
        production=min(100,d["production_orders"]*2 + d["maintenance_due"]*5)
        supply=min(100,d["net_need"]//10 + d["purchase_need"]//10 + d["open_exceptions"]*5)
        overall=min(100, round((inventory+procurement+logistics+production+supply)/5))
        return {"inventory":inventory,"procurement":procurement,"logistics":logistics,"production":production,"supply":supply,"overall":overall}

    def exceptions(self):
        with SessionLocal() as s:
            return s.query(SupplyChainException).filter(SupplyChainException.status=="Open").order_by(SupplyChainException.severity.desc(), SupplyChainException.detected_at.desc()).limit(200).all()

    def refresh_exceptions(self, actor):
        d=self.dashboard()
        with SessionLocal() as s:
            existing={(e.source_type,e.source_id,e.title) for e in s.query(SupplyChainException).filter(SupplyChainException.status=="Open").all()}
            checks=[
                ("Inventory",None,d["low_stock"]>0,"Low Stock",f"{d["low_stock"]} اقلام در سطح موجودی پایین هستند.","High"),
                ("Procurement",None,d["overdue_receipts"]>0,"Overdue Supplier Receipts",f"{d["overdue_receipts"]} دریافت مورد انتظار از موعد گذشته است.","Critical"),
                ("Logistics",None,d["delayed_shipments"]>0,"Delayed Shipments",f"{d["delayed_shipments"]} محموله از ETA عبور کرده است.","High"),
                ("Fulfillment",None,d["backorders"]>0,"Open Backorders",f"{d["backorders"]} سفارش در وضعیت Backorder قرار دارد.","High"),
                ("Delivery",None,d["delivery_exceptions"]>0,"Delivery Exceptions",f"{d["delivery_exceptions"]} استثنای تحویل باز است.","High"),
                ("Maintenance",None,d["maintenance_due"]>0,"Maintenance Due",f"{d["maintenance_due"]} برنامه نگهداری سررسید شده است.","Medium"),
            ]
            created=0
            for category,source_id,condition,title,details,severity in checks:
                if condition and (category,source_id,title) not in existing:
                    s.add(SupplyChainException(source_type=category,source_id=source_id,severity=severity,category=category,title=title,details=details,created_by=actor)); created+=1
            s.add(AuditLog(actor=actor, username=actor, action="REFRESH_SUPPLY_CHAIN_EXCEPTIONS", entity="SupplyChainException", details=f"created={created}"))
            s.commit()
            return created

    def snapshot(self, actor):
        r=self.risk(); d=self.dashboard()
        with SessionLocal() as s:
            no=f"SCT-{datetime.utcnow():%Y%m%d%H%M%S}"
            obj=SupplyChainSnapshot(snapshot_no=no, supply_risk=r["supply"], inventory_risk=r["inventory"], procurement_risk=r["procurement"], logistics_risk=r["logistics"], production_risk=r["production"], overall_risk=r["overall"], open_exceptions=d["open_exceptions"], created_by=actor)
            s.add(obj); s.add(AuditLog(actor=actor, username=actor, action="CREATE_SUPPLY_CHAIN_SNAPSHOT", entity="SupplyChainSnapshot", details=no)); s.commit(); return no

    def snapshots(self):
        with SessionLocal() as s:
            return s.query(SupplyChainSnapshot).order_by(SupplyChainSnapshot.id.desc()).limit(50).all()
