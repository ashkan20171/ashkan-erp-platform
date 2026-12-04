from datetime import datetime
from sqlalchemy import func
from app.db.models import (
    SessionLocal, Product, Warehouse, ManufacturingBOM, ManufacturingBOMLine,
    ManufacturingWorkOrder, ManufacturingMaterialIssue, ManufacturingProductionReceipt,
    ManufacturingWorkCenter, ManufacturingRouting, ManufacturingRoutingOperation,
    ManufacturingMRPPlan, ManufacturingMRPRequirement, ManufacturingProductionCost,
    ManufacturingCapacityPlan, ManufacturingPlannedOrder, ManufacturingWIPSnapshot, ManufacturingRoutingOperation, ManufacturingOperationExecution, ManufacturingTimeEntry, ManufacturingDowntime, QualityInspection,
    AuditLog, StockMovement,
)

class ManufacturingService:
    def products(self):
        with SessionLocal() as s:
            return s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()

    def warehouses(self):
        with SessionLocal() as s:
            return s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all()

    def boms(self):
        with SessionLocal() as s:
            return s.query(ManufacturingBOM, Product).join(Product, Product.id == ManufacturingBOM.product_id).order_by(ManufacturingBOM.id.desc()).all()

    def bom_lines(self, bom_id):
        with SessionLocal() as s:
            return s.query(ManufacturingBOMLine, Product).join(Product, Product.id == ManufacturingBOMLine.component_product_id).filter(ManufacturingBOMLine.bom_id == bom_id).all()

    def create_bom(self, product_id, version='1.0', quantity=1, status='Active', notes='', actor='system'):
        try: quantity = int(quantity)
        except: return False, 'مقدار BOM نامعتبر است.'
        if quantity <= 0: return False, 'مقدار BOM باید مثبت باشد.'
        with SessionLocal() as s:
            if not s.get(Product, product_id): return False, 'محصول معتبر نیست.'
            bom = ManufacturingBOM(product_id=product_id, version=version.strip() or '1.0', quantity=quantity, status=status, notes=notes.strip(), created_by=actor)
            s.add(bom); s.commit()
            return True, bom.id

    def add_bom_line(self, bom_id, component_product_id, quantity, scrap_pct=0, operation='', actor='system'):
        try: quantity, scrap_pct = int(quantity), int(scrap_pct)
        except: return False, 'مقادیر نامعتبر است.'
        if quantity <= 0 or scrap_pct < 0: return False, 'مقدار و ضایعات نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(ManufacturingBOM, bom_id) or not s.get(Product, component_product_id): return False, 'BOM یا محصول معتبر نیست.'
            s.add(ManufacturingBOMLine(bom_id=bom_id, component_product_id=component_product_id, quantity=quantity, scrap_pct=scrap_pct, operation=operation.strip()))
            s.commit()
        return True, 'جزء BOM ثبت شد.'

    def create_work_order(self, product_id, planned_qty, bom_id=None, actor='system', notes=''):
        try: qty = int(planned_qty)
        except: return False, 'تعداد تولید نامعتبر است.'
        if qty <= 0: return False, 'تعداد تولید باید مثبت باشد.'
        with SessionLocal() as s:
            if not s.get(Product, product_id): return False, 'محصول معتبر نیست.'
            no = f'WO-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            wo = ManufacturingWorkOrder(order_no=no, product_id=product_id, bom_id=bom_id, planned_qty=qty, notes=notes.strip(), created_by=actor)
            s.add(wo); s.commit()
            return True, no

    def work_orders(self, limit=200):
        with SessionLocal() as s:
            return s.query(ManufacturingWorkOrder, Product).join(Product, Product.id == ManufacturingWorkOrder.product_id).order_by(ManufacturingWorkOrder.id.desc()).limit(limit).all()

    def issue_materials(self, work_order_id, warehouse_id, actor='system'):
        with SessionLocal() as s:
            wo = s.get(ManufacturingWorkOrder, work_order_id)
            wh = s.get(Warehouse, warehouse_id)
            if not wo or not wh: return False, 'سفارش تولید یا انبار معتبر نیست.'
            if not wo.bom_id: return False, 'برای سفارش تولید BOM تعیین نشده است.'
            lines = s.query(ManufacturingBOMLine).filter_by(bom_id=wo.bom_id).all()
            if not lines: return False, 'BOM فاقد اجزا است.'
            for line in lines:
                qty = int((line.quantity * wo.planned_qty * (100 + line.scrap_pct)) / 100)
                inc = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=line.component_product_id, warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(['OPENING','RECEIPT','TRANSFER_IN','RETURN'])).scalar()
                out = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=line.component_product_id, warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(['ISSUE','TRANSFER_OUT'])).scalar()
                if int(inc or 0) - int(out or 0) < qty:
                    p = s.get(Product, line.component_product_id)
                    return False, f'موجودی {p.name if p else line.component_product_id} کافی نیست.'
            for line in lines:
                qty = int((line.quantity * wo.planned_qty * (100 + line.scrap_pct)) / 100)
                p = s.get(Product, line.component_product_id)
                s.add(StockMovement(product_id=line.component_product_id, warehouse_id=warehouse_id, movement_type='ISSUE', quantity=qty, unit_cost=p.purchase_price if p else 0, reference=wo.order_no, notes='مصرف مواد تولید', created_by=actor))
                s.add(ManufacturingMaterialIssue(work_order_id=wo.id, product_id=line.component_product_id, warehouse_id=warehouse_id, quantity=qty, reference=wo.order_no))
            wo.status = 'In Progress'; wo.actual_start = wo.actual_start or datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action='MANUFACTURING_MATERIAL_ISSUE', entity='ManufacturingWorkOrder', details=wo.order_no))
            s.commit()
        return True, 'مواد سفارش تولید مصرف و ثبت شد.'

    def receive_production(self, work_order_id, warehouse_id, quantity, actor='system'):
        try: qty = int(quantity)
        except: return False, 'مقدار تولید نامعتبر است.'
        if qty <= 0: return False, 'مقدار تولید باید مثبت باشد.'
        with SessionLocal() as s:
            wo, wh = s.get(ManufacturingWorkOrder, work_order_id), s.get(Warehouse, warehouse_id)
            if not wo or not wh: return False, 'سفارش تولید یا انبار معتبر نیست.'
            remaining = wo.planned_qty - wo.produced_qty
            if qty > remaining: return False, 'مقدار رسید بیشتر از باقیمانده تولید است.'
            p = s.get(Product, wo.product_id)
            unit_cost = self._estimated_unit_cost(s, wo.id)
            s.add(StockMovement(product_id=wo.product_id, warehouse_id=warehouse_id, movement_type='RECEIPT', quantity=qty, unit_cost=unit_cost, reference=wo.order_no, notes='رسید محصول تولیدی', created_by=actor))
            s.add(ManufacturingProductionReceipt(work_order_id=wo.id, product_id=wo.product_id, warehouse_id=warehouse_id, quantity=qty, reference=wo.order_no))
            wo.produced_qty += qty
            if wo.produced_qty >= wo.planned_qty:
                wo.status = 'Completed'; wo.actual_finish = datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action='MANUFACTURING_PRODUCTION_RECEIPT', entity='ManufacturingWorkOrder', details=f'{wo.order_no} qty={qty}'))
            s.commit()
        return True, f'رسید تولید {qty} {p.name if p else "واحد"} ثبت شد.'

    def _estimated_unit_cost(self, s, wo_id):
        wo = s.get(ManufacturingWorkOrder, wo_id)
        total = 0
        if wo and wo.bom_id:
            for line in s.query(ManufacturingBOMLine).filter_by(bom_id=wo.bom_id).all():
                p = s.get(Product, line.component_product_id)
                total += line.quantity * (p.purchase_price if p else 0) * (100 + line.scrap_pct) / 100
        extra = s.query(func.coalesce(func.sum(ManufacturingProductionCost.amount),0)).filter_by(work_order_id=wo_id).scalar()
        return int(total + int(extra or 0) / max(1, wo.planned_qty if wo else 1))

    def add_production_cost(self, work_order_id, cost_type, amount, reference='', notes='', actor='system'):
        try: amount = int(amount)
        except: return False, 'مبلغ نامعتبر است.'
        if amount < 0: return False, 'مبلغ نامعتبر است.'
        with SessionLocal() as s:
            if not s.get(ManufacturingWorkOrder, work_order_id): return False, 'سفارش تولید معتبر نیست.'
            s.add(ManufacturingProductionCost(work_order_id=work_order_id, cost_type=cost_type.strip() or 'Other', amount=amount, reference=reference.strip(), notes=notes.strip(), created_by=actor))
            s.commit()
        return True, 'هزینه تولید ثبت شد.'

    def create_mrp_plan(self, product_id, demand_qty, warehouse_id=None, actor='system'):
        try: demand_qty = int(demand_qty)
        except: return False, 'تقاضا نامعتبر است.'
        if demand_qty <= 0: return False, 'تقاضا باید مثبت باشد.'
        with SessionLocal() as s:
            p = s.get(Product, product_id)
            if not p: return False, 'محصول معتبر نیست.'
            plan = ManufacturingMRPPlan(plan_no=f'MRP-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}', product_id=product_id, demand_qty=demand_qty, warehouse_id=warehouse_id, status='Calculated', created_by=actor)
            s.add(plan); s.flush()
            bom = s.query(ManufacturingBOM).filter_by(product_id=product_id, status='Active').order_by(ManufacturingBOM.id.desc()).first()
            if not bom: s.commit(); return True, plan.plan_no
            for line in s.query(ManufacturingBOMLine).filter_by(bom_id=bom.id).all():
                required = int((line.quantity * demand_qty * (100 + line.scrap_pct)) / 100)
                available = 0
                if warehouse_id:
                    inc=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=line.component_product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(['OPENING','RECEIPT','TRANSFER_IN','RETURN'])).scalar()
                    out=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=line.component_product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(['ISSUE','TRANSFER_OUT'])).scalar()
                    available=int(inc or 0)-int(out or 0)
                shortage=max(0, required-available)
                s.add(ManufacturingMRPRequirement(plan_id=plan.id, component_product_id=line.component_product_id, gross_requirement=required, available_qty=available, planned_supply=shortage, status='Shortage' if shortage else 'Covered'))
            s.commit()
            return True, plan.plan_no

    def mrp_requirements(self, plan_id):
        with SessionLocal() as s:
            return s.query(ManufacturingMRPRequirement, Product).join(Product, Product.id==ManufacturingMRPRequirement.component_product_id).filter(ManufacturingMRPRequirement.plan_id==plan_id).all()

    def _stock_available(self, s, product_id, warehouse_id=None):
        q = s.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter_by(product_id=product_id)
        if warehouse_id: q = q.filter_by(warehouse_id=warehouse_id)
        inbound = q.filter(StockMovement.movement_type.in_(['OPENING','RECEIPT','TRANSFER_IN','RETURN'])).scalar() or 0
        q2 = s.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter_by(product_id=product_id)
        if warehouse_id: q2 = q2.filter_by(warehouse_id=warehouse_id)
        outbound = q2.filter(StockMovement.movement_type.in_(['ISSUE','TRANSFER_OUT'])).scalar() or 0
        return max(0, int(inbound) - int(outbound))

    def multi_level_mrp(self, product_id, demand_qty, warehouse_id=None, actor='system'):
        try: demand_qty = int(demand_qty)
        except: return False, 'تقاضا نامعتبر است.'
        if demand_qty <= 0: return False, 'تقاضا باید مثبت باشد.'
        with SessionLocal() as s:
            if not s.get(Product, product_id): return False, 'محصول معتبر نیست.'
            plan = ManufacturingMRPPlan(plan_no=f'MRP-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}', product_id=product_id, demand_qty=demand_qty, warehouse_id=warehouse_id, status='Calculated', created_by=actor)
            s.add(plan); s.flush()
            queue=[(product_id,demand_qty,1)]
            seen=set(); requirements=[]
            while queue:
                pid, qty, level = queue.pop(0)
                key=(pid,level)
                if key in seen: continue
                seen.add(key)
                bom=s.query(ManufacturingBOM).filter_by(product_id=pid,status='Active').order_by(ManufacturingBOM.id.desc()).first()
                if not bom: continue
                for line in s.query(ManufacturingBOMLine).filter_by(bom_id=bom.id).all():
                    required=int((line.quantity*qty*(100+line.scrap_pct))/100)
                    available=self._stock_available(s,line.component_product_id,warehouse_id)
                    shortage=max(0,required-available)
                    requirements.append((line.component_product_id,required,available,shortage,level))
                    if shortage:
                        queue.append((line.component_product_id,shortage,level+1))
            for pid, required, available, shortage, level in requirements:
                s.add(ManufacturingMRPRequirement(plan_id=plan.id, component_product_id=pid, gross_requirement=required, available_qty=available, planned_supply=shortage, status=('Shortage' if shortage else 'Covered')))
            for pid, required, available, shortage, level in requirements:
                if shortage:
                    po=ManufacturingPlannedOrder(order_no=f'PLO-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}-{pid}', product_id=pid, source_mrp_plan_id=plan.id, quantity=shortage, due_date=datetime.utcnow(), priority='High' if level>1 else 'Normal', shortage_qty=shortage, created_by=actor)
                    s.add(po)
            s.commit()
            return True, plan.plan_no

    def planned_orders(self, limit=200):
        with SessionLocal() as s:
            return s.query(ManufacturingPlannedOrder, Product).join(Product, Product.id==ManufacturingPlannedOrder.product_id).order_by(ManufacturingPlannedOrder.id.desc()).limit(limit).all()

    def convert_planned_order(self, planned_order_id, actor='system'):
        with SessionLocal() as s:
            po=s.get(ManufacturingPlannedOrder,planned_order_id)
            if not po: return False,'برنامه تامین معتبر نیست.'
            if po.status not in ('Planned','Approved'): return False,'این برنامه قابل تبدیل نیست.'
            bom=s.query(ManufacturingBOM).filter_by(product_id=po.product_id,status='Active').order_by(ManufacturingBOM.id.desc()).first()
            no=f'WO-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            wo=ManufacturingWorkOrder(order_no=no,product_id=po.product_id,bom_id=bom.id if bom else None,planned_qty=po.quantity,notes=f'Created from {po.order_no}',created_by=actor)
            s.add(wo); po.status='Converted'; s.commit(); return True,no

    def capacity_plan(self, work_order_id=None):
        with SessionLocal() as s:
            q=s.query(ManufacturingCapacityPlan,ManufacturingWorkOrder,ManufacturingWorkCenter).outerjoin(ManufacturingWorkOrder,ManufacturingWorkOrder.id==ManufacturingCapacityPlan.work_order_id).outerjoin(ManufacturingWorkCenter,ManufacturingWorkCenter.id==ManufacturingCapacityPlan.work_center_id)
            if work_order_id: q=q.filter(ManufacturingCapacityPlan.work_order_id==work_order_id)
            return q.order_by(ManufacturingCapacityPlan.id.desc()).limit(500).all()

    def schedule_work_order(self, work_order_id, actor='system'):
        with SessionLocal() as s:
            wo=s.get(ManufacturingWorkOrder,work_order_id)
            if not wo: return False,'سفارش تولید معتبر نیست.'
            routing=s.query(ManufacturingRouting).filter_by(product_id=wo.product_id,status='Active').order_by(ManufacturingRouting.id.desc()).first()
            if not routing: return False,'Routing فعال برای محصول وجود ندارد.'
            ops=s.query(ManufacturingRoutingOperation).filter_by(routing_id=routing.id,status='Active').order_by(ManufacturingRoutingOperation.sequence_no).all()
            if not ops: return False,'Routing فاقد عملیات است.'
            cursor=datetime.utcnow(); created=0
            for op in ops:
                wc=s.get(ManufacturingWorkCenter,op.work_center_id) if op.work_center_id else None
                required=int(op.setup_minutes + op.run_minutes*wo.planned_qty)
                available=int((wc.capacity_hours if wc else 8)*60)
                days=max(0, required-available)//max(1,available)+1
                finish=cursor
                from datetime import timedelta
                finish=cursor+timedelta(minutes=required)
                utilization=min(100,int(required/max(1,available)*100))
                s.add(ManufacturingCapacityPlan(work_order_id=wo.id,operation_id=op.id,work_center_id=op.work_center_id,planned_start=cursor,planned_finish=finish,required_minutes=required,available_minutes=available,utilization_pct=utilization,status='Over Capacity' if required>available else 'Planned',created_by=actor))
                cursor=finish; created+=1
            wo.planned_start=datetime.utcnow(); wo.planned_finish=cursor
            s.commit(); return True,f'{created} عملیات زمان‌بندی شد.'

    def create_wip_snapshot(self, work_order_id, actor='system'):
        with SessionLocal() as s:
            wo=s.get(ManufacturingWorkOrder,work_order_id)
            if not wo: return False,'سفارش تولید معتبر نیست.'
            material=s.query(func.coalesce(func.sum(ManufacturingMaterialIssue.quantity * 0),0)).filter_by(work_order_id=wo.id).scalar() or 0
            material=self._estimated_unit_cost(s,wo.id)*max(0,wo.produced_qty)
            conversion=s.query(func.coalesce(func.sum(ManufacturingProductionCost.amount),0)).filter_by(work_order_id=wo.id).scalar() or 0
            wip=max(0, int(material)+int(conversion)) if wo.status!='Completed' else 0
            snap=ManufacturingWIPSnapshot(work_order_id=wo.id,planned_qty=wo.planned_qty,produced_qty=wo.produced_qty,material_cost=int(material),conversion_cost=int(conversion),wip_value=int(wip),status='Closed' if wo.status=='Completed' else 'Open',created_by=actor)
            s.add(snap); s.commit(); return True,snap.id

    def wip_dashboard(self):
        with SessionLocal() as s:
            rows=s.query(ManufacturingWIPSnapshot).order_by(ManufacturingWIPSnapshot.id.desc()).all()
            return {'snapshots':len(rows),'wip_value':int(sum(x.wip_value for x in rows)),'open_wip':int(sum(x.wip_value for x in rows if x.status=='Open')),'completed_value':int(sum(x.wip_value for x in rows if x.status=='Closed'))}

    def dashboard(self):
        with SessionLocal() as s:
            total=s.query(ManufacturingWorkOrder).count()
            active=s.query(ManufacturingWorkOrder).filter(ManufacturingWorkOrder.status.in_(['Planned','In Progress'])).count()
            completed=s.query(ManufacturingWorkOrder).filter_by(status='Completed').count()
            planned=s.query(func.coalesce(func.sum(ManufacturingWorkOrder.planned_qty),0)).scalar() or 0
            produced=s.query(func.coalesce(func.sum(ManufacturingWorkOrder.produced_qty),0)).scalar() or 0
            costs=s.query(func.coalesce(func.sum(ManufacturingProductionCost.amount),0)).scalar() or 0
            return {'orders':int(total),'active':int(active),'completed':int(completed),'planned_qty':int(planned),'produced_qty':int(produced),'production_cost':int(costs),'completion_pct':round((produced/planned)*100,1) if planned else 0}

    # Phase 86 - Shop Floor Execution
    def execution_rows(self, limit=300):
        with SessionLocal() as s:
            q=s.query(ManufacturingOperationExecution, ManufacturingWorkOrder, ManufacturingRoutingOperation, ManufacturingWorkCenter).join(ManufacturingWorkOrder, ManufacturingWorkOrder.id==ManufacturingOperationExecution.work_order_id).join(ManufacturingRoutingOperation, ManufacturingRoutingOperation.id==ManufacturingOperationExecution.operation_id).outerjoin(ManufacturingWorkCenter, ManufacturingWorkCenter.id==ManufacturingOperationExecution.work_center_id)
            return q.order_by(ManufacturingOperationExecution.id.desc()).limit(limit).all()

    def create_operation_execution(self, work_order_id, operation_id, operator_name='', actor='system'):
        with SessionLocal() as s:
            wo=s.get(ManufacturingWorkOrder, work_order_id); op=s.get(ManufacturingRoutingOperation, operation_id)
            if not wo or not op: return False,'سفارش تولید یا عملیات معتبر نیست.'
            exists=s.query(ManufacturingOperationExecution).filter_by(work_order_id=wo.id, operation_id=op.id).first()
            if exists: return False,'اجرای این عملیات قبلاً ایجاد شده است.'
            e=ManufacturingOperationExecution(work_order_id=wo.id,operation_id=op.id,work_center_id=op.work_center_id,operator_name=operator_name.strip(),planned_qty=wo.planned_qty,created_by=actor)
            s.add(e); s.commit(); return True,e.id

    def start_operation(self, execution_id, actor='system'):
        with SessionLocal() as s:
            e=s.get(ManufacturingOperationExecution,execution_id)
            if not e: return False,'اجرای عملیات معتبر نیست.'
            if e.status not in ('Ready','Paused'): return False,'عملیات قابل شروع نیست.'
            e.status='Running'; e.started_at=e.started_at or datetime.utcnow(); s.commit(); return True,'عملیات شروع شد.'

    def finish_operation(self, execution_id, good_qty, scrap_qty=0, rework_qty=0, actor='system'):
        try: good_qty,scrap_qty,rework_qty=map(int,(good_qty,scrap_qty,rework_qty))
        except: return False,'مقادیر خروجی نامعتبر است.'
        if min(good_qty,scrap_qty,rework_qty)<0: return False,'مقادیر خروجی نمی‌توانند منفی باشند.'
        with SessionLocal() as s:
            e=s.get(ManufacturingOperationExecution,execution_id)
            if not e: return False,'اجرای عملیات معتبر نیست.'
            e.status='Completed'; e.good_qty=good_qty; e.scrap_qty=scrap_qty; e.rework_qty=rework_qty; e.finished_at=datetime.utcnow(); s.commit()
            return True,'عملیات با موفقیت تکمیل شد.'

    def add_time_entry(self, work_order_id, operation_id=None, work_center_id=None, operator_name='', time_type='Labor', minutes=0, rate=0, actor='system'):
        try: minutes,rate=int(minutes),int(rate)
        except: return False,'زمان یا نرخ نامعتبر است.'
        if minutes<=0 or rate<0: return False,'زمان باید مثبت و نرخ معتبر باشد.'
        with SessionLocal() as s:
            if not s.get(ManufacturingWorkOrder,work_order_id): return False,'سفارش تولید معتبر نیست.'
            amount=minutes*rate
            s.add(ManufacturingTimeEntry(work_order_id=work_order_id,operation_id=operation_id,work_center_id=work_center_id,operator_name=operator_name.strip(),time_type=time_type,minutes=minutes,rate=rate,amount=amount,created_by=actor)); s.commit(); return True,amount

    def add_downtime(self, work_center_id, minutes, reason='Other', work_order_id=None, actor='system'):
        try: minutes=int(minutes)
        except: return False,'مدت توقف نامعتبر است.'
        if minutes<=0: return False,'مدت توقف باید مثبت باشد.'
        with SessionLocal() as s:
            if not s.get(ManufacturingWorkCenter,work_center_id): return False,'Work Center معتبر نیست.'
            s.add(ManufacturingDowntime(work_center_id=work_center_id,work_order_id=work_order_id,reason=reason,minutes=minutes,created_by=actor)); s.commit(); return True,'توقف ثبت شد.'

    def shop_floor_dashboard(self):
        with SessionLocal() as s:
            executions=s.query(ManufacturingOperationExecution).all(); times=s.query(ManufacturingTimeEntry).all(); downs=s.query(ManufacturingDowntime).all()
            completed=sum(1 for x in executions if x.status=='Completed'); running=sum(1 for x in executions if x.status=='Running')
            good=sum(x.good_qty for x in executions); scrap=sum(x.scrap_qty for x in executions); rework=sum(x.rework_qty for x in executions)
            labor=sum(x.amount for x in times); downtime=sum(x.minutes for x in downs)
            return {'executions':len(executions),'running':running,'completed':completed,'good_qty':good,'scrap_qty':scrap,'rework_qty':rework,'time_cost':labor,'downtime_minutes':downtime,'quality_yield':round(good/max(1,good+scrap+rework)*100,1)}

    def create_operation_quality_inspection(self, execution_id, result='Pending', inspector='', notes='', actor='system'):
        with SessionLocal() as s:
            e=s.get(ManufacturingOperationExecution,execution_id)
            if not e: return False,'اجرای عملیات معتبر نیست.'
            no=f'QI-{datetime.utcnow().strftime("%Y%m%d%H%M%S%f")[:-3]}'
            s.add(QualityInspection(inspection_no=no,entity_type='ManufacturingOperation',entity_id=str(e.id),inspection_type='In-Process',result=result,inspector=inspector.strip(),notes=notes.strip())); s.commit(); return True,no
