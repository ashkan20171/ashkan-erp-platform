from datetime import datetime, timedelta
import secrets
from sqlalchemy import func
from app.services.fiscal_period_service import FiscalPeriodService
from app.db.models import (SessionLocal, FleetVehicle, FleetDriver, FleetTrip, FleetFuelLog,
    FleetMaintenance, FleetTrackingEvent, DeliveryOrder, DeliveryRoutePlan, DeliveryRouteStop, DeliveryTrackingToken, DeliveryETAHistory, DeliverySLA, DeliveryStatusNotification, DeliveryException, DeliveryEscalation, DeliveryCostEntry, DeliveryRevenueEntry, FleetVehicleCostEntry, FleetVehicleLifecycle, FleetReplacementPlan, FleetAcquisitionRequest, FleetSupplierOffer, BusinessPartner, CommercialDocument, AuditLog)

class FleetService:
    def deliveries(self, status=None):
        with SessionLocal() as s:
            q=s.query(DeliveryOrder)
            if status: q=q.filter(DeliveryOrder.status==status)
            return q.order_by(DeliveryOrder.created_at.desc(),DeliveryOrder.id.desc()).all()

    def vehicles(self, status=None):
        with SessionLocal() as s:
            q=s.query(FleetVehicle)
            if status: q=q.filter(FleetVehicle.status==status)
            return q.order_by(FleetVehicle.vehicle_no).all()

    def add_vehicle(self, vehicle_no, plate_no, vehicle_type='Van', capacity_kg=0, fuel_type='Diesel', actor='system'):
        no=(vehicle_no or '').strip().upper(); plate=(plate_no or '').strip().upper()
        try: cap=int(capacity_kg or 0)
        except (TypeError,ValueError): return False,'ظرفیت نامعتبر است.'
        if not no or not plate: return False,'شماره خودرو و پلاک الزامی است.'
        if cap<0: return False,'ظرفیت نمی‌تواند منفی باشد.'
        with SessionLocal() as s:
            if s.query(FleetVehicle).filter((FleetVehicle.vehicle_no==no)|(FleetVehicle.plate_no==plate)).first(): return False,'شماره خودرو یا پلاک تکراری است.'
            s.add(FleetVehicle(vehicle_no=no,plate_no=plate,vehicle_type=(vehicle_type or 'Van'),capacity_kg=cap,fuel_type=(fuel_type or 'Diesel')))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FLEET_VEHICLE',entity='FleetVehicle',details=f'{no}:{plate}')); s.commit(); return True,'خودرو ثبت شد.'

    def update_vehicle_status(self, vehicle_id, status, actor='system'):
        if status not in ('Available','Assigned','In Service','Inactive'): return False,'وضعیت خودرو نامعتبر است.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,int(vehicle_id)) if vehicle_id else None
            if not v: return False,'خودرو پیدا نشد.'
            v.status=status; s.add(AuditLog(actor=actor,username=actor,action='UPDATE_FLEET_VEHICLE_STATUS',entity='FleetVehicle',details=f'{v.vehicle_no}:{status}')); s.commit(); return True,'وضعیت خودرو به‌روزرسانی شد.'

    def drivers(self, status=None):
        with SessionLocal() as s:
            q=s.query(FleetDriver)
            if status: q=q.filter(FleetDriver.status==status)
            return q.order_by(FleetDriver.full_name).all()

    def add_driver(self, code, full_name, phone='', license_no='', license_expiry='', actor='system'):
        code=(code or '').strip().upper(); name=(full_name or '').strip()
        if not code or not name: return False,'کد راننده و نام الزامی است.'
        try: exp=datetime.strptime(license_expiry.strip(),'%Y-%m-%d') if license_expiry.strip() else None
        except ValueError: return False,'تاریخ انقضای گواهینامه باید YYYY-MM-DD باشد.'
        with SessionLocal() as s:
            if s.query(FleetDriver).filter(FleetDriver.driver_code==code).first(): return False,'کد راننده تکراری است.'
            s.add(FleetDriver(driver_code=code,full_name=name,phone=phone.strip(),license_no=license_no.strip(),license_expiry=exp))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FLEET_DRIVER',entity='FleetDriver',details=code)); s.commit(); return True,'راننده ثبت شد.'

    def trips(self, status=None):
        with SessionLocal() as s:
            q=s.query(FleetTrip,FleetVehicle,FleetDriver,DeliveryOrder).join(FleetVehicle,FleetTrip.vehicle_id==FleetVehicle.id).join(FleetDriver,FleetTrip.driver_id==FleetDriver.id).outerjoin(DeliveryOrder,FleetTrip.delivery_order_id==DeliveryOrder.id)
            if status: q=q.filter(FleetTrip.status==status)
            return q.order_by(FleetTrip.created_at.desc(),FleetTrip.id.desc()).all()

    def create_trip(self, delivery_order_id, vehicle_id, driver_id, origin, destination, distance_km=0, load_kg=0, departure='', arrival='', actor='system'):
        try: did=int(delivery_order_id) if delivery_order_id else None; vid=int(vehicle_id); drid=int(driver_id); dist=int(distance_km or 0); load=int(load_kg or 0)
        except (TypeError,ValueError): return False,'مقادیر سفر نامعتبر است.'
        if dist<0 or load<0: return False,'مسافت یا بار نامعتبر است.'
        try: dep=datetime.strptime(departure.strip(),'%Y-%m-%d %H:%M') if departure.strip() else None; arr=datetime.strptime(arrival.strip(),'%Y-%m-%d %H:%M') if arrival.strip() else None
        except ValueError: return False,'تاریخ‌ها باید YYYY-MM-DD HH:MM باشند.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,vid); d=s.get(FleetDriver,drid); delivery=s.get(DeliveryOrder,did) if did else None
            if not v or not d: return False,'خودرو یا راننده پیدا نشد.'
            if did and not delivery: return False,'سفارش تحویل پیدا نشد.'
            if v.status in ('In Service','Inactive'): return False,'خودرو در وضعیت قابل تخصیص نیست.'
            if d.status not in ('Available','Assigned'): return False,'راننده در وضعیت قابل تخصیص نیست.'
            if v.capacity_kg and load>v.capacity_kg: return False,f'بار از ظرفیت خودرو بیشتر است ({v.capacity_kg} کیلوگرم).'
            no=f'TRP-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            score=max(0,100-min(100,dist//10))
            row=FleetTrip(trip_no=no,delivery_order_id=did,vehicle_id=vid,driver_id=drid,origin=origin.strip(),destination=destination.strip(),planned_distance_km=dist,planned_departure=dep,planned_arrival=arr,status='Planned',load_kg=load,route_score=score,created_by=actor)
            s.add(row); v.status='Assigned'; d.status='Assigned'
            s.flush()
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FLEET_TRIP',entity='FleetTrip',details=no)); s.commit(); return True,no

    def set_trip_status(self, trip_id, status, actual_distance_km='', actor='system'):
        allowed={'Planned','Dispatched','In Transit','Out for Delivery','Delivered','Failed','Cancelled'}
        if status not in allowed: return False,'وضعیت سفر نامعتبر است.'
        try: tid=int(trip_id); dist=int(actual_distance_km) if str(actual_distance_km).strip() else None
        except (TypeError,ValueError): return False,'سفر یا مسافت نامعتبر است.'
        with SessionLocal() as s:
            t=s.get(FleetTrip,tid)
            if not t: return False,'سفر پیدا نشد.'
            t.status=status
            if dist is not None and dist>=0: t.actual_distance_km=dist
            now=datetime.utcnow()
            if status in ('Dispatched','In Transit','Out for Delivery') and not t.actual_departure: t.actual_departure=now
            if status in ('Delivered','Failed','Cancelled') and not t.actual_arrival: t.actual_arrival=now
            if status in ('Delivered','Failed','Cancelled'):
                v=s.get(FleetVehicle,t.vehicle_id); d=s.get(FleetDriver,t.driver_id)
                if v: v.status='Available'
                if d: d.status='Available'
            s.add(AuditLog(actor=actor,username=actor,action='UPDATE_FLEET_TRIP_STATUS',entity='FleetTrip',details=f'{t.trip_no}:{status}')); s.commit(); return True,'وضعیت سفر به‌روزرسانی شد.'

    def add_fuel(self, vehicle_id, trip_id, liters, amount, currency='IRR', odometer_km=0, actor='system'):
        try: vid=int(vehicle_id); tid=int(trip_id) if trip_id else None; liters=int(liters); amount=int(amount); odo=int(odometer_km or 0)
        except (TypeError,ValueError): return False,'اطلاعات سوخت نامعتبر است.'
        if liters<=0 or amount<0 or odo<0: return False,'مقدار سوخت یا کیلومتر نامعتبر است.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,vid)
            if not v: return False,'خودرو پیدا نشد.'
            if tid and not s.get(FleetTrip,tid): return False,'سفر پیدا نشد.'
            s.add(FleetFuelLog(vehicle_id=vid,trip_id=tid,fuel_type=v.fuel_type,quantity_liters=liters,amount=amount,currency=(currency or 'IRR').upper(),odometer_km=odo))
            v.odometer_km=max(v.odometer_km,odo)
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FLEET_FUEL',entity='FleetFuelLog',details=f'{v.vehicle_no}:{liters}L')); s.commit(); return True,'سوخت ثبت شد.'

    def fuel_logs(self, vehicle_id=None):
        with SessionLocal() as s:
            q=s.query(FleetFuelLog,FleetVehicle).join(FleetVehicle,FleetFuelLog.vehicle_id==FleetVehicle.id)
            if vehicle_id: q=q.filter(FleetFuelLog.vehicle_id==int(vehicle_id))
            return q.order_by(FleetFuelLog.fuel_date.desc(),FleetFuelLog.id.desc()).all()

    def add_maintenance(self, vehicle_id, maintenance_type, service_date='', odometer_km=0, next_service_km=0, cost=0, currency='IRR', status='Scheduled', actor='system'):
        try: vid=int(vehicle_id); odo=int(odometer_km or 0); nxt=int(next_service_km or 0); c=int(cost or 0); dt=datetime.strptime(service_date.strip(),'%Y-%m-%d') if service_date.strip() else datetime.utcnow()
        except (TypeError,ValueError): return False,'اطلاعات سرویس نامعتبر است.'
        if min(odo,nxt,c)<0: return False,'مقادیر سرویس نمی‌توانند منفی باشند.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,vid)
            if not v: return False,'خودرو پیدا نشد.'
            s.add(FleetMaintenance(vehicle_id=vid,maintenance_type=maintenance_type.strip() or 'Service',service_date=dt,odometer_km=odo,next_service_km=nxt,cost=c,currency=(currency or 'IRR').upper(),status=status))
            if status=='In Service': v.status='In Service'
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FLEET_MAINTENANCE',entity='FleetMaintenance',details=v.vehicle_no)); s.commit(); return True,'سرویس خودرو ثبت شد.'

    def maintenance(self, vehicle_id=None):
        with SessionLocal() as s:
            q=s.query(FleetMaintenance,FleetVehicle).join(FleetVehicle,FleetMaintenance.vehicle_id==FleetVehicle.id)
            if vehicle_id: q=q.filter(FleetMaintenance.vehicle_id==int(vehicle_id))
            return q.order_by(FleetMaintenance.service_date.desc(),FleetMaintenance.id.desc()).all()

    def tracking(self, trip_id):
        with SessionLocal() as s: return s.query(FleetTrackingEvent).filter(FleetTrackingEvent.trip_id==int(trip_id)).order_by(FleetTrackingEvent.event_time.desc(),FleetTrackingEvent.id.desc()).all()

    def add_tracking(self, trip_id, event_type, location='', latitude='', longitude='', event_time='', speed_kmh=0, description='', actor='system'):
        try: tid=int(trip_id); speed=int(speed_kmh or 0); dt=datetime.strptime(event_time.strip(),'%Y-%m-%d %H:%M') if event_time.strip() else datetime.utcnow()
        except (TypeError,ValueError): return False,'اطلاعات رهگیری نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(FleetTrip,tid): return False,'سفر پیدا نشد.'
            s.add(FleetTrackingEvent(trip_id=tid,event_type=event_type.strip() or 'GPS',location=location.strip(),latitude=latitude.strip(),longitude=longitude.strip(),event_time=dt,speed_kmh=max(0,speed),description=description.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='ADD_FLEET_TRACKING',entity='FleetTrackingEvent',details=str(tid))); s.commit(); return True,'رویداد رهگیری ثبت شد.'

    def _route_for_delivery(self, s, delivery_id):
        row=s.query(DeliveryRoutePlan, DeliveryRouteStop).join(DeliveryRouteStop, DeliveryRouteStop.route_plan_id==DeliveryRoutePlan.id).filter(DeliveryRouteStop.delivery_order_id==int(delivery_id)).order_by(DeliveryRoutePlan.id.desc()).first()
        return row

    def create_tracking_token(self, delivery_id, expires_days=30, actor='system'):
        try: did=int(delivery_id); days=int(expires_days or 0)
        except (TypeError,ValueError): return False,'شناسه تحویل یا مدت اعتبار نامعتبر است.'
        if days<0 or days>3650: return False,'مدت اعتبار باید بین 0 تا 3650 روز باشد.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'سفارش تحویل پیدا نشد.'
            for old in s.query(DeliveryTrackingToken).filter_by(delivery_order_id=did,active=True).all(): old.active=False
            token=secrets.token_urlsafe(24)
            exp=datetime.utcnow()+timedelta(days=days) if days else None
            s.add(DeliveryTrackingToken(delivery_order_id=did,token=token,expires_at=exp,active=True,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_DELIVERY_TRACKING_TOKEN',entity='DeliveryTrackingToken',details=f'{d.delivery_no}:{token}'))
            s.commit(); return True,token

    def tracking_tokens(self, delivery_id=None):
        with SessionLocal() as s:
            q=s.query(DeliveryTrackingToken,DeliveryOrder).join(DeliveryOrder,DeliveryTrackingToken.delivery_order_id==DeliveryOrder.id)
            if delivery_id: q=q.filter(DeliveryTrackingToken.delivery_order_id==int(delivery_id))
            return q.order_by(DeliveryTrackingToken.created_at.desc(),DeliveryTrackingToken.id.desc()).all()

    def revoke_tracking_token(self, token, actor='system'):
        with SessionLocal() as s:
            row=s.query(DeliveryTrackingToken).filter_by(token=(token or '').strip()).first()
            if not row: return False,'توکن رهگیری پیدا نشد.'
            row.active=False; s.add(AuditLog(actor=actor,username=actor,action='REVOKE_DELIVERY_TRACKING_TOKEN',entity='DeliveryTrackingToken',details=token)); s.commit(); return True,'توکن غیرفعال شد.'

    def _eta_snapshot(self, s, delivery_id):
        route=self._route_for_delivery(s,delivery_id)
        if not route: return {'delivery_id':int(delivery_id),'status':'No Route','eta_minutes':0,'distance_remaining_km':0,'confidence':20,'current_stop_id':None,'route_plan_id':None}
        plan,stop=route
        stops=s.query(DeliveryRouteStop).filter(DeliveryRouteStop.route_plan_id==plan.id,DeliveryRouteStop.status.notin_(['Delivered','Completed'])).order_by(DeliveryRouteStop.sequence_no).all()
        current_event=None
        trip=s.query(FleetTrip).filter(FleetTrip.delivery_order_id==int(delivery_id)).order_by(FleetTrip.id.desc()).first()
        if trip: current_event=s.query(FleetTrackingEvent).filter_by(trip_id=trip.id).order_by(FleetTrackingEvent.event_time.desc(),FleetTrackingEvent.id.desc()).first()
        speed=40
        try:
            if current_event and int(current_event.speed_kmh or 0)>0: speed=int(current_event.speed_kmh)
        except Exception: pass
        remaining_distance=0; target=next((x for x in stops if x.id==stop.id),None) or (stops[0] if stops else None)
        if stops:
            remaining_distance=sum(int(x.distance_from_prev_km or 0) for x in stops if x.status not in ('Delivered','Completed'))
            tail=stops[-1]
            if plan.destination_lat and plan.destination_lon:
                c=self._coord(tail); end=self._coord(type('P',(),{'latitude':plan.destination_lat,'longitude':plan.destination_lon})())
                remaining_distance += self._distance(c,end) if c and end else 0
        service=sum(int(x.service_minutes or 0) for x in stops)
        eta=int(round((remaining_distance/max(15,speed))*60))+service
        confidence=85 if current_event and current_event.latitude and current_event.longitude else (65 if remaining_distance else 50)
        return {'delivery_id':int(delivery_id),'status':'Live' if current_event else 'Planned','eta_minutes':max(0,eta),'distance_remaining_km':max(0,remaining_distance),'confidence':confidence,'current_stop_id':target.id if target else None,'route_plan_id':plan.id,'speed_kmh':speed,'last_event':current_event}

    @staticmethod
    def _coord_obj(lat, lon):
        try: return float(lat),float(lon)
        except (TypeError,ValueError): return None

    def calculate_delivery_eta(self, delivery_id, actor='system'):
        try: did=int(delivery_id)
        except (TypeError,ValueError): return False,'شناسه تحویل نامعتبر است.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'سفارش تحویل پیدا نشد.'
            snap=self._eta_snapshot(s,did)
            s.add(DeliveryETAHistory(delivery_order_id=did,route_plan_id=snap.get('route_plan_id'),route_stop_id=snap.get('current_stop_id'),eta_minutes=snap['eta_minutes'],distance_remaining_km=snap['distance_remaining_km'],confidence=snap['confidence'],source='LiveGPS' if snap.get('last_event') else 'RoutePlan'))
            s.commit(); return True,snap

    def eta_history(self, delivery_id=None):
        with SessionLocal() as s:
            q=s.query(DeliveryETAHistory,DeliveryOrder).join(DeliveryOrder,DeliveryETAHistory.delivery_order_id==DeliveryOrder.id)
            if delivery_id: q=q.filter(DeliveryETAHistory.delivery_order_id==int(delivery_id))
            return q.order_by(DeliveryETAHistory.estimated_at.desc(),DeliveryETAHistory.id.desc()).all()

    def public_tracking(self, token):
        with SessionLocal() as s:
            row=s.query(DeliveryTrackingToken,DeliveryOrder).join(DeliveryOrder,DeliveryTrackingToken.delivery_order_id==DeliveryOrder.id).filter(DeliveryTrackingToken.token==(token or '').strip(),DeliveryTrackingToken.active==True).first()
            if not row: return False,'توکن رهگیری معتبر نیست یا غیرفعال شده است.'
            t,d=row
            if t.expires_at and t.expires_at<datetime.utcnow(): t.active=False; s.commit(); return False,'توکن رهگیری منقضی شده است.'
            t.last_viewed_at=datetime.utcnow(); snap=self._eta_snapshot(s,d.id)
            result={'delivery_no':d.delivery_no,'status':d.status,'recipient':d.recipient_name,'address':d.address,'eta_minutes':snap['eta_minutes'],'distance_remaining_km':snap['distance_remaining_km'],'confidence':snap['confidence'],'current_stop_id':snap['current_stop_id'],'last_location':snap['last_event'].location if snap.get('last_event') else ''}
            s.commit(); return True,result

    def set_delivery_sla(self, delivery_id, promised_at, actor='system'):
        try: did=int(delivery_id); promised=datetime.strptime(promised_at.strip(),'%Y-%m-%d %H:%M')
        except (TypeError,ValueError): return False,'زمان SLA باید YYYY-MM-DD HH:MM باشد.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'سفارش تحویل پیدا نشد.'
            row=s.query(DeliverySLA).filter_by(delivery_order_id=did).first()
            if not row: row=DeliverySLA(delivery_order_id=did,promised_at=promised,created_by=actor); s.add(row)
            else: row.promised_at=promised
            s.add(AuditLog(actor=actor,username=actor,action='SET_DELIVERY_SLA',entity='DeliverySLA',details=f'{d.delivery_no}:{promised_at}')); s.commit(); return True,'SLA ثبت شد.'

    def refresh_sla(self, delivery_id=None, actor='system'):
        with SessionLocal() as s:
            q=s.query(DeliverySLA,DeliveryOrder).join(DeliveryOrder,DeliverySLA.delivery_order_id==DeliveryOrder.id)
            if delivery_id: q=q.filter(DeliverySLA.delivery_order_id==int(delivery_id))
            rows=q.all(); now=datetime.utcnow()
            for sla,d in rows:
                actual=d.delivered_at
                end=actual or now
                delta=int((end-sla.promised_at).total_seconds()/60)
                sla.breach_minutes=max(0,delta); sla.actual_at=actual
                sla.status='Delivered Late' if actual and delta>0 else ('Delivered On Time' if actual else ('At Risk' if delta>0 else 'On Time'))
            s.commit(); return True,'SLA به‌روزرسانی شد.'

    def sla_report(self):
        self.refresh_sla()
        with SessionLocal() as s:
            rows=s.query(DeliverySLA,DeliveryOrder).join(DeliveryOrder,DeliverySLA.delivery_order_id==DeliveryOrder.id).order_by(DeliverySLA.promised_at.asc()).all()
            return rows

    def queue_status_notification(self, delivery_id, channel='InApp', event_type='Status', recipient='', message='', actor='system'):
        try: did=int(delivery_id)
        except (TypeError,ValueError): return False,'شناسه تحویل نامعتبر است.'
        allowed={'InApp','SMS','Email','WhatsApp'}
        if channel not in allowed: return False,'کانال اعلان نامعتبر است.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'سفارش تحویل پیدا نشد.'
            msg=(message or '').strip() or f'وضعیت سفارش {d.delivery_no}: {d.status}'
            rec=(recipient or '').strip() or d.recipient_phone
            row=DeliveryStatusNotification(delivery_order_id=did,channel=channel,event_type=event_type.strip() or 'Status',recipient=rec,message=msg,status='Queued',created_by=actor)
            s.add(row); s.commit(); return True,'اعلان در صف ثبت شد.'

    def notifications(self, delivery_id=None, status=None):
        with SessionLocal() as s:
            q=s.query(DeliveryStatusNotification,DeliveryOrder).join(DeliveryOrder,DeliveryStatusNotification.delivery_order_id==DeliveryOrder.id)
            if delivery_id: q=q.filter(DeliveryStatusNotification.delivery_order_id==int(delivery_id))
            if status: q=q.filter(DeliveryStatusNotification.status==status)
            return q.order_by(DeliveryStatusNotification.created_at.desc(),DeliveryStatusNotification.id.desc()).all()

    def mark_notification_sent(self, notification_id, reference='', actor='system'):
        with SessionLocal() as s:
            n=s.get(DeliveryStatusNotification,int(notification_id)) if notification_id else None
            if not n: return False,'اعلان پیدا نشد.'
            n.status='Sent'; n.sent_at=datetime.utcnow(); n.reference=(reference or '').strip(); s.add(AuditLog(actor=actor,username=actor,action='MARK_DELIVERY_NOTIFICATION_SENT',entity='DeliveryStatusNotification',details=str(n.id))); s.commit(); return True,'اعلان به‌عنوان ارسال‌شده ثبت شد.'

    def route_plans(self, status=None):
        with SessionLocal() as s:
            q=s.query(DeliveryRoutePlan, FleetVehicle, FleetDriver).outerjoin(FleetVehicle, DeliveryRoutePlan.vehicle_id==FleetVehicle.id).outerjoin(FleetDriver, DeliveryRoutePlan.driver_id==FleetDriver.id)
            if status: q=q.filter(DeliveryRoutePlan.status==status)
            return q.order_by(DeliveryRoutePlan.created_at.desc(), DeliveryRoutePlan.id.desc()).all()

    def create_route_plan(self, vehicle_id=None, driver_id=None, origin='', destination='', origin_lat='', origin_lon='', destination_lat='', destination_lon='', planned_date='', actor='system'):
        try:
            vid=int(vehicle_id) if vehicle_id else None; did=int(driver_id) if driver_id else None
            dt=datetime.strptime(planned_date.strip(), '%Y-%m-%d') if planned_date.strip() else None
        except (TypeError, ValueError): return False,'خودرو/راننده یا تاریخ برنامه نامعتبر است.'
        with SessionLocal() as s:
            if vid and not s.get(FleetVehicle,vid): return False,'خودرو پیدا نشد.'
            if did and not s.get(FleetDriver,did): return False,'راننده پیدا نشد.'
            no=f'RTE-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            row=DeliveryRoutePlan(plan_no=no,vehicle_id=vid,driver_id=did,origin=origin.strip(),destination=destination.strip(),origin_lat=origin_lat.strip(),origin_lon=origin_lon.strip(),destination_lat=destination_lat.strip(),destination_lon=destination_lon.strip(),planned_date=dt,status='Draft',created_by=actor)
            s.add(row); s.flush(); s.add(AuditLog(actor=actor,username=actor,action='CREATE_ROUTE_PLAN',entity='DeliveryRoutePlan',details=no)); s.commit(); return True,no

    def route_stops(self, plan_id):
        with SessionLocal() as s:
            return s.query(DeliveryRouteStop, DeliveryOrder).join(DeliveryOrder, DeliveryRouteStop.delivery_order_id==DeliveryOrder.id).filter(DeliveryRouteStop.route_plan_id==int(plan_id)).order_by(DeliveryRouteStop.sequence_no,DeliveryRouteStop.id).all()

    def add_route_stop(self, plan_id, delivery_order_id, priority='Normal', address='', latitude='', longitude='', load_kg=0, service_minutes=10, actor='system'):
        try: pid=int(plan_id); did=int(delivery_order_id); load=int(load_kg or 0); service=int(service_minutes or 0)
        except (TypeError, ValueError): return False,'اطلاعات توقف نامعتبر است.'
        if load<0 or service<0: return False,'بار و زمان سرویس نمی‌توانند منفی باشند.'
        if priority not in ('Urgent','High','Normal','Low'): return False,'اولویت نامعتبر است.'
        with SessionLocal() as s:
            plan=s.get(DeliveryRoutePlan,pid); delivery=s.get(DeliveryOrder,did)
            if not plan: return False,'برنامه مسیر پیدا نشد.'
            if not delivery: return False,'سفارش تحویل پیدا نشد.'
            if s.query(DeliveryRouteStop).filter(DeliveryRouteStop.route_plan_id==pid,DeliveryRouteStop.delivery_order_id==did).first(): return False,'این سفارش قبلاً به مسیر اضافه شده است.'
            if not address.strip(): address=(delivery.address or '').strip()
            maxcap=s.get(FleetVehicle,plan.vehicle_id).capacity_kg if plan.vehicle_id and s.get(FleetVehicle,plan.vehicle_id) else 0
            current=sum(x.load_kg for x in s.query(DeliveryRouteStop).filter(DeliveryRouteStop.route_plan_id==pid).all())
            if maxcap and current+load>maxcap: return False,f'ظرفیت خودرو کافی نیست؛ ظرفیت {maxcap} کیلوگرم است.'
            seq=s.query(DeliveryRouteStop).filter(DeliveryRouteStop.route_plan_id==pid).count()+1
            s.add(DeliveryRouteStop(route_plan_id=pid,delivery_order_id=did,sequence_no=seq,priority=priority,address=address,latitude=latitude.strip(),longitude=longitude.strip(),load_kg=load,service_minutes=service,status='Planned'))
            plan.status='Draft'; s.add(AuditLog(actor=actor,username=actor,action='ADD_ROUTE_STOP',entity='DeliveryRouteStop',details=f'{plan.plan_no}:{delivery.delivery_no}')); s.commit(); return True,'توقف به مسیر اضافه شد.'

    @staticmethod
    def _coord(stop):
        try: return float(stop.latitude), float(stop.longitude)
        except (TypeError,ValueError): return None

    @staticmethod
    def _distance(a,b):
        import math
        if not a or not b: return 0
        lat1,lon1=a; lat2,lon2=b; r=6371.0
        p1=math.radians(lat1); p2=math.radians(lat2); dp=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
        h=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
        return int(round(2*r*math.asin(math.sqrt(min(1,h)))))

    def optimize_route(self, plan_id, actor='system'):
        try: pid=int(plan_id)
        except (TypeError,ValueError): return False,'برنامه مسیر نامعتبر است.'
        with SessionLocal() as s:
            plan=s.get(DeliveryRoutePlan,pid)
            if not plan: return False,'برنامه مسیر پیدا نشد.'
            stops=s.query(DeliveryRouteStop).filter(DeliveryRouteStop.route_plan_id==pid).all()
            if not stops: return False,'حداقل یک توقف لازم است.'
            priority={'Urgent':0,'High':1,'Normal':2,'Low':3}
            current=None
            try:
                current=(float(plan.origin_lat),float(plan.origin_lon))
            except (TypeError,ValueError): current=None
            remaining=list(stops); ordered=[]; total_distance=0; total_service=0
            while remaining:
                if current:
                    candidates=[(self._distance(current,self._coord(x)) if self._coord(x) else 10**9, priority.get(x.priority,2), x.id, x) for x in remaining]
                    candidates.sort(key=lambda z:(z[1],z[0],z[2]))
                    _,_,_,pick=candidates[0]
                else:
                    remaining.sort(key=lambda x:(priority.get(x.priority,2),x.id)); pick=remaining[0]
                ordered.append(pick); remaining.remove(pick)
                nxt=self._coord(pick); d=self._distance(current,nxt) if current and nxt else 0
                pick.distance_from_prev_km=d; total_distance+=d; total_service+=int(pick.service_minutes or 0); current=nxt or current
            if current:
                try: end=(float(plan.destination_lat),float(plan.destination_lon)); total_distance+=self._distance(current,end) if end else 0
                except (TypeError,ValueError): pass
            for i,stop in enumerate(ordered,1):
                stop.sequence_no=i; stop.eta_minutes=int(sum(int(x.distance_from_prev_km or 0) for x in ordered[:i])*2 + sum(int(x.service_minutes or 0) for x in ordered[:i]))
            load=sum(int(x.load_kg or 0) for x in ordered); plan.total_load_kg=load; plan.total_distance_km=total_distance; plan.eta_minutes=int(total_distance*2+total_service); plan.route_score=max(0,100-min(100,total_distance//10)-min(30,max(0,len(ordered)-5)*5)); plan.status='Optimized'
            s.add(AuditLog(actor=actor,username=actor,action='OPTIMIZE_ROUTE_PLAN',entity='DeliveryRoutePlan',details=f'{plan.plan_no}:{total_distance}km')); s.commit(); return True,f'مسیر بهینه شد: {total_distance} km'

    def set_route_plan_status(self, plan_id, status, actor='system'):
        if status not in ('Draft','Optimized','Dispatched','In Progress','Completed','Cancelled'): return False,'وضعیت مسیر نامعتبر است.'
        with SessionLocal() as s:
            row=s.get(DeliveryRoutePlan,int(plan_id))
            if not row: return False,'برنامه مسیر پیدا نشد.'
            row.status=status; s.add(AuditLog(actor=actor,username=actor,action='UPDATE_ROUTE_PLAN_STATUS',entity='DeliveryRoutePlan',details=f'{row.plan_no}:{status}')); s.commit(); return True,'وضعیت مسیر به‌روزرسانی شد.'

    def delivery_performance_dashboard(self, period_days=30):
        """Return operational delivery KPIs for the selected rolling period."""
        try: days=max(1,min(3650,int(period_days or 30)))
        except (TypeError,ValueError): days=30
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days)
            deliveries=s.query(DeliveryOrder).filter(DeliveryOrder.created_at>=cutoff).all()
            total=len(deliveries); delivered=[d for d in deliveries if d.delivered_at]
            on_time=late=0; total_delay=0; durations=[]
            sla_rows=s.query(DeliverySLA).join(DeliveryOrder,DeliverySLA.delivery_order_id==DeliveryOrder.id).filter(DeliveryOrder.created_at>=cutoff).all()
            for sla in sla_rows:
                if sla.actual_at:
                    if sla.actual_at<=sla.promised_at: on_time+=1
                    else:
                        late+=1; total_delay+=max(0,int(sla.breach_minutes or 0))
            for d in delivered:
                if d.dispatch_at and d.delivered_at:
                    durations.append(max(0,int((d.delivered_at-d.dispatch_at).total_seconds()/60)))
            exceptions=s.query(DeliveryException).join(DeliveryOrder,DeliveryException.delivery_order_id==DeliveryOrder.id).filter(DeliveryOrder.created_at>=cutoff).all()
            active_exceptions=sum(1 for x in exceptions if x.status!='Resolved')
            critical=sum(1 for x in exceptions if x.severity=='Critical' and x.status!='Resolved')
            trips=s.query(FleetTrip).filter(FleetTrip.created_at>=cutoff).all()
            completed_trips=[x for x in trips if x.status=='Completed' or x.actual_arrival]
            total_distance=sum(max(0,int(x.actual_distance_km or x.planned_distance_km or 0)) for x in trips)
            sla_total=len(sla_rows); sla_on_time=sum(1 for x in sla_rows if x.actual_at and x.actual_at<=x.promised_at)
            return {
                'period_days':days,'from_date':cutoff,'total_deliveries':total,'delivered':len(delivered),
                'active_deliveries':max(0,total-len(delivered)),'sla_total':sla_total,'sla_on_time':sla_on_time,
                'sla_compliance_rate':round((sla_on_time/sla_total)*100,1) if sla_total else 0,
                'on_time':on_time,'late':late,'on_time_rate':round((on_time/(on_time+late))*100,1) if (on_time+late) else 0,
                'avg_delivery_minutes':round(sum(durations)/len(durations),1) if durations else 0,
                'avg_delay_minutes':round(total_delay/late,1) if late else 0,'total_delay_minutes':total_delay,
                'exceptions':len(exceptions),'active_exceptions':active_exceptions,'critical_exceptions':critical,
                'exception_rate':round((len(exceptions)/total)*100,1) if total else 0,'trips':len(trips),
                'completed_trips':len(completed_trips),'total_distance_km':total_distance,
                'notifications_queued':s.query(DeliveryStatusNotification).join(DeliveryOrder,DeliveryStatusNotification.delivery_order_id==DeliveryOrder.id).filter(DeliveryOrder.created_at>=cutoff,DeliveryStatusNotification.status=='Queued').count()
            }

    def driver_performance(self, period_days=30):
        try: days=max(1,min(3650,int(period_days or 30)))
        except (TypeError,ValueError): days=30
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days)
            rows=s.query(FleetDriver,FleetTrip).join(FleetTrip,FleetTrip.driver_id==FleetDriver.id).filter(FleetTrip.created_at>=cutoff).all()
            result={}
            for driver,trip in rows:
                key=driver.id; item=result.setdefault(key,{'code':driver.driver_code,'name':driver.full_name,'trips':0,'completed':0,'distance_km':0,'avg_route_score':0,'scores':[],'deliveries':0,'on_time':0,'late':0})
                item['trips']+=1; item['completed']+=1 if (trip.status=='Completed' or trip.actual_arrival) else 0
                item['distance_km']+=max(0,int(trip.actual_distance_km or trip.planned_distance_km or 0))
                item['scores'].append(int(trip.route_score or 0))
                if trip.delivery_order_id:
                    item['deliveries']+=1
                    d=s.get(DeliveryOrder,trip.delivery_order_id)
                    sla=s.query(DeliverySLA).filter_by(delivery_order_id=trip.delivery_order_id).first()
                    if d and d.delivered_at and sla:
                        if d.delivered_at<=sla.promised_at: item['on_time']+=1
                        else: item['late']+=1
            out=[]
            for x in result.values():
                x['avg_route_score']=round(sum(x.pop('scores'))/max(1,x['trips']),1)
                x['on_time_rate']=round(x['on_time']/(x['on_time']+x['late'])*100,1) if x['on_time']+x['late'] else 0
                out.append(x)
            return sorted(out,key=lambda x:(-x['on_time_rate'],-x['completed'],-x['avg_route_score'],x['name']))

    def vehicle_performance(self, period_days=30):
        try: days=max(1,min(3650,int(period_days or 30)))
        except (TypeError,ValueError): days=30
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days)
            rows=s.query(FleetVehicle,FleetTrip).join(FleetTrip,FleetTrip.vehicle_id==FleetVehicle.id).filter(FleetTrip.created_at>=cutoff).all()
            result={}
            for vehicle,trip in rows:
                item=result.setdefault(vehicle.id,{'vehicle_no':vehicle.vehicle_no,'plate_no':vehicle.plate_no,'type':vehicle.vehicle_type,'trips':0,'completed':0,'distance_km':0,'avg_route_score':0,'scores':[],'load_kg':0})
                item['trips']+=1; item['completed']+=1 if (trip.status=='Completed' or trip.actual_arrival) else 0
                item['distance_km']+=max(0,int(trip.actual_distance_km or trip.planned_distance_km or 0)); item['load_kg']+=max(0,int(trip.load_kg or 0)); item['scores'].append(int(trip.route_score or 0))
            out=[]
            for x in result.values(): x['avg_route_score']=round(sum(x.pop('scores'))/max(1,x['trips']),1); out.append(x)
            return sorted(out,key=lambda x:(-x['completed'],-x['distance_km'],x['vehicle_no']))

    def delivery_performance_trend(self, period_days=30):
        try: days=max(1,min(3650,int(period_days or 30)))
        except (TypeError,ValueError): days=30
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days)
            deliveries=s.query(DeliveryOrder).filter(DeliveryOrder.created_at>=cutoff).all()
            buckets={}
            for d in deliveries:
                key=(d.delivered_at or d.created_at).strftime('%Y-%m-%d')
                item=buckets.setdefault(key,{'date':key,'deliveries':0,'delivered':0,'late':0,'delay_minutes':0})
                item['deliveries']+=1; item['delivered']+=1 if d.delivered_at else 0
                sla=s.query(DeliverySLA).filter_by(delivery_order_id=d.id).first()
                if sla and sla.actual_at and sla.actual_at>sla.promised_at:
                    item['late']+=1; item['delay_minutes']+=max(0,int(sla.breach_minutes or 0))
            return [buckets[k] for k in sorted(buckets)]

    def route_dashboard(self):
        with SessionLocal() as s:
            plans=s.query(DeliveryRoutePlan).all(); stops=s.query(DeliveryRouteStop).all()
            return {'plans':len(plans),'optimized':sum(1 for x in plans if x.status=='Optimized'),'active':sum(1 for x in plans if x.status in ('Dispatched','In Progress')),'completed':sum(1 for x in plans if x.status=='Completed'),'stops':len(stops),'distance':sum(int(x.total_distance_km or 0) for x in plans),'load':sum(int(x.total_load_kg or 0) for x in plans),'avg_score':int(sum(int(x.route_score or 0) for x in plans)/len(plans)) if plans else 0}

    def create_delivery_exception(self, delivery_id, category='Delay', severity='Medium', reason='', impact_minutes=0, owner='', actor='system'):
        try: did=int(delivery_id); impact=int(impact_minutes or 0)
        except (TypeError,ValueError): return False,'شناسه تحویل یا زمان اثر نامعتبر است.'
        if category not in ('Delay','Vehicle','Driver','Customer','Address','Weather','Capacity','Traffic','Other'): return False,'دسته‌بندی استثنا نامعتبر است.'
        if severity not in ('Low','Medium','High','Critical'): return False,'شدت استثنا نامعتبر است.'
        if impact < 0: return False,'زمان اثر نمی‌تواند منفی باشد.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'سفارش تحویل پیدا نشد.'
            route=self._route_for_delivery(s,did)
            row=DeliveryException(delivery_order_id=did,route_plan_id=route[0].id if route else None,category=category,severity=severity,reason=(reason or '').strip(),impact_minutes=impact,owner=(owner or '').strip(),created_by=actor)
            s.add(row); s.flush()
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_DELIVERY_EXCEPTION',entity='DeliveryException',details=f'{d.delivery_no}:{category}:{severity}'))
            s.commit(); return True,'استثنای تحویل ثبت شد.'

    def delivery_exceptions(self, delivery_id=None, status=None):
        with SessionLocal() as s:
            q=s.query(DeliveryException,DeliveryOrder).join(DeliveryOrder,DeliveryException.delivery_order_id==DeliveryOrder.id)
            if delivery_id: q=q.filter(DeliveryException.delivery_order_id==int(delivery_id))
            if status: q=q.filter(DeliveryException.status==status)
            return q.order_by(DeliveryException.detected_at.desc(),DeliveryException.id.desc()).all()

    def resolve_delivery_exception(self, exception_id, resolution='', actor='system'):
        with SessionLocal() as s:
            row=s.get(DeliveryException,int(exception_id)) if exception_id else None
            if not row: return False,'استثنا پیدا نشد.'
            row.status='Resolved'; row.resolved_at=datetime.utcnow(); row.resolution=(resolution or '').strip()
            s.add(AuditLog(actor=actor,username=actor,action='RESOLVE_DELIVERY_EXCEPTION',entity='DeliveryException',details=f'{row.id}:{row.resolution}')); s.commit(); return True,'استثنا بسته شد.'

    def escalate_delivery_exception(self, exception_id, level=1, target='', message='', actor='system'):
        try: level=int(level)
        except (TypeError,ValueError): return False,'سطح Escalation نامعتبر است.'
        if level<1 or level>5: return False,'سطح Escalation باید بین 1 و 5 باشد.'
        with SessionLocal() as s:
            row=s.get(DeliveryException,int(exception_id)) if exception_id else None
            if not row: return False,'استثنا پیدا نشد.'
            esc=DeliveryEscalation(exception_id=row.id,level=level,target=(target or '').strip(),message=(message or '').strip(),created_by=actor)
            s.add(esc); row.status='Escalated'
            s.add(AuditLog(actor=actor,username=actor,action='ESCALATE_DELIVERY_EXCEPTION',entity='DeliveryEscalation',details=f'{row.id}:L{level}:{target}')); s.commit(); return True,'Escalation ثبت شد.'

    def acknowledge_escalation(self, escalation_id, actor='system'):
        with SessionLocal() as s:
            row=s.get(DeliveryEscalation,int(escalation_id)) if escalation_id else None
            if not row: return False,'Escalation پیدا نشد.'
            row.status='Acknowledged'; row.acknowledged_at=datetime.utcnow(); s.add(AuditLog(actor=actor,username=actor,action='ACK_DELIVERY_ESCALATION',entity='DeliveryEscalation',details=str(row.id))); s.commit(); return True,'Escalation تأیید شد.'

    def escalation_report(self, exception_id=None):
        with SessionLocal() as s:
            q=s.query(DeliveryEscalation,DeliveryException).join(DeliveryException,DeliveryEscalation.exception_id==DeliveryException.id)
            if exception_id: q=q.filter(DeliveryEscalation.exception_id==int(exception_id))
            return q.order_by(DeliveryEscalation.escalated_at.desc(),DeliveryEscalation.id.desc()).all()

    def exception_dashboard(self):
        with SessionLocal() as s:
            rows=s.query(DeliveryException).all(); esc=s.query(DeliveryEscalation).all()
            return {'total':len(rows),'open':sum(1 for x in rows if x.status=='Open'),'escalated':sum(1 for x in rows if x.status=='Escalated'),'resolved':sum(1 for x in rows if x.status=='Resolved'),'critical':sum(1 for x in rows if x.severity=='Critical' and x.status!='Resolved'),'impact_minutes':sum(int(x.impact_minutes or 0) for x in rows),'pending_escalations':sum(1 for x in esc if x.status=='Pending')}

    def add_delivery_cost(self, delivery_id, cost_type='Other', amount=0, currency='IRR', quantity=1, unit='unit', reference='', notes='', trip_id=None, actor='system'):
        try: did=int(delivery_id); value=int(amount or 0); qty=int(quantity or 1)
        except (TypeError,ValueError): return False,'مقادیر هزینه نامعتبر است.'
        if value < 0 or qty <= 0: return False,'مبلغ هزینه یا تعداد نامعتبر است.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'تحویل پیدا نشد.'
            row=DeliveryCostEntry(delivery_order_id=did,trip_id=(int(trip_id) if trip_id else None),cost_type=(cost_type or 'Other'),amount=value,currency=(currency or 'IRR'),quantity=qty,unit=(unit or 'unit'),reference=(reference or '').strip(),notes=(notes or '').strip(),created_by=actor)
            s.add(row); s.add(AuditLog(actor=actor,username=actor,action='CREATE_DELIVERY_COST',entity='DeliveryCostEntry',details=f'{d.delivery_no}:{cost_type}:{value}')); s.commit(); return True,'هزینه تحویل ثبت شد.'

    def add_delivery_revenue(self, delivery_id, amount=0, currency='IRR', revenue_type='Delivery', reference='', notes='', actor='system'):
        try: did=int(delivery_id); value=int(amount or 0)
        except (TypeError,ValueError): return False,'مبلغ درآمد نامعتبر است.'
        if value < 0: return False,'مبلغ درآمد نمی‌تواند منفی باشد.'
        with SessionLocal() as s:
            d=s.get(DeliveryOrder,did)
            if not d: return False,'تحویل پیدا نشد.'
            s.add(DeliveryRevenueEntry(delivery_order_id=did,amount=value,currency=(currency or 'IRR'),revenue_type=(revenue_type or 'Delivery'),reference=(reference or '').strip(),notes=(notes or '').strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_DELIVERY_REVENUE',entity='DeliveryRevenueEntry',details=f'{d.delivery_no}:{value}')); s.commit(); return True,'درآمد تحویل ثبت شد.'

    def delivery_profitability(self, delivery_id=None, period_days=30):
        try: days=max(1,min(3650,int(period_days or 30)))
        except (TypeError,ValueError): days=30
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days)
            q=s.query(DeliveryOrder).filter(DeliveryOrder.created_at>=cutoff)
            if delivery_id: q=q.filter(DeliveryOrder.id==int(delivery_id))
            deliveries=q.order_by(DeliveryOrder.created_at.desc()).all(); rows=[]
            for d in deliveries:
                costs=s.query(DeliveryCostEntry).filter_by(delivery_order_id=d.id).all(); revenues=s.query(DeliveryRevenueEntry).filter_by(delivery_order_id=d.id).all()
                revenue=sum(int(x.amount or 0) for x in revenues); cost=sum(int(x.amount or 0) for x in costs); fuel=sum(x.amount for x in costs if x.cost_type=='Fuel'); driver=sum(x.amount for x in costs if x.cost_type=='Driver'); toll=sum(x.amount for x in costs if x.cost_type=='Toll'); maintenance=sum(x.amount for x in costs if x.cost_type=='Maintenance'); distance=0
                trip=s.query(FleetTrip).filter(FleetTrip.delivery_order_id==d.id).order_by(FleetTrip.created_at.desc()).first()
                if trip: distance=max(0,int(trip.actual_distance_km or trip.planned_distance_km or 0))
                margin=revenue-cost; margin_pct=round((margin/revenue)*100,1) if revenue else 0
                rows.append({'delivery_id':d.id,'delivery_no':d.delivery_no,'status':d.status,'revenue':revenue,'cost':cost,'margin':margin,'margin_pct':margin_pct,'fuel':fuel,'driver_cost':driver,'toll':toll,'maintenance':maintenance,'other_cost':max(0,cost-fuel-driver-toll-maintenance),'distance_km':distance,'cost_per_km':round(cost/distance,1) if distance else 0})
            return rows

    def delivery_profitability_dashboard(self, period_days=30):
        rows=self.delivery_profitability(period_days=period_days)
        revenue=sum(x['revenue'] for x in rows); cost=sum(x['cost'] for x in rows); distance=sum(x['distance_km'] for x in rows); margin=revenue-cost
        return {'deliveries':len(rows),'revenue':revenue,'cost':cost,'margin':margin,'margin_pct':round(margin/revenue*100,1) if revenue else 0,'distance_km':distance,'cost_per_km':round(cost/distance,1) if distance else 0,'profitable':sum(1 for x in rows if x['margin']>0),'loss_making':sum(1 for x in rows if x['margin']<0)}

    def add_vehicle_cost(self, vehicle_id, cost_type='Overhead', amount=0, currency='IRR', quantity=1, trip_id=None, reference='', notes='', actor='system'):
        try: vid=int(vehicle_id); value=int(amount or 0); qty=int(quantity or 1); tid=int(trip_id) if trip_id else None
        except (TypeError,ValueError): return False,'اطلاعات هزینه خودرو نامعتبر است.'
        if value<0 or qty<=0: return False,'مبلغ یا تعداد نامعتبر است.'
        allowed={'Fuel','Maintenance','Driver','Insurance','Depreciation','Toll','Overhead','Other'}
        if cost_type not in allowed: return False,'نوع هزینه خودرو نامعتبر است.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,vid)
            if not v: return False,'خودرو پیدا نشد.'
            if tid and not s.get(FleetTrip,tid): return False,'سفر پیدا نشد.'
            s.add(FleetVehicleCostEntry(vehicle_id=vid,trip_id=tid,cost_type=cost_type,amount=value,currency=currency or 'IRR',quantity=qty,reference=(reference or '').strip(),notes=(notes or '').strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_FLEET_VEHICLE_COST',entity='FleetVehicleCostEntry',details=f'{v.vehicle_no}:{cost_type}:{value}')); s.commit(); return True,'هزینه خودرو ثبت شد.'

    def vehicle_profitability(self, vehicle_id=None, period_days=365):
        try: days=max(1,min(3650,int(period_days or 365)))
        except (TypeError,ValueError): days=365
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days); q=s.query(FleetVehicle).order_by(FleetVehicle.vehicle_no)
            if vehicle_id: q=q.filter(FleetVehicle.id==int(vehicle_id))
            rows=[]
            for v in q.all():
                trips=s.query(FleetTrip).filter(FleetTrip.vehicle_id==v.id,FleetTrip.created_at>=cutoff).all(); tids=[t.id for t in trips]
                fuel=s.query(FleetFuelLog).filter(FleetFuelLog.vehicle_id==v.id,FleetFuelLog.fuel_date>=cutoff).all(); maint=s.query(FleetMaintenance).filter(FleetMaintenance.vehicle_id==v.id,FleetMaintenance.service_date>=cutoff).all(); own=s.query(FleetVehicleCostEntry).filter(FleetVehicleCostEntry.vehicle_id==v.id,FleetVehicleCostEntry.incurred_at>=cutoff).all()
                dcost=s.query(DeliveryCostEntry).filter(DeliveryCostEntry.trip_id.in_(tids),DeliveryCostEntry.created_at>=cutoff).all() if tids else []
                dids=[t.delivery_order_id for t in trips if t.delivery_order_id]; rev=sum(int(x.amount or 0) for x in s.query(DeliveryRevenueEntry).filter(DeliveryRevenueEntry.delivery_order_id.in_(dids),DeliveryRevenueEntry.created_at>=cutoff).all()) if dids else 0
                fuel_cost=sum(int(x.amount or 0) for x in fuel)+sum(int(x.amount or 0) for x in own if x.cost_type=='Fuel'); maint_cost=sum(int(x.cost or 0) for x in maint)+sum(int(x.amount or 0) for x in own if x.cost_type=='Maintenance'); driver=sum(int(x.amount or 0) for x in dcost if x.cost_type=='Driver')+sum(int(x.amount or 0) for x in own if x.cost_type=='Driver'); toll=sum(int(x.amount or 0) for x in dcost if x.cost_type=='Toll')+sum(int(x.amount or 0) for x in own if x.cost_type=='Toll'); other=sum(int(x.amount or 0) for x in dcost if x.cost_type not in ('Driver','Toll'))+sum(int(x.amount or 0) for x in own if x.cost_type not in ('Fuel','Maintenance','Driver','Toll')); cost=fuel_cost+maint_cost+driver+toll+other; dist=sum(max(0,int(t.actual_distance_km or t.planned_distance_km or 0)) for t in trips); margin=rev-cost; liters=sum(int(x.quantity_liters or 0) for x in fuel)
                rows.append({'vehicle_id':v.id,'vehicle_no':v.vehicle_no,'plate_no':v.plate_no,'type':v.vehicle_type,'trips':len(trips),'completed':sum(1 for t in trips if t.status=='Delivered'),'distance_km':dist,'revenue':rev,'cost':cost,'margin':margin,'margin_pct':round(margin/rev*100,1) if rev else 0,'fuel_cost':fuel_cost,'maintenance_cost':maint_cost,'driver_cost':driver,'toll_cost':toll,'other_cost':other,'fuel_liters':liters,'cost_per_km':round(cost/dist,1) if dist else 0,'revenue_per_km':round(rev/dist,1) if dist else 0,'fuel_efficiency':round(dist/liters,2) if liters else 0})
            return rows

    def vehicle_profitability_dashboard(self, period_days=365):
        rows=self.vehicle_profitability(period_days=period_days); revenue=sum(x['revenue'] for x in rows); cost=sum(x['cost'] for x in rows); dist=sum(x['distance_km'] for x in rows); margin=revenue-cost
        return {'vehicles':len(rows),'revenue':revenue,'cost':cost,'margin':margin,'margin_pct':round(margin/revenue*100,1) if revenue else 0,'distance_km':dist,'cost_per_km':round(cost/dist,1) if dist else 0,'profitable':sum(1 for x in rows if x['margin']>0),'loss_making':sum(1 for x in rows if x['margin']<0)}

    def trip_profitability(self, period_days=365):
        try: days=max(1,min(3650,int(period_days or 365)))
        except (TypeError,ValueError): days=365
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days); rows=[]
            for t in s.query(FleetTrip).filter(FleetTrip.created_at>=cutoff).order_by(FleetTrip.created_at.desc()).all():
                did=t.delivery_order_id; rev=sum(int(x.amount or 0) for x in s.query(DeliveryRevenueEntry).filter(DeliveryRevenueEntry.delivery_order_id==did).all()) if did else 0; direct=sum(int(x.amount or 0) for x in s.query(DeliveryCostEntry).filter(DeliveryCostEntry.trip_id==t.id).all()); vehicle=sum(int(x.amount or 0) for x in s.query(FleetVehicleCostEntry).filter(FleetVehicleCostEntry.trip_id==t.id).all()); cost=direct+vehicle; dist=max(0,int(t.actual_distance_km or t.planned_distance_km or 0)); margin=rev-cost
                rows.append({'trip_no':t.trip_no,'vehicle_id':t.vehicle_id,'driver_id':t.driver_id,'distance_km':dist,'revenue':rev,'cost':cost,'margin':margin,'margin_pct':round(margin/rev*100,1) if rev else 0,'cost_per_km':round(cost/dist,1) if dist else 0})
            return rows


    # Phase82 — Fleet Asset Acquisition & Renewal Procurement
    def create_acquisition_request(self, vehicle_type="Van", fuel_type="Diesel", quantity=1, target_budget=0, currency="IRR", required_by=None, replacement_plan_id=None, notes="", actor="system"):
        try: qty=int(quantity); budget=int(target_budget or 0)
        except (TypeError,ValueError): return False,"تعداد و بودجه باید عددی باشند."
        if qty<=0 or budget<0: return False,"تعداد یا بودجه معتبر نیست."
        with SessionLocal() as s:
            if replacement_plan_id and not s.get(FleetReplacementPlan,int(replacement_plan_id)): return False,"برنامه نوسازی پیدا نشد."
            no=f"FAR-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            obj=FleetAcquisitionRequest(request_no=no,replacement_plan_id=int(replacement_plan_id) if replacement_plan_id else None,vehicle_type=(vehicle_type or "Van"),fuel_type=(fuel_type or "Diesel"),quantity=qty,target_budget=budget,currency=currency or "IRR",required_by=required_by,status="Open",notes=(notes or "").strip(),created_by=actor)
            s.add(obj); s.add(AuditLog(actor=actor,username=actor,action="CREATE_FLEET_ACQUISITION_REQUEST",entity="FleetAcquisitionRequest",details=no)); s.commit(); return True,f"درخواست خرید {no} ثبت شد."

    def acquisition_requests(self, statuses=None):
        with SessionLocal() as s:
            q=s.query(FleetAcquisitionRequest)
            if statuses: q=q.filter(FleetAcquisitionRequest.status.in_(list(statuses)))
            return q.order_by(FleetAcquisitionRequest.id.desc()).limit(500).all()

    def add_fleet_supplier_offer(self, request_id, supplier_id, model_name, unit_price, quantity=None, delivery_days=0, warranty_months=0, financing_cost=0, currency="IRR", notes="", actor="system"):
        try: price=int(unit_price); days=int(delivery_days or 0); warranty=int(warranty_months or 0); financing=int(financing_cost or 0)
        except (TypeError,ValueError): return False,"مقادیر پیشنهاد معتبر نیست."
        with SessionLocal() as s:
            req=s.get(FleetAcquisitionRequest,int(request_id)); supplier=s.get(BusinessPartner,int(supplier_id))
            if not req or req.status in ("Cancelled","Ordered","Closed"): return False,"درخواست خرید معتبر یا باز نیست."
            if not supplier or not supplier.is_active or supplier.partner_type not in ("Supplier","Both"): return False,"تأمین‌کننده معتبر نیست."
            qty=req.quantity if quantity in (None,"") else int(quantity)
            if price<0 or qty<=0 or days<0 or warranty<0 or financing<0: return False,"مقادیر پیشنهاد معتبر نیست."
            total=price*qty+financing
            obj=FleetSupplierOffer(request_id=req.id,supplier_id=supplier.id,model_name=(model_name or "").strip(),unit_price=price,quantity=qty,delivery_days=days,warranty_months=warranty,financing_cost=financing,total_cost=total,currency=currency or req.currency,status="Quoted",notes=(notes or "").strip(),created_by=actor)
            s.add(obj); req.status="Quoted"; s.add(AuditLog(actor=actor,username=actor,action="ADD_FLEET_SUPPLIER_OFFER",entity="FleetSupplierOffer",details=f"request={req.request_no}; supplier={supplier.id}; total={total}")); s.commit(); return True,"پیشنهاد تأمین‌کننده ثبت شد."

    def fleet_offer_comparison(self, request_id):
        with SessionLocal() as s:
            req=s.get(FleetAcquisitionRequest,int(request_id))
            if not req: return []
            offers=s.query(FleetSupplierOffer).filter(FleetSupplierOffer.request_id==req.id).order_by(FleetSupplierOffer.total_cost.asc(),FleetSupplierOffer.delivery_days.asc()).all(); out=[]
            for o in offers:
                supplier=s.get(BusinessPartner,o.supplier_id)
                budget=req.target_budget or 0
                price_score=40 if budget and o.total_cost<=budget else (20 if budget and o.total_cost<=budget*1.1 else 0)
                delivery_score=max(0,30-min(30,o.delivery_days))
                warranty_score=min(20,max(0,int(o.warranty_months/6)))
                financing_score=10 if o.financing_cost==0 else max(0,10-min(10,int(o.financing_cost/max(1,o.total_cost)*100)))
                score=min(100,price_score+delivery_score+warranty_score+financing_score)
                o.evaluation_score=score
                out.append({"offer":o,"supplier":supplier,"score":score,"within_budget":(not budget or o.total_cost<=budget)})
            s.commit(); return out

    def select_fleet_offer(self, offer_id, actor="system"):
        with SessionLocal() as s:
            offer=s.get(FleetSupplierOffer,int(offer_id))
            if not offer: return False,"پیشنهاد پیدا نشد."
            req=s.get(FleetAcquisitionRequest,offer.request_id)
            if not req: return False,"درخواست خرید پیدا نشد."
            if offer.status in ("Rejected","Cancelled"): return False,"این پیشنهاد قابل انتخاب نیست."
            for x in s.query(FleetSupplierOffer).filter(FleetSupplierOffer.request_id==req.id).all(): x.status="Selected" if x.id==offer.id else "Rejected"
            req.status="Approved"
            s.add(AuditLog(actor=actor,username=actor,action="SELECT_FLEET_SUPPLIER_OFFER",entity="FleetSupplierOffer",details=f"request={req.request_no}; offer={offer.id}")); s.commit(); return True,"پیشنهاد تأمین‌کننده انتخاب و برای سفارش آماده شد."

    def create_fleet_purchase_order(self, offer_id, actor="system"):
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except Exception as exc: return False,str(exc)
        with SessionLocal() as s:
            offer=s.get(FleetSupplierOffer,int(offer_id)); req=s.get(FleetAcquisitionRequest,offer.request_id) if offer else None
            if not offer or not req: return False,"پیشنهاد یا درخواست خرید پیدا نشد."
            if offer.status!="Selected": return False,"ابتدا یک پیشنهاد را انتخاب کنید."
            existing=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseOrder",CommercialDocument.notes.like(f"%fleet_offer_id={offer.id}%")).first()
            if existing: return False,f"سفارش {existing.document_no} قبلاً ایجاد شده است."
            no=f"PO-FLEET-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            po=CommercialDocument(document_no=no,document_type="PurchaseOrder",partner_id=offer.supplier_id,status="Confirmed",subtotal=offer.total_cost,discount=0,tax=0,total=offer.total_cost,created_by=actor,notes=f"Fleet renewal; fleet_request_id={req.id}; fleet_offer_id={offer.id}; model={offer.model_name}")
            s.add(po); req.status="Ordered"; offer.status="Ordered"; s.add(AuditLog(actor=actor,username=actor,action="CREATE_FLEET_PURCHASE_ORDER",entity="PurchaseOrder",details=f"{no}; fleet_offer={offer.id}")); s.commit(); return True,f"سفارش خرید {no} ایجاد شد."

    def fleet_procurement_dashboard(self):
        with SessionLocal() as s:
            reqs=s.query(FleetAcquisitionRequest).all(); offers=s.query(FleetSupplierOffer).all()
            open_count=sum(1 for r in reqs if r.status in ("Open","Quoted","Approved")); ordered=sum(1 for r in reqs if r.status=="Ordered"); budget=sum(int(r.target_budget or 0) for r in reqs if r.status in ("Open","Quoted","Approved")); selected=sum(int(o.total_cost or 0) for o in offers if o.status in ("Selected","Ordered")); return {"requests":len(reqs),"open":open_count,"ordered":ordered,"budget":budget,"selected_value":selected,"offers":len(offers)}

    def upsert_vehicle_lifecycle(self, vehicle_id, acquisition_date=None, acquisition_cost=0, residual_value=0, useful_life_months=60, useful_life_km=250000, replacement_threshold_pct=80, currency='IRR', notes='', actor='system'):
        try:
            vid=int(vehicle_id); acq=int(acquisition_cost or 0); residual=int(residual_value or 0); life=int(useful_life_months or 60); km=int(useful_life_km or 250000); threshold=int(replacement_threshold_pct or 80)
        except (TypeError,ValueError): return False,'اطلاعات چرخه عمر نامعتبر است.'
        if acq<0 or residual<0 or residual>acq or life<=0 or km<=0 or threshold<=0 or threshold>100: return False,'مقادیر چرخه عمر نامعتبر است.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,vid)
            if not v: return False,'خودرو پیدا نشد.'
            obj=s.query(FleetVehicleLifecycle).filter_by(vehicle_id=vid).first()
            if obj is None: obj=FleetVehicleLifecycle(vehicle_id=vid); s.add(obj)
            obj.acquisition_date=acquisition_date or obj.acquisition_date or datetime.utcnow(); obj.acquisition_cost=acq; obj.residual_value=residual; obj.useful_life_months=life; obj.useful_life_km=km; obj.replacement_threshold_pct=threshold; obj.currency=currency or 'IRR'; obj.notes=(notes or '').strip(); obj.created_by=actor
            s.add(AuditLog(actor=actor,username=actor,action='UPSERT_FLEET_VEHICLE_LIFECYCLE',entity='FleetVehicleLifecycle',details=f'{v.vehicle_no}:{acq}:{life}m:{km}km')); s.commit(); return True,'اطلاعات چرخه عمر خودرو ذخیره شد.'

    def vehicle_lifecycle(self, vehicle_id=None, period_days=3650):
        try: days=max(1,min(10000,int(period_days or 3650)))
        except (TypeError,ValueError): days=3650
        with SessionLocal() as s:
            cutoff=datetime.utcnow()-timedelta(days=days); q=s.query(FleetVehicle).order_by(FleetVehicle.vehicle_no)
            if vehicle_id: q=q.filter(FleetVehicle.id==int(vehicle_id))
            rows=[]; now=datetime.utcnow()
            for v in q.all():
                profile=s.query(FleetVehicleLifecycle).filter_by(vehicle_id=v.id).first()
                trips=s.query(FleetTrip).filter(FleetTrip.vehicle_id==v.id).all()
                distance_total=sum(max(0,int(t.actual_distance_km or t.planned_distance_km or 0)) for t in trips)
                recent_trips=[t for t in trips if t.created_at and t.created_at>=cutoff]
                recent_distance=sum(max(0,int(t.actual_distance_km or t.planned_distance_km or 0)) for t in recent_trips)
                fuel=s.query(FleetFuelLog).filter(FleetFuelLog.vehicle_id==v.id,FleetFuelLog.fuel_date>=cutoff).all()
                maint=s.query(FleetMaintenance).filter(FleetMaintenance.vehicle_id==v.id,FleetMaintenance.service_date>=cutoff).all()
                own=s.query(FleetVehicleCostEntry).filter(FleetVehicleCostEntry.vehicle_id==v.id,FleetVehicleCostEntry.incurred_at>=cutoff).all()
                operating=sum(int(x.amount or 0) for x in fuel)+sum(int(x.cost or 0) for x in maint)+sum(int(x.amount or 0) for x in own if x.cost_type!='Depreciation')
                acquisition=int(profile.acquisition_cost or 0) if profile else 0; residual=int(profile.residual_value or 0) if profile else 0; life=max(1,int(profile.useful_life_months or 60)) if profile else 60; life_km=max(1,int(profile.useful_life_km or 250000)) if profile else 250000; threshold=int(profile.replacement_threshold_pct or 80) if profile else 80; acq_date=profile.acquisition_date if profile else v.created_at
                age_months=max(0,(now.year-acq_date.year)*12+(now.month-acq_date.month) - (1 if now.day<acq_date.day else 0)) if acq_date else 0
                depreciation_month=max(0,(acquisition-residual)/life); accumulated=min(max(0,acquisition-residual),depreciation_month*age_months); book_value=max(residual,acquisition-accumulated)
                age_pct=min(100,round(age_months/life*100,1)); km_pct=min(100,round(distance_total/life_km*100,1)); utilization=max(age_pct,km_pct); replacement=utilization>=threshold
                lifecycle_cost=acquisition-residual+operating+accumulated; remaining_months=max(0,life-age_months); remaining_km=max(0,life_km-distance_total)
                rows.append({'vehicle_id':v.id,'vehicle_no':v.vehicle_no,'plate_no':v.plate_no,'type':v.vehicle_type,'acquisition_date':acq_date.strftime('%Y-%m-%d') if acq_date else '', 'age_months':age_months,'age_pct':age_pct,'distance_km':distance_total,'recent_distance_km':recent_distance,'km_pct':km_pct,'replacement_threshold_pct':threshold,'replacement_score':round(utilization,1),'replace_recommended':replacement,'acquisition_cost':acquisition,'residual_value':residual,'accumulated_depreciation':round(accumulated),'book_value':round(book_value),'monthly_depreciation':round(depreciation_month),'operating_cost':operating,'lifecycle_cost':round(lifecycle_cost),'remaining_months':remaining_months,'remaining_km':remaining_km,'currency':profile.currency if profile else 'IRR'})
            return rows

    def vehicle_lifecycle_dashboard(self):
        rows=self.vehicle_lifecycle(); acquisition=sum(x['acquisition_cost'] for x in rows); book=sum(x['book_value'] for x in rows); operating=sum(x['operating_cost'] for x in rows); dep=sum(x['accumulated_depreciation'] for x in rows)
        return {'vehicles':len(rows),'acquisition_cost':acquisition,'book_value':book,'operating_cost':operating,'depreciation':dep,'lifecycle_cost':sum(x['lifecycle_cost'] for x in rows),'replacement_candidates':sum(1 for x in rows if x['replace_recommended'])}

    def upsert_replacement_plan(self, vehicle_id, target_date=None, status='Planned', priority='Medium', estimated_purchase_cost=0, expected_sale_value=0, expected_annual_savings=0, keep_annual_cost=0, replace_annual_cost=0, horizon_months=36, notes='', actor='system'):
        try:
            vid=int(vehicle_id); purchase=int(estimated_purchase_cost or 0); sale=int(expected_sale_value or 0); savings=int(expected_annual_savings or 0); keep=int(keep_annual_cost or 0); replace=int(replace_annual_cost or 0); horizon=int(horizon_months or 36)
        except (TypeError, ValueError): return False,'اطلاعات برنامه تعویض نامعتبر است.'
        if min(purchase,sale,savings,keep,replace)<0 or sale>purchase or horizon<=0: return False,'مقادیر مالی برنامه تعویض نامعتبر است.'
        with SessionLocal() as s:
            v=s.get(FleetVehicle,vid)
            if not v: return False,'خودرو پیدا نشد.'
            obj=s.query(FleetReplacementPlan).filter_by(vehicle_id=vid).first()
            if obj is None: obj=FleetReplacementPlan(vehicle_id=vid); s.add(obj)
            obj.target_date=target_date; obj.status=(status or 'Planned').strip(); obj.priority=(priority or 'Medium').strip(); obj.estimated_purchase_cost=purchase; obj.expected_sale_value=sale; obj.expected_annual_savings=savings; obj.keep_annual_cost=keep; obj.replace_annual_cost=replace; obj.horizon_months=horizon; obj.notes=(notes or '').strip(); obj.updated_at=datetime.utcnow(); obj.created_by=actor
            net_investment=max(0,purchase-sale); annual_benefit=max(0,keep-replace,savings); obj.decision_score=min(100,round((annual_benefit/max(1,net_investment))*100)); obj.recommendation='Replace' if obj.decision_score>=50 else 'Review'
            s.add(AuditLog(actor=actor,username=actor,action='UPSERT_FLEET_REPLACEMENT_PLAN',entity='FleetReplacementPlan',details=f'{v.vehicle_no}:{obj.recommendation}:{obj.decision_score}')); s.commit(); return True,'برنامه نوسازی خودرو ذخیره شد.'

    def fleet_replacement_analysis(self, period_days=365, horizon_months=36):
        try: days=max(30,min(3650,int(period_days or 365))); horizon=max(12,min(120,int(horizon_months or 36)))
        except (TypeError,ValueError): days,horizon=365,36
        with SessionLocal() as s:
            rows=[]; vehicles=s.query(FleetVehicle).order_by(FleetVehicle.vehicle_no).all(); now=datetime.utcnow()
            for v in vehicles:
                life=s.query(FleetVehicleLifecycle).filter_by(vehicle_id=v.id).first(); plan=s.query(FleetReplacementPlan).filter_by(vehicle_id=v.id).first()
                trips=s.query(FleetTrip).filter(FleetTrip.vehicle_id==v.id).all(); distance=sum(max(0,int(t.actual_distance_km or t.planned_distance_km or 0)) for t in trips)
                cutoff=now-timedelta(days=days); fuel=s.query(FleetFuelLog).filter(FleetFuelLog.vehicle_id==v.id,FleetFuelLog.fuel_date>=cutoff).all(); maint=s.query(FleetMaintenance).filter(FleetMaintenance.vehicle_id==v.id,FleetMaintenance.service_date>=cutoff).all(); own=s.query(FleetVehicleCostEntry).filter(FleetVehicleCostEntry.vehicle_id==v.id,FleetVehicleCostEntry.incurred_at>=cutoff).all()
                op=sum(int(x.amount or 0) for x in fuel)+sum(int(x.cost or 0) for x in maint)+sum(int(x.amount or 0) for x in own if x.cost_type!='Depreciation'); annual_cost=round(op*365/max(1,days)); cost_km=round(op/max(1,sum(max(0,int(t.actual_distance_km or t.planned_distance_km or 0)) for t in trips if t.created_at and t.created_at>=cutoff)))
                threshold=int(life.replacement_threshold_pct or 80) if life else 80; useful_months=max(1,int(life.useful_life_months or 60)) if life else 60; useful_km=max(1,int(life.useful_life_km or 250000)) if life else 250000; acq_date=life.acquisition_date if life else v.created_at; age=max(0,(now.year-acq_date.year)*12+(now.month-acq_date.month)-(1 if now.day<acq_date.day else 0)) if acq_date else 0; age_pct=min(100,round(age/useful_months*100,1)); km_pct=min(100,round(distance/useful_km*100,1)); lifecycle_score=max(age_pct,km_pct); urgency=min(100,round(lifecycle_score))
                plan_purchase=int(plan.estimated_purchase_cost or 0) if plan else 0; plan_sale=int(plan.expected_sale_value or 0) if plan else 0; net=max(0,plan_purchase-plan_sale); annual_benefit=max(0,(int(plan.keep_annual_cost)-int(plan.replace_annual_cost)) if plan else 0,int(plan.expected_annual_savings) if plan else 0); payback=round(net/annual_benefit,1) if annual_benefit>0 else None; financial_score=min(100,round((annual_benefit/max(1,net))*100)) if net else 0; decision=min(100,round(urgency*0.65+financial_score*0.35)); recommendation='Replace Now' if decision>=80 else ('Plan Replacement' if decision>=60 else ('Monitor' if decision>=40 else 'Keep'))
                if plan and plan.recommendation in ('Replace','Review') and plan.status not in ('Completed','Cancelled'): recommendation='Replace Now' if decision>=70 else recommendation
                rows.append({'vehicle_id':v.id,'vehicle_no':v.vehicle_no,'plate_no':v.plate_no,'status':v.status,'age_months':age,'age_pct':age_pct,'km_pct':km_pct,'replacement_score':decision,'operating_cost':op,'annual_operating_cost':annual_cost,'cost_per_km':cost_km,'purchase_cost':plan_purchase,'sale_value':plan_sale,'net_investment':net,'annual_benefit':annual_benefit,'payback_years':payback,'priority':plan.priority if plan else 'Medium','target_date':plan.target_date.strftime('%Y-%m-%d') if plan and plan.target_date else '', 'recommendation':recommendation})
            return rows

    def fleet_replacement_dashboard(self, period_days=365):
        rows=self.fleet_replacement_analysis(period_days); now=datetime.utcnow(); urgent=sum(1 for x in rows if x['recommendation']=='Replace Now'); planned=sum(1 for x in rows if x['recommendation']=='Plan Replacement'); budget=sum(x['net_investment'] for x in rows if x['recommendation'] in ('Replace Now','Plan Replacement')); annual_benefit=sum(x['annual_benefit'] for x in rows if x['recommendation'] in ('Replace Now','Plan Replacement')); return {'vehicles':len(rows),'replace_now':urgent,'plan_replacement':planned,'budget':budget,'annual_benefit':annual_benefit,'net_3y':max(0,annual_benefit*3-budget),'as_of':now.strftime('%Y-%m-%d')}

    def dashboard(self):
        with SessionLocal() as s:
            vehicles=s.query(FleetVehicle).all(); drivers=s.query(FleetDriver).all(); trips=s.query(FleetTrip).all()
            today=datetime.utcnow().date()
            exp_vehicle=sum(1 for v in vehicles if v.insurance_expiry and v.insurance_expiry.date()<=today)
            exp_driver=sum(1 for d in drivers if d.license_expiry and d.license_expiry.date()<=today)
            active=sum(1 for t in trips if t.status not in ('Delivered','Failed','Cancelled'))
            delivered=sum(1 for t in trips if t.status=='Delivered')
            distance=sum(int(t.actual_distance_km or 0) for t in trips)
            fuel_amount=sum(int(x.amount or 0) for x in s.query(FleetFuelLog).all())
            maintenance_cost=sum(int(x.cost or 0) for x in s.query(FleetMaintenance).all())
            return {'vehicles':len(vehicles),'available_vehicles':sum(1 for v in vehicles if v.status=='Available'),'drivers':len(drivers),'active_trips':active,'delivered':delivered,'distance':distance,'fuel_cost':fuel_amount,'maintenance_cost':maintenance_cost,'expired_vehicle_docs':exp_vehicle,'expired_driver_docs':exp_driver}
