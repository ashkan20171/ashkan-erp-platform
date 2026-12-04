from datetime import datetime
from sqlalchemy import func
from app.db.models import (
    SessionLocal, FulfillmentOrder, FulfillmentLine, PickWave, PickTask,
    PackingStation, FulfillmentPackage, DeliveryOrder, DeliveryEvent,
    DeliveryProof, Product, Warehouse, CommercialDocument, CommercialLine,
    LogisticsCarrier, AuditLog, StockReservation, StockMovement, ShippingLabel, ShipmentManifest, ShipmentManifestLine
)

class FulfillmentService:
    def orders(self, status=None):
        with SessionLocal() as s:
            q=s.query(FulfillmentOrder, Warehouse).outerjoin(Warehouse, FulfillmentOrder.warehouse_id==Warehouse.id)
            if status: q=q.filter(FulfillmentOrder.status==status)
            return q.order_by(FulfillmentOrder.created_at.desc(), FulfillmentOrder.id.desc()).all()

    def order_lines(self, order_id):
        with SessionLocal() as s:
            return s.query(FulfillmentLine, Product, Warehouse).join(Product, FulfillmentLine.product_id==Product.id).join(Warehouse, FulfillmentLine.warehouse_id==Warehouse.id).filter(FulfillmentLine.fulfillment_order_id==int(order_id)).order_by(FulfillmentLine.id).all()

    def create_order(self, sales_document_id=None, warehouse_id=None, priority='Normal', requested_date='', notes='', actor='system'):
        try: doc_id=int(sales_document_id) if sales_document_id else None; wh_id=int(warehouse_id) if warehouse_id else None
        except (TypeError,ValueError): return False,'شناسه سفارش نامعتبر است.'
        try: req=datetime.strptime(requested_date.strip(),'%Y-%m-%d') if requested_date.strip() else None
        except ValueError: return False,'تاریخ درخواست باید YYYY-MM-DD باشد.'
        with SessionLocal() as s:
            if doc_id and not s.get(CommercialDocument,doc_id): return False,'سند فروش پیدا نشد.'
            if wh_id and not s.get(Warehouse,wh_id): return False,'انبار پیدا نشد.'
            no=f'FUL-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            row=FulfillmentOrder(fulfillment_no=no,sales_document_id=doc_id,warehouse_id=wh_id,status='Draft',priority=priority,requested_date=req,notes=notes.strip(),created_by=actor)
            s.add(row); s.flush()
            if doc_id:
                lines=s.query(CommercialLine).filter(CommercialLine.document_id==doc_id, CommercialLine.product_id.isnot(None)).all()
                for line in lines:
                    wid=line.warehouse_id or wh_id
                    if wid:
                        s.add(FulfillmentLine(fulfillment_order_id=row.id,product_id=line.product_id,warehouse_id=wid,ordered_quantity=int(line.quantity or 0)))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FULFILLMENT_ORDER',entity='FulfillmentOrder',details=no)); s.commit(); return True,no

    def add_line(self, order_id, product_id, warehouse_id, quantity, notes='', actor='system'):
        try: oid=int(order_id); pid=int(product_id); wid=int(warehouse_id); qty=int(quantity)
        except (TypeError,ValueError): return False,'مقادیر خط نامعتبر است.'
        if qty<=0: return False,'تعداد باید مثبت باشد.'
        with SessionLocal() as s:
            order=s.get(FulfillmentOrder,oid); p=s.get(Product,pid); w=s.get(Warehouse,wid)
            if not order or not p or not w: return False,'سفارش، کالا یا انبار معتبر نیست.'
            s.add(FulfillmentLine(fulfillment_order_id=oid,product_id=pid,warehouse_id=wid,ordered_quantity=qty,notes=notes.strip()))
            if order.status=='Draft': order.status='Ready'
            s.add(AuditLog(actor=actor,username=actor,action='ADD_FULFILLMENT_LINE',entity='FulfillmentLine',details=f'{order.fulfillment_no}:{p.sku}:{qty}')); s.commit(); return True,'قلم Fulfillment ثبت شد.'

    def reserve_line(self, line_id, actor='system'):
        try: lid=int(line_id)
        except (TypeError,ValueError): return False,'خط نامعتبر است.'
        with SessionLocal() as s:
            line=s.get(FulfillmentLine,lid)
            if not line: return False,'خط Fulfillment پیدا نشد.'
            if line.reservation_id: return False,'این خط قبلاً رزرو شده است.'
            qty=max(0,int(line.ordered_quantity)-int(line.picked_quantity));
            if qty<=0: return False,'مقدار قابل رزرو وجود ندارد.'
            incoming=int(s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=line.product_id,warehouse_id=line.warehouse_id).filter(StockMovement.movement_type.in_(['OPENING','RECEIPT','TRANSFER_IN','RETURN'])).scalar() or 0)
            outgoing=int(s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=line.product_id,warehouse_id=line.warehouse_id).filter(StockMovement.movement_type.in_(['ISSUE','TRANSFER_OUT'])).scalar() or 0)
            reserved=int(s.query(func.coalesce(func.sum(StockReservation.quantity),0)).filter_by(product_id=line.product_id,warehouse_id=line.warehouse_id,status='Active').scalar() or 0)
            if incoming-outgoing-reserved<qty: return False,'موجودی قابل رزرو کافی نیست.'
            no=f'RSV-FUL-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            r=StockReservation(reservation_no=no,product_id=line.product_id,warehouse_id=line.warehouse_id,quantity=qty,reference=f'FUL-LINE:{lid}',created_by=actor)
            s.add(r); s.flush(); line.reservation_id=r.id
            s.add(AuditLog(actor=actor,username=actor,action='FULFILLMENT_RESERVE',entity='FulfillmentLine',details=f'{lid}:{no}')); s.commit(); return True,no

    def waves(self, status=None):
        with SessionLocal() as s:
            q=s.query(PickWave,Warehouse).join(Warehouse,PickWave.warehouse_id==Warehouse.id)
            if status: q=q.filter(PickWave.status==status)
            return q.order_by(PickWave.id.desc()).all()

    def create_wave(self, warehouse_id, priority='Normal', notes='', actor='system'):
        try: wid=int(warehouse_id)
        except (TypeError,ValueError): return False,'انبار نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(Warehouse,wid): return False,'انبار پیدا نشد.'
            no=f'WAVE-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            w=PickWave(wave_no=no,warehouse_id=wid,priority=priority,notes=notes.strip(),created_by=actor); s.add(w); s.flush()
            lines=s.query(FulfillmentLine).join(FulfillmentOrder,FulfillmentLine.fulfillment_order_id==FulfillmentOrder.id).filter(FulfillmentLine.warehouse_id==wid,FulfillmentOrder.status.in_(['Ready','Reserved'])).all()
            for line in lines:
                qty=max(0,int(line.ordered_quantity)-int(line.picked_quantity))
                if qty: s.add(PickTask(wave_id=w.id,fulfillment_line_id=line.id,quantity=qty))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_PICK_WAVE',entity='PickWave',details=no)); s.commit(); return True,no

    def tasks(self, wave_id=None):
        with SessionLocal() as s:
            q=s.query(PickTask,FulfillmentLine,Product,FulfillmentOrder).join(FulfillmentLine,PickTask.fulfillment_line_id==FulfillmentLine.id).join(Product,FulfillmentLine.product_id==Product.id).join(FulfillmentOrder,FulfillmentLine.fulfillment_order_id==FulfillmentOrder.id)
            if wave_id: q=q.filter(PickTask.wave_id==int(wave_id))
            return q.order_by(PickTask.id).all()

    def complete_pick(self, task_id, picked_quantity, picker='', actor='system'):
        try: tid=int(task_id); qty=int(picked_quantity)
        except (TypeError,ValueError): return False,'مقدار برداشت نامعتبر است.'
        with SessionLocal() as s:
            task=s.get(PickTask,tid); line=s.get(FulfillmentLine,task.fulfillment_line_id) if task else None
            if not task or not line: return False,'وظیفه برداشت پیدا نشد.'
            if qty<0 or qty>task.quantity: return False,'مقدار برداشت نامعتبر است.'
            task.picked_quantity=qty; task.assigned_to=picker.strip(); task.status='Picked' if qty==task.quantity else 'Partial'
            line.picked_quantity=min(line.ordered_quantity,line.picked_quantity+qty)
            order=s.get(FulfillmentOrder,line.fulfillment_order_id)
            if order and line.picked_quantity>=line.ordered_quantity: order.status='Picked'
            s.add(AuditLog(actor=actor,username=actor,action='COMPLETE_PICK_TASK',entity='PickTask',details=f'{tid}:{qty}')); s.commit(); return True,'برداشت ثبت شد.'

    def stations(self):
        with SessionLocal() as s: return s.query(PackingStation).order_by(PackingStation.code).all()
    def add_station(self, code, name, warehouse_id, actor='system'):
        try: wid=int(warehouse_id)
        except (TypeError,ValueError): return False,'انبار نامعتبر است.'
        code=(code or '').strip().upper(); name=(name or '').strip()
        if not code or not name: return False,'کد و نام ایستگاه الزامی است.'
        with SessionLocal() as s:
            if not s.get(Warehouse,wid): return False,'انبار پیدا نشد.'
            if s.query(PackingStation).filter_by(code=code).first(): return False,'کد ایستگاه تکراری است.'
            s.add(PackingStation(code=code,name=name,warehouse_id=wid)); s.add(AuditLog(actor=actor,username=actor,action='CREATE_PACKING_STATION',entity='PackingStation',details=code)); s.commit(); return True,'ایستگاه ثبت شد.'

    def packages(self, order_id=None):
        with SessionLocal() as s:
            q=s.query(FulfillmentPackage,PackingStation).outerjoin(PackingStation,FulfillmentPackage.station_id==PackingStation.id)
            if order_id: q=q.filter(FulfillmentPackage.fulfillment_order_id==int(order_id))
            return q.order_by(FulfillmentPackage.id.desc()).all()

    def pack_order(self, order_id, station_id=None, package_type='Box', weight_kg=0, actor='system'):
        try: oid=int(order_id); sid=int(station_id) if station_id else None; weight=int(weight_kg or 0)
        except (TypeError,ValueError): return False,'مقادیر بسته‌بندی نامعتبر است.'
        with SessionLocal() as s:
            order=s.get(FulfillmentOrder,oid)
            if not order: return False,'سفارش Fulfillment پیدا نشد.'
            if sid and not s.get(PackingStation,sid): return False,'ایستگاه بسته‌بندی پیدا نشد.'
            lines=s.query(FulfillmentLine).filter_by(fulfillment_order_id=oid).all()
            if not lines or any(int(x.picked_quantity)<int(x.ordered_quantity) for x in lines): return False,'همه اقلام هنوز برداشت نشده‌اند.'
            no=f'PKG-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            s.add(FulfillmentPackage(fulfillment_order_id=oid,package_no=no,station_id=sid,package_type=package_type,weight_kg=weight,created_by=actor))
            for line in lines: line.packed_quantity=line.picked_quantity
            order.status='Packed'
            s.add(AuditLog(actor=actor,username=actor,action='PACK_FULFILLMENT',entity='FulfillmentOrder',details=f'{order.fulfillment_no}:{no}')); s.commit(); return True,no

    def create_shipping_label(self, package_id, carrier_id=None, service_level="Standard", tracking_no="", label_format="ZPL", label_reference="", actor="system"):
        try: pid=int(package_id); cid=int(carrier_id) if carrier_id else None
        except (TypeError,ValueError): return False,'شناسه بسته/حمل نامعتبر است.'
        with SessionLocal() as s:
            pkg=s.get(FulfillmentPackage,pid)
            if not pkg: return False,'بسته پیدا نشد.'
            if cid and not s.get(LogisticsCarrier,cid): return False,'شرکت حمل پیدا نشد.'
            no=f'LBL-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            label=ShippingLabel(package_id=pid,carrier_id=cid,label_no=no,tracking_no=(tracking_no or '').strip(),service_level=(service_level or 'Standard').strip(),label_format=(label_format or 'ZPL').strip().upper(),label_reference=(label_reference or '').strip(),created_by=actor)
            s.add(label); s.flush(); pkg.status='Labeled'
            if label.tracking_no: pkg.tracking_no=label.tracking_no
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_SHIPPING_LABEL',entity='ShippingLabel',details=f'{no}:{pkg.package_no}')); s.commit(); return True,no

    def shipping_labels(self, package_id=None):
        with SessionLocal() as s:
            q=s.query(ShippingLabel,FulfillmentPackage,LogisticsCarrier).join(FulfillmentPackage,ShippingLabel.package_id==FulfillmentPackage.id).outerjoin(LogisticsCarrier,ShippingLabel.carrier_id==LogisticsCarrier.id)
            if package_id: q=q.filter(ShippingLabel.package_id==int(package_id))
            return q.order_by(ShippingLabel.id.desc()).all()

    def create_manifest(self, warehouse_id, carrier_id=None, notes='', actor='system'):
        try: wid=int(warehouse_id); cid=int(carrier_id) if carrier_id else None
        except (TypeError,ValueError): return False,'انبار/حمل نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(Warehouse,wid): return False,'انبار پیدا نشد.'
            if cid and not s.get(LogisticsCarrier,cid): return False,'شرکت حمل پیدا نشد.'
            no=f'MNF-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            m=ShipmentManifest(manifest_no=no,warehouse_id=wid,carrier_id=cid,notes=(notes or '').strip(),created_by=actor)
            s.add(m); s.add(AuditLog(actor=actor,username=actor,action='CREATE_SHIPMENT_MANIFEST',entity='ShipmentManifest',details=no)); s.commit(); return True,no

    def manifests(self, status=None):
        with SessionLocal() as s:
            q=s.query(ShipmentManifest,Warehouse,LogisticsCarrier).join(Warehouse,ShipmentManifest.warehouse_id==Warehouse.id).outerjoin(LogisticsCarrier,ShipmentManifest.carrier_id==LogisticsCarrier.id)
            if status: q=q.filter(ShipmentManifest.status==status)
            return q.order_by(ShipmentManifest.id.desc()).all()

    def add_manifest_delivery(self, manifest_id, delivery_id, package_id=None, actor='system'):
        try: mid=int(manifest_id); did=int(delivery_id); pid=int(package_id) if package_id else None
        except (TypeError,ValueError): return False,'شناسه Manifest/Delivery نامعتبر است.'
        with SessionLocal() as s:
            m=s.get(ShipmentManifest,mid); d=s.get(DeliveryOrder,did)
            if not m or not d: return False,'Manifest یا Delivery پیدا نشد.'
            if m.status!='Open': return False,'Manifest بسته شده است.'
            if pid and not s.get(FulfillmentPackage,pid): return False,'بسته پیدا نشد.'
            if s.query(ShipmentManifestLine).filter_by(manifest_id=mid,delivery_order_id=did).first(): return False,'این Delivery قبلاً در Manifest ثبت شده است.'
            tracking=''
            if pid:
                pkg=s.get(FulfillmentPackage,pid); tracking=pkg.tracking_no or ''
            s.add(ShipmentManifestLine(manifest_id=mid,delivery_order_id=did,package_id=pid,tracking_no=tracking,created_at=datetime.utcnow()))
            s.commit(); return True,'Shipment به Manifest اضافه شد.'

    def finalize_manifest(self, manifest_id, actor='system'):
        try: mid=int(manifest_id)
        except (TypeError,ValueError): return False,'Manifest نامعتبر است.'
        with SessionLocal() as s:
            m=s.get(ShipmentManifest,mid)
            if not m: return False,'Manifest پیدا نشد.'
            if m.status!='Open': return False,'Manifest قبلاً نهایی شده است.'
            lines=s.query(ShipmentManifestLine).filter_by(manifest_id=mid).all()
            if not lines: return False,'Manifest حداقل یک Shipment لازم دارد.'
            m.status='Dispatched'; m.dispatch_at=datetime.utcnow(); m.total_shipments=len(lines); m.total_packages=sum(1 for x in lines if x.package_id)
            for line in lines:
                d=s.get(DeliveryOrder,line.delivery_order_id)
                if d and d.status in ('Ready','Packed'): d.status='Dispatched'; d.dispatch_at=d.dispatch_at or datetime.utcnow(); s.add(DeliveryEvent(delivery_order_id=d.id,event_type='Dispatched',description=f'Manifest {m.manifest_no}',created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='FINALIZE_SHIPMENT_MANIFEST',entity='ShipmentManifest',details=f'{m.manifest_no}:{len(lines)}')); s.commit(); return True,'Manifest نهایی و محموله‌ها Dispatch شدند.'

    def shipping_dashboard(self):
        with SessionLocal() as s:
            return {'labels':s.query(ShippingLabel).count(),'manifests':s.query(ShipmentManifest).count(),'open_manifests':s.query(ShipmentManifest).filter_by(status='Open').count(),'dispatched_manifests':s.query(ShipmentManifest).filter_by(status='Dispatched').count(),'ready_deliveries':s.query(DeliveryOrder).filter_by(status='Ready').count(),'in_transit':s.query(DeliveryOrder).filter(DeliveryOrder.status.in_(['Dispatched','In Transit','Out for Delivery'])).count(),'delivered':s.query(DeliveryOrder).filter_by(status='Delivered').count()}

    def deliveries(self, status=None):
        with SessionLocal() as s:
            q=s.query(DeliveryOrder,FulfillmentOrder,LogisticsCarrier).join(FulfillmentOrder,DeliveryOrder.fulfillment_order_id==FulfillmentOrder.id).outerjoin(LogisticsCarrier,DeliveryOrder.carrier_id==LogisticsCarrier.id)
            if status: q=q.filter(DeliveryOrder.status==status)
            return q.order_by(DeliveryOrder.id.desc()).all()

    def create_delivery(self, fulfillment_order_id, carrier_id=None, driver='', vehicle='', recipient='', phone='', address='', actor='system'):
        try: oid=int(fulfillment_order_id); cid=int(carrier_id) if carrier_id else None
        except (TypeError,ValueError): return False,'شناسه تحویل نامعتبر است.'
        with SessionLocal() as s:
            order=s.get(FulfillmentOrder,oid)
            if not order: return False,'سفارش Fulfillment پیدا نشد.'
            if order.status not in ('Packed','Ready for Delivery'): return False,'سفارش باید بسته‌بندی شده باشد.'
            if cid and not s.get(LogisticsCarrier,cid): return False,'شرکت حمل پیدا نشد.'
            no=f'DLV-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            d=DeliveryOrder(delivery_no=no,fulfillment_order_id=oid,carrier_id=cid,driver_name=driver.strip(),vehicle_no=vehicle.strip(),recipient_name=recipient.strip(),recipient_phone=phone.strip(),address=address.strip(),created_by=actor)
            s.add(d); order.status='Ready for Delivery'; s.flush(); s.add(DeliveryEvent(delivery_order_id=d.id,event_type='Ready',description='Delivery Order created',created_by=actor)); s.add(AuditLog(actor=actor,username=actor,action='CREATE_DELIVERY_ORDER',entity='DeliveryOrder',details=no)); s.commit(); return True,no

    def set_delivery_status(self, delivery_id, status, location='', actor='system'):
        allowed={'Ready','Dispatched','In Transit','Out for Delivery','Delivered','Failed','Cancelled'}
        if status not in allowed: return False,'وضعیت تحویل نامعتبر است.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,int(delivery_id))
            if not d: return False,'سفارش تحویل پیدا نشد.'
            d.status=status
            if status=='Dispatched' and not d.dispatch_at: d.dispatch_at=datetime.utcnow()
            if status=='Delivered' and not d.delivered_at: d.delivered_at=datetime.utcnow()
            s.add(DeliveryEvent(delivery_order_id=d.id,event_type=status,location=location.strip(),created_by=actor))
            order=s.get(FulfillmentOrder,d.fulfillment_order_id)
            if order and status=='Delivered':
                order.status='Delivered'
                for line in s.query(FulfillmentLine).filter_by(fulfillment_order_id=order.id).all():
                    line.delivered_quantity=line.packed_quantity
                    if line.reservation_id:
                        r=s.get(StockReservation,line.reservation_id)
                        if r and r.status=='Active': r.status='Released'; r.released_at=datetime.utcnow()
            s.add(AuditLog(actor=actor,username=actor,action='UPDATE_DELIVERY_STATUS',entity='DeliveryOrder',details=f'{d.delivery_no}:{status}')); s.commit(); return True,'وضعیت تحویل به‌روزرسانی شد.'

    def record_partial_delivery(self, line_id, quantity, actor='system'):
        try: lid=int(line_id); qty=int(quantity)
        except (TypeError,ValueError): return False,'مقدار تحویل نامعتبر است.'
        if qty<=0: return False,'مقدار باید مثبت باشد.'
        with SessionLocal() as s:
            line=s.get(FulfillmentLine,lid)
            if not line: return False,'قلم Fulfillment پیدا نشد.'
            remaining=int(line.packed_quantity)-int(line.delivered_quantity)
            if qty>remaining: return False,'مقدار تحویل از مقدار باقی‌مانده بیشتر است.'
            line.delivered_quantity += qty
            order=s.get(FulfillmentOrder,line.fulfillment_order_id)
            all_lines=s.query(FulfillmentLine).filter_by(fulfillment_order_id=order.id).all() if order else []
            if order:
                order.status='Delivered' if all(x.delivered_quantity>=x.packed_quantity for x in all_lines) else 'Partially Delivered'
            s.add(AuditLog(actor=actor,username=actor,action='PARTIAL_DELIVERY',entity='FulfillmentLine',details=f'{lid}:{qty}')); s.commit(); return True,'مقدار تحویل ثبت شد.'

    def events(self, delivery_id):
        with SessionLocal() as s: return s.query(DeliveryEvent).filter_by(delivery_order_id=int(delivery_id)).order_by(DeliveryEvent.event_time.desc(),DeliveryEvent.id.desc()).all()

    def add_pod(self, delivery_id, recipient, signature_reference='', photo_reference='', notes='', actor='system'):
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,int(delivery_id))
            if not d: return False,'تحویل پیدا نشد.'
            s.add(DeliveryProof(delivery_order_id=d.id,recipient_name=recipient.strip(),signature_reference=signature_reference.strip(),photo_reference=photo_reference.strip(),notes=notes.strip(),created_by=actor)); d.status='Delivered'; d.delivered_at=d.delivered_at or datetime.utcnow()
            order=s.get(FulfillmentOrder,d.fulfillment_order_id); order.status='Delivered' if order else 'Delivered'
            s.add(AuditLog(actor=actor,username=actor,action='ADD_PROOF_OF_DELIVERY',entity='DeliveryProof',details=d.delivery_no)); s.commit(); return True,'Proof of Delivery ثبت شد.'

    def dashboard(self):
        with SessionLocal() as s:
            return {'orders':s.query(FulfillmentOrder).count(),'ready':s.query(FulfillmentOrder).filter(FulfillmentOrder.status.in_(['Ready','Reserved'])).count(),'picked':s.query(FulfillmentOrder).filter_by(status='Picked').count(),'packed':s.query(FulfillmentOrder).filter_by(status='Packed').count(),'in_delivery':s.query(DeliveryOrder).filter(DeliveryOrder.status.in_(['Dispatched','In Transit','Out for Delivery'])).count(),'delivered':s.query(FulfillmentOrder).filter_by(status='Delivered').count()}
