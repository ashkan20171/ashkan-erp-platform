from datetime import datetime
from sqlalchemy import func
from app.db.models import (SessionLocal, TradeShipment, TradeItem, TradeCost, BusinessPartner, Product, CommercialDocument, AuditLog,
    CustomsDeclaration, CustomsCharge, ClearanceDocument, LandedCostAllocation)

class InternationalTradeService:
    def partners(self):
        with SessionLocal() as s:
            return s.query(BusinessPartner).filter(BusinessPartner.is_active == True).order_by(BusinessPartner.name).all()

    def products(self):
        with SessionLocal() as s:
            return s.query(Product).filter(Product.is_active == True).order_by(Product.sku).all()

    def documents(self, types=None):
        with SessionLocal() as s:
            q=s.query(CommercialDocument)
            if types: q=q.filter(CommercialDocument.document_type.in_(types))
            return q.order_by(CommercialDocument.document_date.desc(), CommercialDocument.id.desc()).all()

    def create_shipment(self, direction, partner_id, currency, incoterm, origin, destination,
                        pol, pod, transport, expected_ship, expected_arrival, hs_code='',
                        document_id=None, notes='', actor='system'):
        direction=(direction or '').strip().title(); currency=(currency or 'IRR').strip().upper()
        if direction not in ('Import','Export'): return False,'نوع عملیات باید Import یا Export باشد.'
        try: partner_id=int(partner_id); document_id=int(document_id) if document_id else None
        except (TypeError,ValueError): return False,'طرف حساب یا سند تجاری نامعتبر است.'
        if not partner_id: return False,'طرف حساب الزامی است.'
        try:
            ship_dt=datetime.strptime(expected_ship.strip(),'%Y-%m-%d') if expected_ship.strip() else None
            arr_dt=datetime.strptime(expected_arrival.strip(),'%Y-%m-%d') if expected_arrival.strip() else None
        except ValueError: return False,'تاریخ‌ها باید YYYY-MM-DD باشند.'
        with SessionLocal() as s:
            if not s.get(BusinessPartner, partner_id): return False,'طرف حساب پیدا نشد.'
            if document_id and not s.get(CommercialDocument, document_id): return False,'سند تجاری پیدا نشد.'
            stamp=datetime.utcnow().strftime('%Y%m%d%H%M%S%f')
            no=f'TRD-{stamp[-14:]}'
            row=TradeShipment(trade_no=no,direction=direction,partner_id=partner_id,document_id=document_id,
                currency=currency,incoterm=(incoterm or '').strip().upper(),origin_country=(origin or '').strip(),
                destination_country=(destination or '').strip(),port_of_loading=(pol or '').strip(),
                port_of_discharge=(pod or '').strip(),transport_mode=(transport or 'Sea').strip(),
                hs_code=(hs_code or '').strip(),expected_ship_date=ship_dt,expected_arrival_date=arr_dt,
                status='Planned',notes=(notes or '').strip(),created_by=actor)
            s.add(row); s.flush()
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_TRADE_SHIPMENT',entity='TradeShipment',details=no))
            s.commit(); return True,no

    def shipments(self, direction=None, status=None):
        with SessionLocal() as s:
            q=s.query(TradeShipment,BusinessPartner).join(BusinessPartner,TradeShipment.partner_id==BusinessPartner.id)
            if direction: q=q.filter(TradeShipment.direction==direction)
            if status: q=q.filter(TradeShipment.status==status)
            return q.order_by(TradeShipment.created_at.desc(),TradeShipment.id.desc()).all()

    def add_item(self, shipment_id, product_id, quantity, unit_price, currency, hs_code='', origin_country='', actor='system'):
        try: shipment_id=int(shipment_id); product_id=int(product_id); quantity=int(quantity); unit_price=int(unit_price)
        except (TypeError,ValueError): return False,'مقادیر کالا نامعتبر است.'
        if quantity<=0 or unit_price<0: return False,'تعداد باید مثبت و قیمت نمی‌تواند منفی باشد.'
        with SessionLocal() as s:
            sh=s.get(TradeShipment,shipment_id); p=s.get(Product,product_id)
            if not sh or not p: return False,'محموله یا کالا پیدا نشد.'
            line=TradeItem(shipment_id=shipment_id,product_id=product_id,quantity=quantity,unit_price=unit_price,
                currency=(currency or sh.currency).upper(),hs_code=(hs_code or sh.hs_code).strip(),country_of_origin=(origin_country or '').strip())
            line.line_total=quantity*unit_price
            s.add(line); s.add(AuditLog(actor=actor,username=actor,action='ADD_TRADE_ITEM',entity='TradeItem',details=f'{sh.trade_no}:{p.sku}')); s.commit()
            return True,'قلم تجاری ثبت شد.'

    def add_cost(self, shipment_id, cost_type, amount, currency, rate, vendor='', reference='', actor='system'):
        try: shipment_id=int(shipment_id); amount=int(amount); rate=int(rate or 1)
        except (TypeError,ValueError): return False,'مبلغ و نرخ باید عددی باشند.'
        if amount<0 or rate<=0: return False,'مبلغ و نرخ باید معتبر باشند.'
        with SessionLocal() as s:
            sh=s.get(TradeShipment,shipment_id)
            if not sh: return False,'محموله پیدا نشد.'
            base_amount=amount if currency.upper()==sh.currency else amount*rate
            row=TradeCost(shipment_id=shipment_id,cost_type=(cost_type or 'Other').strip(),amount=amount,currency=(currency or sh.currency).upper(),exchange_rate=rate,base_amount=base_amount,vendor=(vendor or '').strip(),reference=(reference or '').strip(),created_by=actor)
            s.add(row); s.add(AuditLog(actor=actor,username=actor,action='ADD_TRADE_COST',entity='TradeCost',details=f'{sh.trade_no}:{cost_type}:{base_amount}')); s.commit()
            return True,'هزینه تجارت خارجی ثبت شد.'

    def items(self, shipment_id):
        with SessionLocal() as s:
            return s.query(TradeItem,Product).join(Product,TradeItem.product_id==Product.id).filter(TradeItem.shipment_id==shipment_id).order_by(TradeItem.id).all()

    def costs(self, shipment_id):
        with SessionLocal() as s:
            return s.query(TradeCost).filter(TradeCost.shipment_id==shipment_id).order_by(TradeCost.id).all()

    def landed_cost(self, shipment_id):
        with SessionLocal() as s:
            sh=s.get(TradeShipment,shipment_id)
            if not sh: return None
            goods=int(s.query(func.coalesce(func.sum(TradeItem.line_total),0)).filter(TradeItem.shipment_id==shipment_id).scalar() or 0)
            costs=int(s.query(func.coalesce(func.sum(TradeCost.base_amount),0)).filter(TradeCost.shipment_id==shipment_id).scalar() or 0)
            return {'goods_value':goods,'additional_costs':costs,'landed_cost':goods+costs,'currency':sh.currency}

    def set_status(self, shipment_id, status, actor='system'):
        allowed={'Planned','In Transit','Arrived','Customs','Cleared','Completed','Cancelled'}
        if status not in allowed: return False,'وضعیت نامعتبر است.'
        with SessionLocal() as s:
            sh=s.get(TradeShipment,shipment_id)
            if not sh: return False,'محموله پیدا نشد.'
            sh.status=status
            if status=='In Transit' and not sh.actual_ship_date: sh.actual_ship_date=datetime.utcnow()
            if status in ('Arrived','Customs','Cleared','Completed') and not sh.actual_arrival_date: sh.actual_arrival_date=datetime.utcnow()
            s.add(AuditLog(actor=actor,username=actor,action='UPDATE_TRADE_STATUS',entity='TradeShipment',details=f'{sh.trade_no}:{status}')); s.commit(); return True,'وضعیت به‌روزرسانی شد.'

    def dashboard(self):
        with SessionLocal() as s:
            rows=s.query(TradeShipment).all()
            imports=sum(1 for r in rows if r.direction=='Import'); exports=sum(1 for r in rows if r.direction=='Export')
            active=sum(1 for r in rows if r.status not in ('Completed','Cancelled'))
            landed=sum((self.landed_cost(r.id)['landed_cost'] for r in rows),0)
            return {'shipments':len(rows),'imports':imports,'exports':exports,'active':active,'landed_cost':landed}


    def customs_declarations(self, shipment_id=None):
        with SessionLocal() as s:
            q=s.query(CustomsDeclaration, TradeShipment).join(TradeShipment, CustomsDeclaration.shipment_id==TradeShipment.id)
            if shipment_id: q=q.filter(CustomsDeclaration.shipment_id==int(shipment_id))
            return q.order_by(CustomsDeclaration.id.desc()).all()

    def create_customs_declaration(self, shipment_id, declaration_no, customs_office, regime,
                                   declared_value, currency, hs_code='', actor='system', notes=''):
        try: shipment_id=int(shipment_id); declared_value=int(declared_value or 0)
        except (TypeError, ValueError): return False,'مقادیر اظهارنامه نامعتبر است.'
        if declared_value < 0 or not declaration_no.strip(): return False,'شماره اظهارنامه و ارزش معتبر الزامی است.'
        with SessionLocal() as s:
            sh=s.get(TradeShipment, shipment_id)
            if not sh: return False,'محموله پیدا نشد.'
            if s.query(CustomsDeclaration).filter(CustomsDeclaration.declaration_no==declaration_no.strip()).first(): return False,'شماره اظهارنامه تکراری است.'
            row=CustomsDeclaration(shipment_id=shipment_id,declaration_no=declaration_no.strip(),customs_office=customs_office.strip(),
                regime=regime.strip() or sh.direction,declared_value=declared_value,currency=(currency or sh.currency).upper(),
                hs_code=hs_code.strip(),notes=notes.strip(),created_by=actor)
            s.add(row); s.add(AuditLog(actor=actor,username=actor,action='CREATE_CUSTOMS_DECLARATION',entity='CustomsDeclaration',details=declaration_no.strip())); s.commit()
            return True,'اظهارنامه گمرکی ثبت شد.'

    def add_customs_charge(self, declaration_id, charge_type, amount, currency, exchange_rate=1, reference='', actor='system'):
        try: declaration_id=int(declaration_id); amount=int(amount); rate=int(exchange_rate or 1)
        except (TypeError, ValueError): return False,'مقادیر هزینه نامعتبر است.'
        if amount < 0 or rate <= 0: return False,'مبلغ و نرخ باید معتبر باشند.'
        with SessionLocal() as s:
            d=s.get(CustomsDeclaration,declaration_id)
            if not d: return False,'اظهارنامه پیدا نشد.'
            base=amount if (currency or d.currency).upper()==d.currency.upper() else amount*rate
            s.add(CustomsCharge(declaration_id=declaration_id,charge_type=charge_type.strip() or 'Other',amount=amount,currency=(currency or d.currency).upper(),exchange_rate=rate,base_amount=base,reference=reference.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='ADD_CUSTOMS_CHARGE',entity='CustomsCharge',details=f'{d.declaration_no}:{charge_type}:{base}')); s.commit()
            return True,'هزینه گمرکی ثبت شد.'

    def customs_charges(self, declaration_id):
        with SessionLocal() as s: return s.query(CustomsCharge).filter(CustomsCharge.declaration_id==int(declaration_id)).order_by(CustomsCharge.id).all()

    def update_customs_status(self, declaration_id, status, actor='system'):
        allowed={'Draft','Submitted','Under Review','Assessed','Released','Cancelled'}
        if status not in allowed: return False,'وضعیت نامعتبر است.'
        with SessionLocal() as s:
            d=s.get(CustomsDeclaration,int(declaration_id))
            if not d: return False,'اظهارنامه پیدا نشد.'
            d.status=status
            s.add(AuditLog(actor=actor,username=actor,action='UPDATE_CUSTOMS_STATUS',entity='CustomsDeclaration',details=f'{d.declaration_no}:{status}')); s.commit(); return True,'وضعیت اظهارنامه به‌روزرسانی شد.'

    def clearance_documents(self, shipment_id=None):
        with SessionLocal() as s:
            q=s.query(ClearanceDocument,TradeShipment).join(TradeShipment,ClearanceDocument.shipment_id==TradeShipment.id)
            if shipment_id: q=q.filter(ClearanceDocument.shipment_id==int(shipment_id))
            return q.order_by(ClearanceDocument.id.desc()).all()

    def add_clearance_document(self, shipment_id, document_type, document_no='', issue_date='', status='Pending', notes='', actor='system'):
        try: shipment_id=int(shipment_id)
        except (TypeError,ValueError): return False,'محموله نامعتبر است.'
        try: dt=datetime.strptime(issue_date.strip(),'%Y-%m-%d') if issue_date.strip() else None
        except ValueError: return False,'تاریخ باید YYYY-MM-DD باشد.'
        with SessionLocal() as s:
            if not s.get(TradeShipment,shipment_id): return False,'محموله پیدا نشد.'
            row=ClearanceDocument(shipment_id=shipment_id,document_type=document_type.strip(),document_no=document_no.strip(),issue_date=dt,status=status.strip() or 'Pending',notes=notes.strip(),created_by=actor)
            s.add(row); s.add(AuditLog(actor=actor,username=actor,action='ADD_CLEARANCE_DOCUMENT',entity='ClearanceDocument',details=f'{shipment_id}:{document_type}')); s.commit(); return True,'سند ترخیص ثبت شد.'

    def allocate_landed_cost(self, shipment_id, method='Value', actor='system'):
        method=(method or 'Value').strip().title()
        if method not in ('Value','Quantity','Weight'): return False,'روش تخصیص نامعتبر است.'
        with SessionLocal() as s:
            sh=s.get(TradeShipment,int(shipment_id))
            if not sh: return False,'محموله پیدا نشد.'
            items=s.query(TradeItem).filter(TradeItem.shipment_id==sh.id).order_by(TradeItem.id).all()
            if not items: return False,'محموله قلمی ندارد.'
            goods=sum(max(0,int(i.line_total)) for i in items)
            extra=sum(int(x.base_amount) for x in s.query(TradeCost).filter(TradeCost.shipment_id==sh.id).all())
            decl_ids=[x.id for x,_ in s.query(CustomsDeclaration,TradeShipment).filter(CustomsDeclaration.shipment_id==sh.id).all()]
            extra += sum(int(x.base_amount) for x in s.query(CustomsCharge).filter(CustomsCharge.declaration_id.in_(decl_ids)).all()) if decl_ids else 0
            weights=[]
            if method=='Quantity': weights=[max(0,int(i.quantity)) for i in items]
            elif method=='Weight': weights=[max(0,int(i.quantity)) for i in items]  # weight field is not yet modeled; quantity is safe proxy
            else: weights=[max(0,int(i.line_total)) for i in items]
            total_weight=sum(weights)
            if total_weight<=0: return False,'مبنای تخصیص صفر است.'
            s.query(LandedCostAllocation).filter(LandedCostAllocation.shipment_id==sh.id).delete(synchronize_session=False)
            allocated=0
            for idx,(item,w) in enumerate(zip(items,weights)):
                amount=(extra*w)//total_weight
                if idx==len(items)-1: amount=extra-allocated
                allocated+=amount
                total=int(item.line_total)+amount
                unit=total//max(1,int(item.quantity))
                s.add(LandedCostAllocation(shipment_id=sh.id,trade_item_id=item.id,allocation_method=method,allocated_amount=amount,total_item_cost=total,unit_landed_cost=unit,currency=sh.currency,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action='ALLOCATE_LANDED_COST',entity='LandedCostAllocation',details=f'{sh.trade_no}:{method}:{extra}')); s.commit()
            return True,f'Landed Cost به {len(items)} قلم تخصیص داده شد.'

    def landed_allocations(self, shipment_id):
        with SessionLocal() as s:
            return s.query(LandedCostAllocation,TradeItem,Product).join(TradeItem,LandedCostAllocation.trade_item_id==TradeItem.id).join(Product,TradeItem.product_id==Product.id).filter(LandedCostAllocation.shipment_id==int(shipment_id)).order_by(LandedCostAllocation.id).all()
