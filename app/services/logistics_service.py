from datetime import datetime, timedelta
from sqlalchemy import func
from app.db.models import (SessionLocal, LogisticsCarrier, LogisticsRoute, LogisticsContainer,
    LogisticsShipment, LogisticsTrackingEvent, LogisticsCost, TradeShipment, AuditLog)

class LogisticsService:
    def carriers(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(LogisticsCarrier)
            if active_only: q=q.filter(LogisticsCarrier.is_active == True)
            return q.order_by(LogisticsCarrier.name).all()

    def add_carrier(self, code, name, mode='Road', contact='', phone='', actor='system'):
        code=(code or '').strip().upper(); name=(name or '').strip()
        if not code or not name: return False,'کد و نام شرکت حمل الزامی است.'
        with SessionLocal() as s:
            if s.query(LogisticsCarrier).filter(LogisticsCarrier.code==code).first(): return False,'کد شرکت حمل تکراری است.'
            s.add(LogisticsCarrier(code=code,name=name,mode=mode,contact=contact.strip(),phone=phone.strip()))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_LOGISTICS_CARRIER',entity='LogisticsCarrier',details=code)); s.commit(); return True,'شرکت حمل ثبت شد.'

    def routes(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(LogisticsRoute)
            if active_only: q=q.filter(LogisticsRoute.is_active == True)
            return q.order_by(LogisticsRoute.code).all()

    def add_route(self, code, origin, destination, mode='Road', distance_km=0, standard_days=0, actor='system'):
        code=(code or '').strip().upper()
        try: distance_km=int(distance_km or 0); standard_days=int(standard_days or 0)
        except (TypeError,ValueError): return False,'مسافت و مدت باید عددی باشند.'
        if not code or not origin.strip() or not destination.strip(): return False,'کد، مبدأ و مقصد الزامی است.'
        if distance_km<0 or standard_days<0: return False,'مقادیر مسیر نامعتبر است.'
        with SessionLocal() as s:
            if s.query(LogisticsRoute).filter(LogisticsRoute.code==code).first(): return False,'کد مسیر تکراری است.'
            s.add(LogisticsRoute(code=code,origin=origin.strip(),destination=destination.strip(),mode=mode,distance_km=distance_km,standard_days=standard_days))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_LOGISTICS_ROUTE',entity='LogisticsRoute',details=code)); s.commit(); return True,'مسیر ثبت شد.'

    def shipments(self, status=None):
        with SessionLocal() as s:
            q=s.query(LogisticsShipment,LogisticsCarrier,LogisticsRoute).outerjoin(LogisticsCarrier,LogisticsShipment.carrier_id==LogisticsCarrier.id).outerjoin(LogisticsRoute,LogisticsShipment.route_id==LogisticsRoute.id)
            if status: q=q.filter(LogisticsShipment.status==status)
            return q.order_by(LogisticsShipment.created_at.desc(),LogisticsShipment.id.desc()).all()

    def create_shipment(self, trade_shipment_id, carrier_id, route_id, mode, origin, destination, departure, arrival, tracking_no='', currency='IRR', freight_cost=0, actor='system'):
        try:
            trade_id=int(trade_shipment_id) if trade_shipment_id else None; carrier=int(carrier_id) if carrier_id else None; route=int(route_id) if route_id else None; freight=int(freight_cost or 0)
        except (TypeError,ValueError): return False,'مقادیر محموله نامعتبر است.'
        try:
            dep=datetime.strptime(departure.strip(),'%Y-%m-%d') if departure.strip() else None
            arr=datetime.strptime(arrival.strip(),'%Y-%m-%d') if arrival.strip() else None
        except ValueError: return False,'تاریخ‌ها باید YYYY-MM-DD باشند.'
        if freight<0: return False,'هزینه حمل نمی‌تواند منفی باشد.'
        with SessionLocal() as s:
            if trade_id and not s.get(TradeShipment,trade_id): return False,'محموله تجارت خارجی پیدا نشد.'
            if carrier and not s.get(LogisticsCarrier,carrier): return False,'شرکت حمل پیدا نشد.'
            if route and not s.get(LogisticsRoute,route): return False,'مسیر پیدا نشد.'
            stamp=datetime.utcnow().strftime('%Y%m%d%H%M%S%f'); no=f'LOG-{stamp[-14:]}'
            row=LogisticsShipment(logistics_no=no,trade_shipment_id=trade_id,carrier_id=carrier,route_id=route,mode=(mode or 'Road'),origin=origin.strip(),destination=destination.strip(),status='Planned',planned_departure=dep,planned_arrival=arr,estimated_arrival=arr,tracking_no=tracking_no.strip(),currency=(currency or 'IRR').upper(),freight_cost=freight,created_by=actor)
            s.add(row); s.flush()
            if freight: s.add(LogisticsCost(logistics_shipment_id=row.id,cost_type='Freight',amount=freight,currency=row.currency,exchange_rate=1,base_amount=freight,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_LOGISTICS_SHIPMENT',entity='LogisticsShipment',details=no)); s.commit(); return True,no

    def set_status(self, shipment_id, status, eta='', actor='system'):
        allowed={'Planned','Booked','Picked Up','In Transit','Delayed','Arrived','Delivered','Cancelled'}
        if status not in allowed: return False,'وضعیت نامعتبر است.'
        try: sid=int(shipment_id); eta_dt=datetime.strptime(eta.strip(),'%Y-%m-%d') if eta.strip() else None
        except (TypeError,ValueError): return False,'محموله یا تاریخ ETA نامعتبر است.'
        with SessionLocal() as s:
            row=s.get(LogisticsShipment,sid)
            if not row: return False,'محموله لجستیکی پیدا نشد.'
            row.status=status
            if eta_dt: row.estimated_arrival=eta_dt
            now=datetime.utcnow()
            if status in ('Picked Up','In Transit','Delayed') and not row.actual_departure: row.actual_departure=now
            if status in ('Arrived','Delivered') and not row.actual_arrival: row.actual_arrival=now
            s.add(AuditLog(actor=actor,username=actor,action='UPDATE_LOGISTICS_STATUS',entity='LogisticsShipment',details=f'{row.logistics_no}:{status}')); s.commit(); return True,'وضعیت لجستیک به‌روزرسانی شد.'

    def add_tracking_event(self, shipment_id, event_type, location='', event_time='', description='', actor='system'):
        try: sid=int(shipment_id); dt=datetime.strptime(event_time.strip(),'%Y-%m-%d %H:%M') if event_time.strip() else datetime.utcnow()
        except (TypeError,ValueError): return False,'محموله یا زمان رویداد نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(LogisticsShipment,sid): return False,'محموله پیدا نشد.'
            s.add(LogisticsTrackingEvent(logistics_shipment_id=sid,event_type=event_type.strip(),location=location.strip(),event_time=dt,description=description.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='ADD_LOGISTICS_TRACKING_EVENT',entity='LogisticsTrackingEvent',details=str(sid))); s.commit(); return True,'رویداد رهگیری ثبت شد.'

    def tracking(self, shipment_id):
        with SessionLocal() as s: return s.query(LogisticsTrackingEvent).filter(LogisticsTrackingEvent.logistics_shipment_id==int(shipment_id)).order_by(LogisticsTrackingEvent.event_time.desc(),LogisticsTrackingEvent.id.desc()).all()

    def add_cost(self, shipment_id, cost_type, amount, currency='IRR', exchange_rate=1, reference='', actor='system'):
        try: sid=int(shipment_id); amount=int(amount); rate=int(exchange_rate or 1)
        except (TypeError,ValueError): return False,'مقادیر هزینه نامعتبر است.'
        if amount<0 or rate<=0: return False,'مبلغ و نرخ باید معتبر باشند.'
        with SessionLocal() as s:
            row=s.get(LogisticsShipment,sid)
            if not row: return False,'محموله پیدا نشد.'
            cur=(currency or row.currency).upper(); base=amount if cur==row.currency.upper() else amount*rate
            s.add(LogisticsCost(logistics_shipment_id=sid,cost_type=cost_type.strip() or 'Other',amount=amount,currency=cur,exchange_rate=rate,base_amount=base,reference=reference.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='ADD_LOGISTICS_COST',entity='LogisticsCost',details=f'{row.logistics_no}:{cost_type}:{base}')); s.commit(); return True,'هزینه لجستیک ثبت شد.'

    def costs(self, shipment_id):
        with SessionLocal() as s: return s.query(LogisticsCost).filter(LogisticsCost.logistics_shipment_id==int(shipment_id)).order_by(LogisticsCost.id).all()

    def add_container(self, container_no, container_type='20GP', seal_no='', shipment_id=None, actor='system'):
        no=(container_no or '').strip().upper()
        try: sid=int(shipment_id) if shipment_id else None
        except (TypeError,ValueError): return False,'محموله نامعتبر است.'
        if not no: return False,'شماره کانتینر الزامی است.'
        with SessionLocal() as s:
            if s.query(LogisticsContainer).filter(LogisticsContainer.container_no==no).first(): return False,'شماره کانتینر تکراری است.'
            if sid and not s.get(LogisticsShipment,sid): return False,'محموله لجستیکی پیدا نشد.'
            s.add(LogisticsContainer(container_no=no,container_type=container_type,seal_no=seal_no.strip(),shipment_id=sid,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_LOGISTICS_CONTAINER',entity='LogisticsContainer',details=no)); s.commit(); return True,'کانتینر ثبت شد.'

    def containers(self, shipment_id=None):
        with SessionLocal() as s:
            q=s.query(LogisticsContainer)
            if shipment_id: q=q.filter(LogisticsContainer.shipment_id==int(shipment_id))
            return q.order_by(LogisticsContainer.id.desc()).all()

    def dashboard(self):
        with SessionLocal() as s:
            rows=s.query(LogisticsShipment).all(); today=datetime.utcnow().date(); delayed=sum(1 for r in rows if r.status=='Delayed')
            active=sum(1 for r in rows if r.status not in ('Delivered','Cancelled')); cost=sum(int(r.base_amount) for r in s.query(LogisticsCost).all())
            late=0
            for r in rows:
                eta=r.estimated_arrival or r.planned_arrival
                if eta and eta.date()<today and r.status not in ('Delivered','Cancelled'): late+=1
            return {'shipments':len(rows),'active':active,'delayed':delayed,'overdue_eta':late,'cost':cost}
