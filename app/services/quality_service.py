from datetime import datetime
from sqlalchemy import func
from app.db.models import (
    SessionLocal, QualityInspection, QualityInspectionParameter, QualitySample,
    QualityNonconformance, QualityDisposition, QualityHold, QualityCAPA,
    Product, Warehouse, StockMovement, AuditLog,
)

class QualityService:
    def products(self):
        with SessionLocal() as s:
            return s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()

    def warehouses(self):
        with SessionLocal() as s:
            return s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all()

    def inspections(self, limit=200):
        with SessionLocal() as s:
            return s.query(QualityInspection).order_by(QualityInspection.id.desc()).limit(limit).all()

    def create_inspection(self, inspection_type='Incoming', entity_type='Product', entity_id='', inspector='', actor='system', notes=''):
        with SessionLocal() as s:
            no = f'QI-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            row = QualityInspection(inspection_no=no, inspection_type=inspection_type, entity_type=entity_type,
                                    entity_id=str(entity_id).strip(), inspector=inspector.strip() or actor,
                                    notes=notes.strip(), result='Pending')
            s.add(row); s.commit()
            return True, no

    def add_parameter(self, inspection_id, name, specification='', measured_value='', unit='', result='Pending', notes=''):
        with SessionLocal() as s:
            if not s.get(QualityInspection, inspection_id): return False, 'بازرسی معتبر نیست.'
            if not name.strip(): return False, 'نام پارامتر الزامی است.'
            s.add(QualityInspectionParameter(inspection_id=inspection_id, parameter_name=name.strip(), specification=specification.strip(),
                                             measured_value=measured_value.strip(), unit=unit.strip(), result=result, notes=notes.strip()))
            s.commit(); return True, 'پارامتر کیفیت ثبت شد.'

    def add_sample(self, inspection_id, sample_size, accepted_qty=0, rejected_qty=0, sample_no='', notes=''):
        try: sample_size, accepted_qty, rejected_qty = int(sample_size), int(accepted_qty), int(rejected_qty)
        except: return False, 'مقادیر نمونه‌برداری نامعتبر است.'
        if sample_size <= 0 or accepted_qty < 0 or rejected_qty < 0 or accepted_qty + rejected_qty > sample_size:
            return False, 'مقادیر نمونه‌برداری نامعتبر است.'
        result = 'Pass' if rejected_qty == 0 else ('Fail' if accepted_qty + rejected_qty == sample_size else 'Pending')
        with SessionLocal() as s:
            if not s.get(QualityInspection, inspection_id): return False, 'بازرسی معتبر نیست.'
            s.add(QualitySample(inspection_id=inspection_id, sample_no=sample_no.strip() or f'S-{inspection_id}-{datetime.utcnow().strftime("%H%M%S")}',
                                sample_size=sample_size, accepted_qty=accepted_qty, rejected_qty=rejected_qty, result=result, notes=notes.strip()))
            s.commit(); return True, 'نمونه کیفیت ثبت شد.'

    def complete_inspection(self, inspection_id, result='Pass', actor='system', notes=''):
        with SessionLocal() as s:
            row = s.get(QualityInspection, inspection_id)
            if not row: return False, 'بازرسی معتبر نیست.'
            params = s.query(QualityInspectionParameter).filter_by(inspection_id=inspection_id).all()
            samples = s.query(QualitySample).filter_by(inspection_id=inspection_id).all()
            if result == 'Pass' and any(p.result == 'Fail' for p in params): result = 'Fail'
            if result == 'Pass' and any(x.result == 'Fail' for x in samples): result = 'Fail'
            row.result = result
            if notes.strip(): row.notes = (row.notes + '\n' + notes.strip()).strip()
            s.add(AuditLog(actor=actor, username=actor, action='QUALITY_INSPECTION_COMPLETE', entity='QualityInspection', details=f'{row.inspection_no}:{result}'))
            s.commit(); return True, f'نتیجه بازرسی: {result}'

    def create_nonconformance(self, inspection_id=None, severity='Medium', category='General', root_cause='', corrective_action='', actor='system'):
        with SessionLocal() as s:
            if inspection_id and not s.get(QualityInspection, inspection_id): return False, 'بازرسی معتبر نیست.'
            no = f'NC-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            row = QualityNonconformance(nc_no=no, inspection_id=inspection_id, severity=severity, category=category.strip() or 'General',
                                        root_cause=root_cause.strip(), corrective_action=corrective_action.strip(), status='Open')
            s.add(row); s.commit(); return True, no

    def create_capa(self, nonconformance_id=None, capa_type='Corrective', owner='', action='', due_date=None):
        with SessionLocal() as s:
            if nonconformance_id and not s.get(QualityNonconformance, nonconformance_id): return False, 'عدم انطباق معتبر نیست.'
            no = f'CAPA-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            s.add(QualityCAPA(capa_no=no, nonconformance_id=nonconformance_id, capa_type=capa_type, owner=owner.strip(), action=action.strip(), due_date=due_date))
            s.commit(); return True, no

    def quarantine(self, inspection_id, product_id, warehouse_id, quantity, reference='', actor='system', notes=''):
        try: quantity = int(quantity)
        except: return False, 'مقدار نامعتبر است.'
        if quantity <= 0: return False, 'مقدار باید مثبت باشد.'
        with SessionLocal() as s:
            ins, product, wh = s.get(QualityInspection, inspection_id), s.get(Product, product_id), s.get(Warehouse, warehouse_id)
            if not ins or not product or not wh: return False, 'بازرسی، محصول یا انبار معتبر نیست.'
            s.add(QualityHold(inspection_id=inspection_id, product_id=product_id, warehouse_id=warehouse_id, quantity=quantity, status='Quarantine', reference=reference.strip(), notes=notes.strip()))
            s.add(StockMovement(product_id=product_id, warehouse_id=warehouse_id, movement_type='QUALITY_HOLD', quantity=quantity, unit_cost=product.purchase_price or 0, reference=reference.strip() or ins.inspection_no, notes='قرنطینه کیفیت', created_by=actor))
            s.commit(); return True, 'موجودی به قرنطینه کیفیت منتقل شد.'

    def dispose_hold(self, hold_id, disposition, actor='system', reason=''):
        with SessionLocal() as s:
            hold = s.get(QualityHold, hold_id)
            if not hold or hold.status != 'Quarantine': return False, 'قرنطینه معتبر یا باز نیست.'
            hold.status = disposition
            hold.released_at = datetime.utcnow(); hold.released_by = actor
            s.add(QualityDisposition(inspection_id=hold.inspection_id, disposition=disposition, quantity=hold.quantity,
                                     warehouse_id=hold.warehouse_id, reason=reason.strip(), status='Closed', decided_by=actor))
            s.commit(); return True, f'Disposition: {disposition}'

    def holds(self, limit=200):
        with SessionLocal() as s:
            return s.query(QualityHold).order_by(QualityHold.id.desc()).limit(limit).all()

    def dashboard(self):
        with SessionLocal() as s:
            inspections = s.query(func.count(QualityInspection.id)).scalar() or 0
            pending = s.query(func.count(QualityInspection.id)).filter_by(result='Pending').scalar() or 0
            passed = s.query(func.count(QualityInspection.id)).filter_by(result='Pass').scalar() or 0
            failed = s.query(func.count(QualityInspection.id)).filter_by(result='Fail').scalar() or 0
            nc = s.query(func.count(QualityNonconformance.id)).filter(QualityNonconformance.status != 'Closed').scalar() or 0
            holds = s.query(func.count(QualityHold.id)).filter_by(status='Quarantine').scalar() or 0
            capa = s.query(func.count(QualityCAPA.id)).filter(QualityCAPA.status != 'Closed').scalar() or 0
            yield_pct = round((passed / inspections) * 100, 1) if inspections else 0
            return {'inspections': inspections, 'pending': pending, 'passed': passed, 'failed': failed,
                    'yield_pct': yield_pct, 'open_nc': nc, 'quarantine': holds, 'open_capa': capa}
