from datetime import datetime
from sqlalchemy import func
from app.db.models import SessionLocal, ProductCategory, UnitOfMeasure, Product, Warehouse, StockMovement, StockReservation, StockCount, StockCountLine, InventoryBatch, InventorySerial, InventoryTrace, InventoryCostLayer, InventoryCostAllocation, AuditLog, CommercialDocument, CommercialLine, WarehouseLocation, InventoryLocationBalance, WarehouseTask, WarehousePack, WarehousePackLine, InventoryReplenishmentRule, WarehouseScanSession, WarehouseBarcodeScan, WarehouseWaveBatch

class InventoryService:
    def seed(self):
        with SessionLocal() as s:
            if not s.query(UnitOfMeasure).filter_by(code="PCS").first():
                s.add(UnitOfMeasure(code="PCS",name="عدد"))
            if not s.query(Warehouse).filter_by(code="MAIN").first():
                s.add(Warehouse(code="MAIN",name="انبار اصلی",location=""))
            if not s.query(ProductCategory).filter_by(code="GENERAL").first():
                s.add(ProductCategory(code="GENERAL",name="عمومی"))
            s.commit()

    def categories(self):
        with SessionLocal() as s: return s.query(ProductCategory).filter_by(is_active=True).order_by(ProductCategory.name).all()
    def units(self):
        with SessionLocal() as s: return s.query(UnitOfMeasure).order_by(UnitOfMeasure.name).all()
    def products(self):
        with SessionLocal() as s: return s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()
    def warehouses(self):
        with SessionLocal() as s: return s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all()

    def add_category(self, code, name):
        code,name=code.strip(),name.strip()
        if not code or not name: return False,"کد و نام گروه الزامی است."
        with SessionLocal() as s:
            if s.query(ProductCategory).filter_by(code=code).first(): return False,"کد گروه تکراری است."
            s.add(ProductCategory(code=code,name=name)); s.commit()
        return True,"گروه کالا ثبت شد."

    def add_unit(self, code, name):
        code,name=code.strip(),name.strip()
        if not code or not name: return False,"کد و نام واحد الزامی است."
        with SessionLocal() as s:
            if s.query(UnitOfMeasure).filter_by(code=code).first(): return False,"کد واحد تکراری است."
            s.add(UnitOfMeasure(code=code,name=name)); s.commit()
        return True,"واحد ثبت شد."

    def add_product(self, sku, name, category_id, unit_id, barcode="", sale_price=0, purchase_price=0, min_stock=0):
        sku,name=sku.strip(),name.strip()
        try: sale,purchase,minimum=int(sale_price),int(purchase_price),int(min_stock)
        except (TypeError,ValueError): return False,"مبالغ و حداقل موجودی باید عدد صحیح باشند."
        if not sku or not name or min(sale,purchase,minimum)<0: return False,"اطلاعات کالا معتبر نیست."
        with SessionLocal() as s:
            if s.query(Product).filter_by(sku=sku).first(): return False,"کد کالا تکراری است."
            if category_id and not s.get(ProductCategory,category_id): return False,"گروه کالا معتبر نیست."
            if unit_id and not s.get(UnitOfMeasure,unit_id): return False,"واحد کالا معتبر نیست."
            s.add(Product(sku=sku,name=name,category_id=category_id,unit_id=unit_id,barcode=barcode.strip(),
                          sale_price=sale,purchase_price=purchase,min_stock=minimum))
            s.add(AuditLog(actor="system",username="system",action="CREATE_PRODUCT",entity="Product",details=f"{sku} {name}"))
            s.commit()
        return True,"کالا ثبت شد."

    def add_warehouse(self, code, name, location=""):
        code,name=code.strip(),name.strip()
        if not code or not name: return False,"کد و نام انبار الزامی است."
        with SessionLocal() as s:
            if s.query(Warehouse).filter_by(code=code).first(): return False,"کد انبار تکراری است."
            s.add(Warehouse(code=code,name=name,location=location.strip())); s.commit()
        return True,"انبار ثبت شد."

    def balance(self, product_id, warehouse_id):
        with SessionLocal() as s:
            incoming=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
            outgoing=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
            return int(incoming or 0)-int(outgoing or 0)

    def stock_rows(self):
        rows=[]
        for p in self.products():
            for w in self.warehouses():
                qty=self.balance(p.id,w.id)
                rows.append((p,w,qty,"کمبود" if qty<p.min_stock else "عادی"))
        return rows

    def movements(self, limit=300):
        with SessionLocal() as s:
            return s.query(StockMovement).order_by(StockMovement.id.desc()).limit(limit).all()

    def move(self, product_id, warehouse_id, movement_type, quantity, unit_cost=0, reference="", notes="", actor="system"):
        try: quantity,cost=int(quantity),int(unit_cost or 0)
        except (TypeError,ValueError): return False,"تعداد و بهای واحد باید عدد صحیح باشند."
        if quantity<=0 or cost<0: return False,"تعداد باید مثبت و بها نامنفی باشد."
        if movement_type not in ("OPENING","RECEIPT","ISSUE","RETURN"): return False,"نوع گردش نامعتبر است."
        with SessionLocal() as s:
            p=s.get(Product,product_id); w=s.get(Warehouse,warehouse_id)
            if not p or not w or not p.is_active or not w.is_active: return False,"کالا یا انبار معتبر نیست."
            if movement_type=="ISSUE":
                incoming=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id,warehouse_id=w.id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
                outgoing=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id,warehouse_id=w.id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
                if int(incoming or 0)-int(outgoing or 0)<quantity: return False,"موجودی کافی نیست."
            s.add(StockMovement(product_id=p.id,warehouse_id=w.id,movement_type=movement_type,quantity=quantity,
                unit_cost=cost,reference=reference.strip(),notes=notes.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action=f"STOCK_{movement_type}",entity="StockMovement",
                           details=f"{p.sku} qty={quantity} warehouse={w.code} ref={reference}"))
            s.commit()
        return True,"گردش انبار ثبت شد."

    def transfer(self, product_id, source_id, destination_id, quantity, actor="system", reference=""):
        try: qty=int(quantity)
        except (TypeError,ValueError): return False,"تعداد باید عدد صحیح باشد."
        if qty<=0 or source_id==destination_id: return False,"تعداد مثبت و دو انبار متفاوت الزامی است."
        with SessionLocal() as s:
            p=s.get(Product,product_id); src=s.get(Warehouse,source_id); dst=s.get(Warehouse,destination_id)
            if not p or not src or not dst: return False,"اطلاعات انتقال معتبر نیست."
            inc=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id,warehouse_id=src.id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
            out=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id,warehouse_id=src.id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
            if int(inc or 0)-int(out or 0)<qty: return False,"موجودی انبار مبدأ کافی نیست."
            s.add_all([
                StockMovement(product_id=p.id,warehouse_id=src.id,movement_type="TRANSFER_OUT",quantity=qty,reference=reference,created_by=actor),
                StockMovement(product_id=p.id,warehouse_id=dst.id,movement_type="TRANSFER_IN",quantity=qty,reference=reference,created_by=actor)
            ])
            s.add(AuditLog(actor=actor,username=actor,action="STOCK_TRANSFER",entity="StockMovement",details=f"{p.sku} qty={qty} {src.code}->{dst.code}"))
            s.commit()
        return True,"انتقال بین انبارها ثبت شد."


    def reserved_quantity(self, product_id, warehouse_id):
        with SessionLocal() as s:
            value = s.query(func.coalesce(func.sum(StockReservation.quantity), 0)).filter_by(
                product_id=product_id, warehouse_id=warehouse_id, status="Active"
            ).scalar()
            return int(value or 0)

    def available_balance(self, product_id, warehouse_id):
        return max(0, self.balance(product_id, warehouse_id) - self.reserved_quantity(product_id, warehouse_id))

    def availability_rows(self):
        rows = []
        for p in self.products():
            for w in self.warehouses():
                on_hand = self.balance(p.id, w.id)
                reserved = self.reserved_quantity(p.id, w.id)
                available = max(0, on_hand - reserved)
                rows.append((p, w, on_hand, reserved, available, max(0, p.min_stock - available)))
        return rows

    def create_reservation(self, product_id, warehouse_id, quantity, actor="system", reference="", notes=""):
        try: qty = int(quantity)
        except (TypeError, ValueError): return False, "تعداد رزرو باید عدد صحیح باشد."
        if qty <= 0: return False, "تعداد رزرو باید مثبت باشد."
        with SessionLocal() as s:
            p, w = s.get(Product, product_id), s.get(Warehouse, warehouse_id)
            if not p or not w or not p.is_active or not w.is_active: return False, "کالا یا انبار معتبر نیست."
            incoming = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id, warehouse_id=w.id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
            outgoing = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id, warehouse_id=w.id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
            on_hand = int(incoming or 0) - int(outgoing or 0)
            reserved = int(s.query(func.coalesce(func.sum(StockReservation.quantity),0)).filter_by(product_id=p.id, warehouse_id=w.id, status="Active").scalar() or 0)
            if on_hand - reserved < qty: return False, "موجودی قابل رزرو کافی نیست."
            no = f"RSV-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            s.add(StockReservation(reservation_no=no, product_id=p.id, warehouse_id=w.id, quantity=qty, reference=reference.strip(), notes=notes.strip(), created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="STOCK_RESERVE", entity="StockReservation", details=f"{p.sku} qty={qty} warehouse={w.code} ref={reference}"))
            s.commit()
        return True, f"رزرو {no} ثبت شد."

    def reservations(self, limit=200):
        with SessionLocal() as s:
            return s.query(StockReservation).order_by(StockReservation.id.desc()).limit(limit).all()

    def release_reservation(self, reservation_id, actor="system"):
        with SessionLocal() as s:
            r = s.get(StockReservation, reservation_id)
            if not r or r.status != "Active": return False, "رزرو فعال پیدا نشد."
            r.status = "Released"; r.released_at = datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action="STOCK_RESERVATION_RELEASE", entity="StockReservation", details=r.reservation_no))
            s.commit()
        return True, "رزرو آزاد شد."

    def create_stock_count(self, warehouse_id, actor="system", notes=""):
        with SessionLocal() as s:
            w = s.get(Warehouse, warehouse_id)
            if not w or not w.is_active: return False, "انبار معتبر نیست."
            no = f"CNT-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            count = StockCount(count_no=no, warehouse_id=warehouse_id, created_by=actor, notes=notes.strip())
            s.add(count); s.flush()
            products = s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()
            for p in products:
                incoming = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id, warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
                outgoing = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=p.id, warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
                system_qty = int(incoming or 0) - int(outgoing or 0)
                s.add(StockCountLine(count_id=count.id, product_id=p.id, system_quantity=system_qty, counted_quantity=system_qty, variance=0))
            s.add(AuditLog(actor=actor, username=actor, action="STOCK_COUNT_CREATE", entity="StockCount", details=no))
            s.commit()
        return True, no

    def count_lines(self, count_id):
        with SessionLocal() as s:
            return s.query(StockCountLine, Product).join(Product, Product.id == StockCountLine.product_id).filter(StockCountLine.count_id == count_id).order_by(Product.sku).all()

    def update_count_line(self, line_id, counted_quantity, notes=""):
        try: qty = int(counted_quantity)
        except (TypeError, ValueError): return False, "مقدار شمارش باید عدد صحیح باشد."
        with SessionLocal() as s:
            line = s.get(StockCountLine, line_id)
            if not line: return False, "ردیف شمارش پیدا نشد."
            line.counted_quantity = qty; line.variance = qty - line.system_quantity; line.notes = notes.strip()
            s.commit()
        return True, "ردیف شمارش به‌روزرسانی شد."

    def finalize_stock_count(self, count_id, actor="system"):
        with SessionLocal() as s:
            count = s.get(StockCount, count_id)
            if not count or count.status == "Finalized": return False, "شمارش معتبر یا باز نیست."
            lines = s.query(StockCountLine).filter_by(count_id=count_id).all()
            for line in lines:
                if line.variance == 0: continue
                movement_type = "RECEIPT" if line.variance > 0 else "ISSUE"
                qty = abs(line.variance)
                s.add(StockMovement(product_id=line.product_id, warehouse_id=count.warehouse_id, movement_type=movement_type, quantity=qty, reference=count.count_no, notes="تعدیل ناشی از شمارش انبار", created_by=actor))
            count.status = "Finalized"; count.finalized_at = datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action="STOCK_COUNT_FINALIZE", entity="StockCount", details=count.count_no))
            s.commit()
        return True, "شمارش انبار نهایی و مغایرت‌ها اعمال شد."

    def reorder_rows(self):
        return [(p,w,available,max(0,p.min_stock-available)) for p,w,on_hand,reserved,available,_ in self.availability_rows() if available < p.min_stock]

    # Phase 60 — product traceability: batch/lot and serial tracking.
    def create_batch(self, product_id, warehouse_id, lot_no, quantity, expiry_date="", actor="system", reference="", notes=""):
        try: qty = int(quantity)
        except (TypeError, ValueError): return False, "تعداد بچ باید عدد صحیح باشد."
        lot_no = (lot_no or "").strip()
        if qty <= 0 or not lot_no: return False, "شماره بچ و تعداد مثبت الزامی است."
        expiry = None
        if expiry_date and str(expiry_date).strip():
            try: expiry = datetime.strptime(str(expiry_date).strip(), "%Y-%m-%d")
            except ValueError: return False, "تاریخ انقضا باید با فرمت YYYY-MM-DD باشد."
        with SessionLocal() as s:
            p, w = s.get(Product, product_id), s.get(Warehouse, warehouse_id)
            if not p or not w or not p.is_active or not w.is_active: return False, "کالا یا انبار معتبر نیست."
            if s.query(InventoryBatch).filter_by(product_id=product_id, warehouse_id=warehouse_id, lot_no=lot_no, status="Active").first():
                return False, "این بچ فعال قبلاً ثبت شده است."
            incoming = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
            outgoing = s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
            if int(incoming or 0) - int(outgoing or 0) < qty: return False, "موجودی فیزیکی برای ثبت این بچ کافی نیست."
            b = InventoryBatch(product_id=product_id, warehouse_id=warehouse_id, lot_no=lot_no, expiry_date=expiry, received_quantity=qty, current_quantity=qty, reference=reference.strip(), notes=notes.strip(), created_by=actor)
            s.add(b); s.flush()
            s.add(InventoryTrace(product_id=product_id, warehouse_id=warehouse_id, batch_id=b.id, movement_type="BATCH_RECEIVE", quantity=qty, reference=reference.strip(), notes=notes.strip(), created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="BATCH_CREATE", entity="InventoryBatch", details=f"{p.sku} lot={lot_no} qty={qty}"))
            s.commit()
            return True, f"بچ {lot_no} ثبت شد."

    def batches(self, product_id=None, warehouse_id=None, include_empty=False):
        with SessionLocal() as s:
            q=s.query(InventoryBatch, Product, Warehouse).join(Product, Product.id==InventoryBatch.product_id).join(Warehouse, Warehouse.id==InventoryBatch.warehouse_id)
            if product_id: q=q.filter(InventoryBatch.product_id==product_id)
            if warehouse_id: q=q.filter(InventoryBatch.warehouse_id==warehouse_id)
            if not include_empty: q=q.filter(InventoryBatch.current_quantity>0)
            return q.order_by(InventoryBatch.expiry_date.asc().nullslast(), InventoryBatch.id.desc()).all()

    def issue_batch(self, batch_id, quantity, actor="system", reference="", notes=""):
        try: qty=int(quantity)
        except (TypeError, ValueError): return False, "تعداد خروجی باید عدد صحیح باشد."
        if qty<=0: return False, "تعداد خروجی باید مثبت باشد."
        with SessionLocal() as s:
            b=s.get(InventoryBatch,batch_id)
            if not b or b.status!="Active": return False, "بچ فعال پیدا نشد."
            if b.current_quantity<qty: return False, "موجودی بچ کافی نیست."
            s.add(StockMovement(product_id=b.product_id, warehouse_id=b.warehouse_id, movement_type="ISSUE", quantity=qty, reference=reference.strip(), notes=f"خروج از Batch {b.lot_no}: {notes.strip()}", created_by=actor))
            b.current_quantity-=qty
            if b.current_quantity==0: b.status="Depleted"
            s.add(InventoryTrace(product_id=b.product_id,warehouse_id=b.warehouse_id,batch_id=b.id,movement_type="BATCH_ISSUE",quantity=qty,reference=reference.strip(),notes=notes.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="BATCH_ISSUE",entity="InventoryBatch",details=f"batch={b.lot_no} qty={qty}"))
            s.commit()
        return True,"خروج از بچ ثبت شد."

    def expiring_batches(self, days=30):
        from datetime import timedelta
        cutoff=datetime.utcnow()+timedelta(days=max(0,int(days)))
        with SessionLocal() as s:
            return s.query(InventoryBatch,Product,Warehouse).join(Product,Product.id==InventoryBatch.product_id).join(Warehouse,Warehouse.id==InventoryBatch.warehouse_id).filter(InventoryBatch.status=="Active",InventoryBatch.current_quantity>0,InventoryBatch.expiry_date!=None,InventoryBatch.expiry_date<=cutoff).order_by(InventoryBatch.expiry_date.asc()).all()

    def register_serial(self, product_id, warehouse_id, serial_no, actor="system", reference="", notes=""):
        serial_no=(serial_no or "").strip()
        if not serial_no: return False,"شماره سریال الزامی است."
        with SessionLocal() as s:
            p,w=s.get(Product,product_id),s.get(Warehouse,warehouse_id)
            if not p or not w: return False,"کالا یا انبار معتبر نیست."
            if s.query(InventorySerial).filter_by(serial_no=serial_no).first(): return False,"این سریال قبلاً ثبت شده است."
            incoming=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
            outgoing=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product_id,warehouse_id=warehouse_id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
            if int(incoming or 0)-int(outgoing or 0) <= 0: return False,"موجودی فیزیکی برای ثبت سریال کافی نیست."
            serial=InventorySerial(product_id=product_id,warehouse_id=warehouse_id,serial_no=serial_no,reference=reference.strip(),notes=notes.strip(),created_by=actor)
            s.add(serial); s.flush()
            s.add(InventoryTrace(product_id=product_id,warehouse_id=warehouse_id,serial_id=serial.id,movement_type="SERIAL_RECEIVE",quantity=1,reference=reference.strip(),notes=notes.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="SERIAL_REGISTER",entity="InventorySerial",details=f"{p.sku} serial={serial_no}"))
            s.commit()
        return True,"سریال ثبت شد."

    def issue_serial(self, serial_no, actor="system", reference="", notes=""):
        serial_no=(serial_no or "").strip()
        with SessionLocal() as s:
            serial=s.query(InventorySerial).filter_by(serial_no=serial_no).first()
            if not serial or serial.status!="InStock": return False,"سریال موجود و قابل خروج نیست."
            if not serial.warehouse_id: return False,"انبار سریال مشخص نیست."
            s.add(StockMovement(product_id=serial.product_id, warehouse_id=serial.warehouse_id, movement_type="ISSUE", quantity=1, reference=reference.strip(), notes=f"خروج Serial {serial.serial_no}: {notes.strip()}", created_by=actor))
            serial.status="Issued"; serial.issued_at=datetime.utcnow()
            s.add(InventoryTrace(product_id=serial.product_id,warehouse_id=serial.warehouse_id,serial_id=serial.id,movement_type="SERIAL_ISSUE",quantity=1,reference=reference.strip(),notes=notes.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="SERIAL_ISSUE",entity="InventorySerial",details=serial_no))
            s.commit()
        return True,"خروج سریال ثبت شد."

    def serials(self, product_id=None, warehouse_id=None, status=None):
        with SessionLocal() as s:
            q=s.query(InventorySerial,Product,Warehouse).join(Product,Product.id==InventorySerial.product_id).outerjoin(Warehouse,Warehouse.id==InventorySerial.warehouse_id)
            if product_id: q=q.filter(InventorySerial.product_id==product_id)
            if warehouse_id: q=q.filter(InventorySerial.warehouse_id==warehouse_id)
            if status: q=q.filter(InventorySerial.status==status)
            return q.order_by(InventorySerial.id.desc()).all()

    def trace_history(self, product_id=None, batch_id=None, serial_id=None, limit=300):
        with SessionLocal() as s:
            q=s.query(InventoryTrace,Product,Warehouse).join(Product,Product.id==InventoryTrace.product_id).outerjoin(Warehouse,Warehouse.id==InventoryTrace.warehouse_id)
            if product_id: q=q.filter(InventoryTrace.product_id==product_id)
            if batch_id: q=q.filter(InventoryTrace.batch_id==batch_id)
            if serial_id: q=q.filter(InventoryTrace.serial_id==serial_id)
            return q.order_by(InventoryTrace.id.desc()).limit(limit).all()



    # Phase 61 — advanced inventory costing and valuation.
    COSTING_METHODS = ("FIFO", "LIFO", "Weighted Average")

    def costing_methods(self):
        return list(self.COSTING_METHODS)

    def _cost_events(self):
        """Replay inventory movements and calculate actual cost of every issue.
        Existing movements are never changed. Zero-cost receipts fall back to the
        product purchase price so legacy data can still be valued.
        """
        with SessionLocal() as s:
            movements = s.query(StockMovement, Product, Warehouse).join(Product, Product.id == StockMovement.product_id).join(Warehouse, Warehouse.id == StockMovement.warehouse_id).order_by(StockMovement.id.asc()).all()
            return [(m, p, w) for m, p, w in movements]

    def _replay_costing(self, method="FIFO"):
        method = method if method in self.COSTING_METHODS else "FIFO"
        layers = {}  # (product, warehouse) -> [{movement_id, qty, cost}]
        issue_costs = {}
        transfer_costs = {}
        for m, p, w in self._cost_events():
            key = (m.product_id, m.warehouse_id)
            layers.setdefault(key, [])
            if m.movement_type in ("OPENING", "RECEIPT", "RETURN", "TRANSFER_IN"):
                cost = int(m.unit_cost or 0)
                if cost <= 0:
                    # Transfer-in may inherit the exact cost recorded for its paired transfer-out.
                    cost = int(transfer_costs.get(m.reference, 0) or p.purchase_price or 0)
                layers[key].append({"movement_id": m.id, "qty": int(m.quantity), "cost": cost})
                if m.movement_type == "TRANSFER_IN":
                    transfer_costs[m.reference] = cost
                continue
            if m.movement_type not in ("ISSUE", "TRANSFER_OUT"):
                continue
            qty = int(m.quantity)
            remaining = qty
            allocations = []
            available = layers[key]
            while remaining > 0 and available:
                if method == "LIFO":
                    idx = len(available) - 1
                else:
                    idx = 0
                if method == "Weighted Average":
                    total_qty = sum(max(0, x["qty"]) for x in available)
                    avg = (sum(max(0, x["qty"]) * max(0, x["cost"]) for x in available) / total_qty) if total_qty else 0
                    take = remaining
                    # Weighted average consumes proportionally from all existing stock.
                    left = take
                    for x in available:
                        if left <= 0: break
                        take_x = min(x["qty"], left)
                        if take_x:
                            allocations.append((x["movement_id"], take_x, int(round(avg))))
                            x["qty"] -= take_x; left -= take_x
                    remaining = left
                else:
                    layer = available[idx]
                    take = min(layer["qty"], remaining)
                    allocations.append((layer["movement_id"], take, layer["cost"]))
                    layer["qty"] -= take
                    remaining -= take
                available[:] = [x for x in available if x["qty"] > 0]
            if remaining > 0:
                fallback = int(m.unit_cost or p.purchase_price or 0)
                allocations.append((None, remaining, fallback))
                remaining = 0
            total = sum(q * c for _, q, c in allocations)
            issue_costs[m.id] = {"quantity": qty, "cost": total, "unit_cost": int(round(total / qty)) if qty else 0, "allocations": allocations, "movement": m, "product": p, "warehouse": w}
            if m.movement_type == "TRANSFER_OUT":
                transfer_costs[m.reference] = int(round(total / qty)) if qty else 0
        return issue_costs, layers

    def inventory_valuation(self, method="FIFO", product_id=None, warehouse_id=None):
        issue_costs, layers = self._replay_costing(method)
        rows = []
        with SessionLocal() as s:
            products = s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()
            warehouses = s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all()
            for p in products:
                if product_id and p.id != product_id: continue
                for w in warehouses:
                    if warehouse_id and w.id != warehouse_id: continue
                    key = (p.id, w.id)
                    qty = sum(x["qty"] for x in layers.get(key, []))
                    value = sum(x["qty"] * x["cost"] for x in layers.get(key, []))
                    unit = int(round(value / qty)) if qty else 0
                    rows.append((p, w, qty, unit, value))
        return rows

    def cogs_report(self, method="FIFO"):
        issue_costs, _ = self._replay_costing(method)
        excluded = ("PRETURN-", "PCANCEL-")
        return [v for v in issue_costs.values()
                if v["movement"].movement_type == "ISSUE"
                and not str(v["movement"].reference or "").startswith(excluded)]

    def sales_cogs(self, method="FIFO"):
        issue_costs, _ = self._replay_costing(method)
        with SessionLocal() as s:
            refs = {x.document_no for x in s.query(CommercialDocument).filter_by(document_type="SalesInvoice").all()}
        return [v for v in issue_costs.values() if v["movement"].movement_type == "ISSUE" and v["movement"].reference in refs]

    def gross_margin_report(self, method="FIFO"):
        issue_costs, _ = self._replay_costing(method)
        with SessionLocal() as s:
            docs = s.query(CommercialDocument).filter(CommercialDocument.document_type == "SalesInvoice").order_by(CommercialDocument.id.desc()).all()
            rows = []
            for doc in docs:
                lines = s.query(CommercialLine).filter_by(document_id=doc.id).all()
                revenue = sum(int(x.line_total or (x.quantity * x.unit_price)) for x in lines if x.product_id)
                cogs = 0
                for mcost in issue_costs.values():
                    m = mcost["movement"]
                    if m.reference == doc.document_no:
                        cogs += mcost["cost"]
                margin = revenue - cogs
                rows.append((doc, revenue, cogs, margin))
            return rows

    def costing_snapshot(self, method="FIFO"):
        valuation = self.inventory_valuation(method)
        cogs = self.cogs_report(method)
        sales_cogs = self.sales_cogs(method)
        return {
            "method": method if method in self.COSTING_METHODS else "FIFO",
            "inventory_value": sum(r[4] for r in valuation),
            "inventory_units": sum(r[2] for r in valuation),
            "cogs": sum(r["cost"] for r in cogs),
            "sales_cogs": sum(r["cost"] for r in sales_cogs),
            "valued_rows": len(valuation),
        }


    # Phase 89 — Enterprise warehouse execution.
    def warehouse_locations(self, warehouse_id=None):
        with SessionLocal() as s:
            q=s.query(WarehouseLocation, Warehouse).join(Warehouse, Warehouse.id==WarehouseLocation.warehouse_id)
            if warehouse_id: q=q.filter(WarehouseLocation.warehouse_id==warehouse_id)
            return q.order_by(Warehouse.code, WarehouseLocation.code).all()

    def add_location(self, warehouse_id, code, name, location_type="Storage", capacity_qty=0, actor="system"):
        code=(code or "").strip(); name=(name or "").strip()
        if not code or not name: return False, "کد و نام موقعیت الزامی است."
        try: cap=int(capacity_qty or 0)
        except ValueError: return False, "ظرفیت باید عدد صحیح باشد."
        with SessionLocal() as s:
            if not s.get(Warehouse, warehouse_id): return False, "انبار معتبر نیست."
            if s.query(WarehouseLocation).filter_by(warehouse_id=warehouse_id, code=code).first(): return False, "این موقعیت قبلاً ثبت شده است."
            s.add(WarehouseLocation(warehouse_id=warehouse_id, code=code, name=name, location_type=location_type, capacity_qty=max(0,cap)))
            s.add(AuditLog(actor=actor, username=actor, action="WAREHOUSE_LOCATION_CREATE", entity="WarehouseLocation", details=f"{code} {name}"))
            s.commit(); return True, "موقعیت انبار ثبت شد."

    def location_balances(self, warehouse_id=None, product_id=None):
        with SessionLocal() as s:
            q=s.query(InventoryLocationBalance, Product, WarehouseLocation, Warehouse).join(Product, Product.id==InventoryLocationBalance.product_id).join(WarehouseLocation, WarehouseLocation.id==InventoryLocationBalance.location_id).join(Warehouse, Warehouse.id==WarehouseLocation.warehouse_id)
            if warehouse_id: q=q.filter(WarehouseLocation.warehouse_id==warehouse_id)
            if product_id: q=q.filter(InventoryLocationBalance.product_id==product_id)
            return q.order_by(Warehouse.code, WarehouseLocation.code, Product.sku).all()

    def putaway(self, product_id, warehouse_id, location_id, quantity, actor="system", reference="", notes=""):
        try: qty=int(quantity)
        except ValueError: return False, "تعداد نامعتبر است."
        if qty<=0: return False, "تعداد باید مثبت باشد."
        with SessionLocal() as s:
            loc=s.get(WarehouseLocation, location_id); p=s.get(Product, product_id)
            if not loc or loc.warehouse_id!=warehouse_id or not p: return False, "کالا یا موقعیت معتبر نیست."
            bal=s.query(InventoryLocationBalance).filter_by(product_id=product_id, location_id=location_id).first()
            current=bal.quantity if bal else 0
            if loc.capacity_qty and current+qty>loc.capacity_qty: return False, "ظرفیت موقعیت کافی نیست."
            if not bal:
                bal=InventoryLocationBalance(product_id=product_id, location_id=location_id, quantity=0); s.add(bal)
            bal.quantity += qty; bal.updated_at=datetime.utcnow()
            s.add(InventoryTrace(product_id=product_id, warehouse_id=warehouse_id, movement_type="PUTAWAY", quantity=qty, reference=reference, notes=notes, created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="WAREHOUSE_PUTAWAY", entity="InventoryLocationBalance", details=f"{p.sku} +{qty} @ {loc.code}"))
            s.commit(); return True, "Putaway ثبت شد."

    def create_warehouse_task(self, warehouse_id, task_type, product_id, quantity, source_location_id=None, target_location_id=None, priority="Normal", reference="", actor="system"):
        try: qty=int(quantity)
        except ValueError: return False, "تعداد نامعتبر است."
        if qty<=0: return False, "تعداد باید مثبت باشد."
        with SessionLocal() as s:
            task_no=f"WT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{int(datetime.utcnow().timestamp())%10000}"
            t=WarehouseTask(task_no=task_no, warehouse_id=warehouse_id, task_type=task_type, product_id=product_id, quantity=qty, source_location_id=source_location_id, target_location_id=target_location_id, priority=priority, reference=reference, created_by=actor)
            s.add(t); s.add(AuditLog(actor=actor, username=actor, action="WAREHOUSE_TASK_CREATE", entity="WarehouseTask", details=f"{task_no} {task_type}")); s.commit(); return True, task_no

    def warehouse_tasks(self, warehouse_id=None, status=None):
        with SessionLocal() as s:
            q=s.query(WarehouseTask, Product, Warehouse).outerjoin(Product, Product.id==WarehouseTask.product_id).join(Warehouse, Warehouse.id==WarehouseTask.warehouse_id)
            if warehouse_id: q=q.filter(WarehouseTask.warehouse_id==warehouse_id)
            if status: q=q.filter(WarehouseTask.status==status)
            return q.order_by(WarehouseTask.priority.desc(), WarehouseTask.id.desc()).all()

    def complete_warehouse_task(self, task_id, actor="system"):
        with SessionLocal() as s:
            t=s.get(WarehouseTask, task_id)
            if not t or t.status=="Completed": return False, "وظیفه معتبر یا باز نیست."
            t.status="Completed"; t.completed_at=datetime.utcnow()
            s.add(AuditLog(actor=actor, username=actor, action="WAREHOUSE_TASK_COMPLETE", entity="WarehouseTask", details=t.task_no)); s.commit(); return True, "وظیفه تکمیل شد."

    def create_pack(self, warehouse_id, product_id, quantity, package_type="Box", reference="", actor="system"):
        try: qty=int(quantity)
        except ValueError: return False, "تعداد نامعتبر است."
        if qty<=0: return False, "تعداد باید مثبت باشد."
        with SessionLocal() as s:
            no=f"PK-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{int(datetime.utcnow().timestamp())%10000}"
            pack=WarehousePack(pack_no=no, warehouse_id=warehouse_id, package_type=package_type, reference=reference, created_by=actor); s.add(pack); s.flush()
            s.add(WarehousePackLine(pack_id=pack.id, product_id=product_id, quantity=qty, barcode=(s.get(Product,product_id).barcode if s.get(Product,product_id) else "")))
            s.add(AuditLog(actor=actor, username=actor, action="WAREHOUSE_PACK_CREATE", entity="WarehousePack", details=no)); s.commit(); return True, no

    def replenishment_rules(self, warehouse_id=None):
        with SessionLocal() as s:
            q=s.query(InventoryReplenishmentRule, Product, Warehouse).join(Product, Product.id==InventoryReplenishmentRule.product_id).join(Warehouse, Warehouse.id==InventoryReplenishmentRule.warehouse_id)
            if warehouse_id: q=q.filter(InventoryReplenishmentRule.warehouse_id==warehouse_id)
            return q.order_by(Product.sku).all()

    def set_replenishment_rule(self, product_id, warehouse_id, min_qty, max_qty, reorder_qty, lead_time_days=0):
        try: vals=[int(x) for x in (min_qty,max_qty,reorder_qty,lead_time_days)]
        except ValueError: return False, "مقادیر باید عددی باشند."
        mn,mx,ro,lt=vals
        if mn<0 or mx<mn or ro<=0: return False, "مقادیر حداقل/حداکثر/سفارش مجدد نامعتبر است."
        with SessionLocal() as s:
            r=s.query(InventoryReplenishmentRule).filter_by(product_id=product_id, warehouse_id=warehouse_id).first()
            if not r: r=InventoryReplenishmentRule(product_id=product_id, warehouse_id=warehouse_id); s.add(r)
            r.min_qty=mn; r.max_qty=mx; r.reorder_qty=ro; r.lead_time_days=max(0,lt); r.is_active=True; s.commit(); return True, "قانون تأمین مجدد ذخیره شد."

    # Phase 90 — Barcode, scanner workflow, FIFO/FEFO and wave batching.
    def start_scan_session(self, warehouse_id, operator="system", device="Desktop Scanner"):
        with SessionLocal() as s:
            w=s.get(Warehouse, warehouse_id)
            if not w or not w.is_active: return False, "انبار معتبر نیست."
            no=f"SCAN-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            s.add(WarehouseScanSession(session_no=no, warehouse_id=warehouse_id, operator=(operator or "").strip(), device=(device or "Desktop Scanner").strip()))
            s.commit(); return True, no

    def end_scan_session(self, session_id, actor="system"):
        with SessionLocal() as s:
            x=s.get(WarehouseScanSession, session_id)
            if not x or x.status!="Open": return False, "جلسه اسکن باز پیدا نشد."
            x.status="Closed"; x.ended_at=datetime.utcnow(); s.commit(); return True, "جلسه اسکن بسته شد."

    def scan_sessions(self, warehouse_id=None, status=None):
        with SessionLocal() as s:
            q=s.query(WarehouseScanSession, Warehouse).join(Warehouse, Warehouse.id==WarehouseScanSession.warehouse_id)
            if warehouse_id: q=q.filter(WarehouseScanSession.warehouse_id==warehouse_id)
            if status: q=q.filter(WarehouseScanSession.status==status)
            return q.order_by(WarehouseScanSession.id.desc()).limit(100).all()

    def barcode_lookup(self, barcode, warehouse_id=None):
        code=(barcode or "").strip()
        if not code: return None
        with SessionLocal() as s:
            q=s.query(Product).filter((Product.barcode==code) | (Product.sku==code))
            p=q.first()
            if not p: return None
            rows=[]
            q2=s.query(WarehouseLocation, InventoryLocationBalance).join(InventoryLocationBalance, InventoryLocationBalance.location_id==WarehouseLocation.id).filter(InventoryLocationBalance.product_id==p.id, InventoryLocationBalance.quantity>0)
            if warehouse_id: q2=q2.filter(WarehouseLocation.warehouse_id==warehouse_id)
            for loc,bal in q2.order_by(WarehouseLocation.code): rows.append((loc,bal.quantity))
            return p, rows

    def record_barcode_scan(self, session_id, barcode, action="LOOKUP", quantity=1, location_id=None, reference="", actor="system"):
        code=(barcode or "").strip(); action=(action or "LOOKUP").upper()
        try: qty=int(quantity or 1)
        except (TypeError,ValueError): return False, "تعداد نامعتبر است."
        if qty<=0: return False, "تعداد باید مثبت باشد."
        with SessionLocal() as s:
            sess=s.get(WarehouseScanSession, session_id)
            if not sess or sess.status!="Open": return False, "جلسه اسکن باز معتبر نیست."
            p=s.query(Product).filter((Product.barcode==code) | (Product.sku==code)).first()
            if not p:
                s.add(WarehouseBarcodeScan(session_id=session_id, warehouse_id=sess.warehouse_id, barcode=code, action=action, quantity=qty, status="Rejected", message="کالا با این بارکد پیدا نشد.", reference=reference, created_by=actor)); s.commit(); return False, "کالا با این بارکد پیدا نشد."
            loc=None
            if location_id:
                loc=s.get(WarehouseLocation, location_id)
                if not loc or loc.warehouse_id!=sess.warehouse_id: return False, "موقعیت متعلق به این انبار نیست."
            msg="اسکن ثبت شد."
            if action=="LOOKUP":
                pass
            elif action=="PUTAWAY":
                if not loc: return False, "برای Putaway موقعیت را مشخص کنید."
                bal=s.query(InventoryLocationBalance).filter_by(product_id=p.id, location_id=loc.id).first()
                current=bal.quantity if bal else 0
                if loc.capacity_qty and current+qty>loc.capacity_qty: return False, "ظرفیت موقعیت کافی نیست."
                if not bal: bal=InventoryLocationBalance(product_id=p.id, location_id=loc.id, quantity=0); s.add(bal)
                bal.quantity += qty; bal.updated_at=datetime.utcnow(); msg=f"Putaway: {p.sku} +{qty} @ {loc.code}"
            elif action=="PICK":
                if not loc: return False, "برای Picking موقعیت را مشخص کنید."
                bal=s.query(InventoryLocationBalance).filter_by(product_id=p.id, location_id=loc.id).first()
                if not bal or bal.quantity<qty: return False, "موجودی موقعیت کافی نیست."
                bal.quantity-=qty; bal.updated_at=datetime.utcnow(); msg=f"Pick: {p.sku} -{qty} @ {loc.code}"
            elif action in ("PACK","COUNT"):
                msg=f"{action}: {p.sku} x{qty}"
            else:
                return False, "عملیات اسکن پشتیبانی نمی‌شود."
            s.add(WarehouseBarcodeScan(session_id=session_id, warehouse_id=sess.warehouse_id, product_id=p.id, location_id=loc.id if loc else None, barcode=code, action=action, quantity=qty, status="Accepted", message=msg, reference=reference, created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action=f"BARCODE_{action}", entity="WarehouseBarcodeScan", details=msg)); s.commit(); return True, msg

    def recent_barcode_scans(self, warehouse_id=None, limit=100):
        with SessionLocal() as s:
            q=s.query(WarehouseBarcodeScan, Product, WarehouseLocation).outerjoin(Product, Product.id==WarehouseBarcodeScan.product_id).outerjoin(WarehouseLocation, WarehouseLocation.id==WarehouseBarcodeScan.location_id)
            if warehouse_id: q=q.filter(WarehouseBarcodeScan.warehouse_id==warehouse_id)
            return q.order_by(WarehouseBarcodeScan.id.desc()).limit(limit).all()

    def fifo_fefo_pick_plan(self, product_id, warehouse_id, quantity, strategy="FEFO"):
        try: qty=int(quantity)
        except (TypeError,ValueError): return [], "تعداد نامعتبر است."
        if qty<=0: return [], "تعداد باید مثبت باشد."
        strategy=(strategy or "FEFO").upper()
        with SessionLocal() as s:
            p=s.get(Product, product_id); w=s.get(Warehouse, warehouse_id)
            if not p or not w: return [], "کالا یا انبار معتبر نیست."
            q=s.query(InventoryBatch).filter_by(product_id=product_id, warehouse_id=warehouse_id, status="Active").filter(InventoryBatch.current_quantity>0)
            if strategy=="FEFO": q=q.order_by(InventoryBatch.expiry_date.asc().nullslast(), InventoryBatch.created_at.asc())
            else: q=q.order_by(InventoryBatch.created_at.asc(), InventoryBatch.id.asc())
            remain=qty; plan=[]
            for b in q.all():
                take=min(remain,int(b.current_quantity or 0));
                if take>0: plan.append({"batch_id":b.id,"lot_no":b.lot_no,"quantity":take,"expiry_date":b.expiry_date}); remain-=take
                if remain<=0: break
            return plan, ("کافی نیست" if remain>0 else "OK")

    def create_wave_batch(self, warehouse_id, strategy="FEFO", priority="Normal", actor="system"):
        with SessionLocal() as s:
            w=s.get(Warehouse, warehouse_id)
            if not w: return False, "انبار معتبر نیست."
            tasks=s.query(WarehouseTask).filter_by(warehouse_id=warehouse_id, status="Open", task_type="PICK").order_by(WarehouseTask.priority.desc(), WarehouseTask.id.asc()).all()
            if not tasks: return False, "وظیفه PICK باز وجود ندارد."
            no=f"WB-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"
            batch=WarehouseWaveBatch(batch_no=no, warehouse_id=warehouse_id, strategy=(strategy or "FEFO").upper(), status="Released", task_count=len(tasks), total_quantity=sum(int(t.quantity or 0) for t in tasks), created_by=actor)
            s.add(batch)
            for t in tasks: t.status="In Progress"
            s.add(AuditLog(actor=actor, username=actor, action="WAREHOUSE_WAVE_BATCH_CREATE", entity="WarehouseWaveBatch", details=f"{no} tasks={len(tasks)} strategy={strategy}")); s.commit(); return True, no

    def warehouse_automation_dashboard(self, warehouse_id=None):
        with SessionLocal() as s:
            q=s.query(WarehouseBarcodeScan)
            waves=s.query(WarehouseWaveBatch)
            tasks=s.query(WarehouseTask).filter(WarehouseTask.task_type=="PICK")
            if warehouse_id: q=q.filter(WarehouseBarcodeScan.warehouse_id==warehouse_id); waves=waves.filter(WarehouseWaveBatch.warehouse_id==warehouse_id); tasks=tasks.filter(WarehouseTask.warehouse_id==warehouse_id)
            return {"scans":q.count(),"accepted_scans":q.filter(WarehouseBarcodeScan.status=="Accepted").count(),"waves":waves.count(),"released_waves":waves.filter(WarehouseWaveBatch.status=="Released").count(),"open_pick_tasks":tasks.filter(WarehouseTask.status.in_(["Open","In Progress"])).count()}

    def warehouse_dashboard(self, warehouse_id=None):
        with SessionLocal() as s:
            warehouses=s.query(Warehouse).filter_by(is_active=True).all()
            if warehouse_id: warehouses=[w for w in warehouses if w.id==warehouse_id]
            open_tasks=s.query(WarehouseTask).filter(WarehouseTask.status.in_(["Open","In Progress"])); packs=s.query(WarehousePack)
            if warehouse_id: open_tasks=open_tasks.filter(WarehouseTask.warehouse_id==warehouse_id); packs=packs.filter(WarehousePack.warehouse_id==warehouse_id)
            return {"warehouses":len(warehouses),"locations":s.query(WarehouseLocation).filter(WarehouseLocation.is_active==True).filter(WarehouseLocation.warehouse_id.in_([w.id for w in warehouses]) if warehouses else False).count(),"open_tasks":open_tasks.count(),"packs":packs.count(),"stock_lines":s.query(InventoryLocationBalance).join(WarehouseLocation, WarehouseLocation.id==InventoryLocationBalance.location_id).filter(WarehouseLocation.warehouse_id.in_([w.id for w in warehouses]) if warehouses else False).count()}
