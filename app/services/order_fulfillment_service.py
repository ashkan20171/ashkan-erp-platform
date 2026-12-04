from datetime import datetime
from sqlalchemy import func
from app.db.models import (
    SessionLocal, Product, Warehouse, StockMovement, StockReservation,
    FulfillmentLine, FulfillmentOrder, FulfillmentAllocation, FulfillmentBackorder,
    FulfillmentShipmentSplit, LogisticsCarrier, AuditLog
)

class OrderFulfillmentService:
    def _on_hand(self, s, product_id, warehouse_id):
        inc=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
        out=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
        return int(inc or 0)-int(out or 0)

    def _reserved(self, s, product_id, warehouse_id):
        return int(s.query(func.coalesce(func.sum(StockReservation.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id,status="Active").scalar() or 0)

    def atp_rows(self, product_id=None):
        with SessionLocal() as s:
            q=s.query(Product,Warehouse).join(Warehouse, Warehouse.is_active==True)
            if product_id: q=q.filter(Product.id==int(product_id))
            rows=[]
            for p,w in q.order_by(Product.sku,Warehouse.code).all():
                on=self._on_hand(s,p.id,w.id); res=self._reserved(s,p.id,w.id); avail=max(0,on-res)
                rows.append({"product":p,"warehouse":w,"on_hand":on,"reserved":res,"available":avail})
            return rows

    def order_atp(self, fulfillment_order_id):
        with SessionLocal() as s:
            lines=s.query(FulfillmentLine,Product).join(Product,FulfillmentLine.product_id==Product.id).filter(FulfillmentLine.fulfillment_order_id==int(fulfillment_order_id)).all()
            result=[]
            for line,p in lines:
                rows=[]; total=0
                for w in s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all():
                    on=self._on_hand(s,p.id,w.id); res=self._reserved(s,p.id,w.id); avail=max(0,on-res)
                    rows.append((w,avail)); total+=avail
                result.append({"line":line,"product":p,"ordered":line.ordered_quantity,"allocated":sum(a.allocated_quantity for a in s.query(FulfillmentAllocation).filter_by(fulfillment_line_id=line.id,status="Allocated").all()),"available":total,"warehouses":rows})
            return result

    def allocate_order(self, fulfillment_order_id, strategy="Nearest Available", actor="system"):
        with SessionLocal() as s:
            order=s.get(FulfillmentOrder,int(fulfillment_order_id))
            if not order: return False,"سفارش Fulfillment پیدا نشد."
            lines=s.query(FulfillmentLine).filter_by(fulfillment_order_id=order.id).all()
            created=0; back=0
            for line in lines:
                already=sum(a.allocated_quantity for a in s.query(FulfillmentAllocation).filter_by(fulfillment_line_id=line.id,status="Allocated").all())
                remaining=max(0,int(line.ordered_quantity or 0)-already)
                if remaining<=0: continue
                warehouses=s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.id).all()
                for w in warehouses:
                    if remaining<=0: break
                    avail=max(0,self._on_hand(s,line.product_id,w.id)-self._reserved(s,line.product_id,w.id))
                    if avail<=0: continue
                    qty=min(remaining,avail)
                    s.add(FulfillmentAllocation(fulfillment_line_id=line.id,warehouse_id=w.id,allocated_quantity=qty,source="ATP",status="Allocated",created_by=actor)); created+=qty; remaining-=qty
                if remaining>0:
                    s.add(FulfillmentBackorder(fulfillment_line_id=line.id,quantity=remaining,status="Open",priority=order.priority,created_by=actor)); back+=remaining
            order.status="Allocated" if back==0 else "Partially Allocated"
            s.add(AuditLog(actor=actor,username=actor,action="FULFILLMENT_ATP_ALLOCATE",entity="FulfillmentOrder",details=f"order={order.fulfillment_no} allocated={created} backorder={back} strategy={strategy}"))
            s.commit(); return True,f"تخصیص انجام شد؛ مقدار تخصیص‌یافته {created} و Backorder {back}."

    def allocations(self, order_id=None):
        with SessionLocal() as s:
            q=s.query(FulfillmentAllocation,FulfillmentLine,Warehouse,Product).join(FulfillmentLine,FulfillmentAllocation.fulfillment_line_id==FulfillmentLine.id).join(Warehouse,FulfillmentAllocation.warehouse_id==Warehouse.id).join(Product,FulfillmentLine.product_id==Product.id)
            if order_id: q=q.filter(FulfillmentLine.fulfillment_order_id==int(order_id))
            return q.order_by(FulfillmentAllocation.id.desc()).all()

    def backorders(self, status="Open"):
        with SessionLocal() as s:
            q=s.query(FulfillmentBackorder,FulfillmentLine,Product).join(FulfillmentLine,FulfillmentBackorder.fulfillment_line_id==FulfillmentLine.id).join(Product,FulfillmentLine.product_id==Product.id)
            if status: q=q.filter(FulfillmentBackorder.status==status)
            return q.order_by(FulfillmentBackorder.id.desc()).all()

    def create_split_shipment(self, fulfillment_line_id, warehouse_id, quantity, shipment_type="Standard", carrier_id=None, notes="", actor="system"):
        try: qty=int(quantity); lid=int(fulfillment_line_id); wid=int(warehouse_id)
        except (TypeError,ValueError): return False,"مقادیر نامعتبر است."
        if qty<=0: return False,"مقدار باید مثبت باشد."
        with SessionLocal() as s:
            line=s.get(FulfillmentLine,lid); wh=s.get(Warehouse,wid)
            if not line or not wh: return False,"خط Fulfillment یا انبار پیدا نشد."
            allocated=sum(a.allocated_quantity for a in s.query(FulfillmentAllocation).filter_by(fulfillment_line_id=lid,warehouse_id=wid,status="Allocated").all())
            split=sum(x.quantity for x in s.query(FulfillmentShipmentSplit).filter_by(fulfillment_line_id=lid,warehouse_id=wid,status="Planned").all())
            if qty>max(0,allocated-split): return False,"مقدار قابل ارسال از این تخصیص کافی نیست."
            no=f"SPL-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            if shipment_type not in ("Standard","Drop Ship","Express","Partial"): shipment_type="Standard"
            if carrier_id and not s.get(LogisticsCarrier,int(carrier_id)): return False,"شرکت حمل معتبر نیست."
            s.add(FulfillmentShipmentSplit(fulfillment_line_id=lid,warehouse_id=wid,quantity=qty,shipment_no=no,shipment_type=shipment_type,status="Planned",carrier_id=int(carrier_id) if carrier_id else None,notes=notes.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_SPLIT_SHIPMENT",entity="FulfillmentShipmentSplit",details=f"{no} line={lid} qty={qty} warehouse={wh.code}")); s.commit(); return True,no

    def shipment_splits(self, order_id=None):
        with SessionLocal() as s:
            q=s.query(FulfillmentShipmentSplit,FulfillmentLine,Warehouse,Product,LogisticsCarrier).join(FulfillmentLine,FulfillmentShipmentSplit.fulfillment_line_id==FulfillmentLine.id).join(Warehouse,FulfillmentShipmentSplit.warehouse_id==Warehouse.id).join(Product,FulfillmentLine.product_id==Product.id).outerjoin(LogisticsCarrier,FulfillmentShipmentSplit.carrier_id==LogisticsCarrier.id)
            if order_id: q=q.filter(FulfillmentLine.fulfillment_order_id==int(order_id))
            return q.order_by(FulfillmentShipmentSplit.id.desc()).all()

    def dashboard(self):
        with SessionLocal() as s:
            total=s.query(func.count(FulfillmentOrder.id)).scalar() or 0
            allocated=s.query(func.count(FulfillmentOrder.id)).filter(FulfillmentOrder.status.in_(["Allocated","Partially Allocated"])).scalar() or 0
            open_back=s.query(func.coalesce(func.sum(FulfillmentBackorder.quantity),0)).filter(FulfillmentBackorder.status=="Open").scalar() or 0
            splits=s.query(func.count(FulfillmentShipmentSplit.id)).filter(FulfillmentShipmentSplit.status=="Planned").scalar() or 0
            return {"orders":int(total),"allocated_orders":int(allocated),"open_backorder_qty":int(open_back),"planned_splits":int(splits)}
