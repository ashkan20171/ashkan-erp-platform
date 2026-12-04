from datetime import datetime, timedelta
from app.services.fiscal_period_service import FiscalPeriodService
from sqlalchemy import func
from app.db.models import (SessionLocal, BusinessPartner, CommercialDocument, CommercialLine, CommercialPayment,
    CommercialStockPosting, Product, Warehouse, StockMovement, AuditLog, FinanceAccount, JournalEntry, JournalLine)

class CommerceService:
    def _account(self, session, code):
        account = session.query(FinanceAccount).filter_by(code=code, is_active=True).first()
        if not account:
            raise ValueError(f"حساب مالی با کد {code} تعریف نشده است.")
        return account

    def _post_journal(self, session, source_type, source_id, description, actor, lines):
        FiscalPeriodService().ensure_date_open(datetime.utcnow(), session=session)
        existing = session.query(JournalEntry).filter_by(source_type=source_type, source_id=source_id).first()
        if existing:
            return existing
        normalized = [(self._account(session, code), int(debit), int(credit), memo)
                      for code, debit, credit, memo in lines if int(debit) or int(credit)]
        debit_total = sum(x[1] for x in normalized)
        credit_total = sum(x[2] for x in normalized)
        if debit_total <= 0 or debit_total != credit_total:
            raise ValueError("سند حسابداری تراز نیست؛ عملیات لغو شد.")
        entry_no = f"AUTO-{datetime.utcnow():%Y%m%d%H%M%S%f}"
        entry = JournalEntry(entry_no=entry_no, description=description, status="Posted",
                             created_by=actor, source_type=source_type, source_id=source_id)
        session.add(entry); session.flush()
        session.add_all([JournalLine(entry_id=entry.id, account_id=a.id, debit=d, credit=c, memo=m)
                         for a, d, c, m in normalized])
        session.add(AuditLog(actor=actor, username=actor, action="AUTO_POST_JOURNAL",
                             entity="JournalEntry", details=f"{entry_no} source={source_type}:{source_id}; total={debit_total}"))
        return entry
    def partners(self, kind=None):
        with SessionLocal() as s:
            q=s.query(BusinessPartner).filter_by(is_active=True)
            if kind: q=q.filter(BusinessPartner.partner_type.in_([kind,"Both"]))
            return q.order_by(BusinessPartner.name).all()

    def add_partner(self, partner_type, code, name, phone="", email="", national_id="", address="", credit_limit=0):
        code,name=code.strip(),name.strip()
        if partner_type not in ("Customer","Supplier","Both") or not code or not name: return False,"نوع، کد و نام شخص تجاری الزامی است."
        try: limit=int(credit_limit or 0)
        except (TypeError,ValueError): return False,"سقف اعتبار باید عددی باشد."
        if limit<0: return False,"سقف اعتبار نمی‌تواند منفی باشد."
        with SessionLocal() as s:
            if s.query(BusinessPartner).filter_by(code=code).first(): return False,"کد شخص تجاری تکراری است."
            s.add(BusinessPartner(partner_type=partner_type,code=code,name=name,phone=phone.strip(),email=email.strip(),national_id=national_id.strip(),address=address.strip(),credit_limit=limit))
            s.add(AuditLog(actor="system",username="system",action="CREATE_PARTNER",entity="BusinessPartner",details=f"{code} {name}")); s.commit()
        return True,"شخص تجاری با موفقیت ثبت شد."

    def create_document(self, doc_type, partner_id, description, quantity, unit_price, discount=0, tax=0, actor="system", notes="", product_id=None, warehouse_id=None):
        allowed=("SalesInvoice","SalesOrder","PurchaseOrder","PurchaseInvoice","SalesQuote")
        try: qty,price,discount,tax=int(quantity),int(unit_price),int(discount),int(tax)
        except (TypeError,ValueError): return False,"تعداد، قیمت، تخفیف و مالیات باید عدد صحیح باشند."
        if doc_type not in allowed or not partner_id or not description.strip() or qty<=0 or price<0 or discount<0 or tax<0: return False,"اطلاعات سند معتبر نیست."
        if discount>qty*price: return False,"تخفیف نمی‌تواند از مبلغ ناخالص بیشتر باشد."
        # Inventory is affected only by issued invoices, and only when a real product and warehouse are selected.
        inventory_doc=doc_type in ("SalesInvoice","PurchaseInvoice")
        if inventory_doc and (not product_id or not warehouse_id): return False,"برای فاکتور قطعی، انتخاب کالا و انبار الزامی است."
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)
        with SessionLocal() as s:
            partner=s.get(BusinessPartner,partner_id)
            if not partner or not partner.is_active: return False,"طرف حساب معتبر نیست."
            if doc_type in ("SalesInvoice","SalesOrder","SalesQuote") and partner.partner_type not in ("Customer","Both"): return False,"برای سند فروش باید مشتری انتخاب شود."
            if doc_type in ("PurchaseOrder","PurchaseInvoice") and partner.partner_type not in ("Supplier","Both"): return False,"برای سند خرید باید تأمین‌کننده انتخاب شود."
            product=s.get(Product,product_id) if product_id else None; warehouse=s.get(Warehouse,warehouse_id) if warehouse_id else None
            if inventory_doc and (not product or not product.is_active or not warehouse or not warehouse.is_active): return False,"کالا یا انبار معتبر/فعال نیست."
            if doc_type=="SalesInvoice":
                inc=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product.id,warehouse_id=warehouse.id).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
                out=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=product.id,warehouse_id=warehouse.id).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
                if int(inc or 0)-int(out or 0)<qty: return False,"موجودی انبار برای صدور فاکتور فروش کافی نیست."
            subtotal=qty*price; total=subtotal-discount+tax
            if inventory_doc and total <= 0: return False,"مبلغ نهایی فاکتور باید بیشتر از صفر باشد."
            prefix={"SalesInvoice":"SI","SalesOrder":"SO","SalesQuote":"SQ","PurchaseOrder":"PO","PurchaseInvoice":"PI"}[doc_type]
            number=f"{prefix}-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            doc=CommercialDocument(document_no=number,document_type=doc_type,partner_id=partner.id,status="Issued" if inventory_doc else "Draft",subtotal=subtotal,discount=discount,tax=tax,total=total,created_by=actor,notes=notes)
            s.add(doc); s.flush()
            line=CommercialLine(document_id=doc.id,description=description.strip(),quantity=qty,unit_price=price,line_total=subtotal,product_id=product.id if product else None,warehouse_id=warehouse.id if warehouse else None)
            s.add(line)
            if inventory_doc:
                movement_type="ISSUE" if doc_type=="SalesInvoice" else "RECEIPT"
                movement=StockMovement(product_id=product.id,warehouse_id=warehouse.id,movement_type=movement_type,quantity=qty,unit_cost=price if doc_type=="PurchaseInvoice" else 0,reference=number,notes=f"ثبت خودکار از {number}",created_by=actor)
                s.add(movement); s.flush()
                s.add(CommercialStockPosting(document_id=doc.id,movement_id=movement.id))
            # Perpetual inventory accounting: purchase invoices capitalize net inventory;
            # sales invoices recognize revenue and a basic cost entry using purchase price.
            net = subtotal - discount
            if doc_type == "SalesInvoice":
                self._post_journal(s, "CommercialDocument", doc.id, f"فاکتور فروش {number}", actor, [
                    ("1100", total, 0, "حساب دریافتنی"),
                    ("4100", 0, net, "درآمد فروش"),
                    ("2100", 0, tax, "مالیات فروش"),
                ])
                cost = max(0, int(product.purchase_price or 0) * qty)
                if cost:
                    self._post_journal(s, "SalesCost", doc.id, f"بهای تمام‌شده {number}", actor, [
                        ("5100", cost, 0, "بهای تمام‌شده"), ("1200", 0, cost, "کاهش موجودی کالا")
                    ])
            elif doc_type == "PurchaseInvoice":
                self._post_journal(s, "CommercialDocument", doc.id, f"فاکتور خرید {number}", actor, [
                    ("1200", net, 0, "افزایش موجودی کالا"),
                    ("1300", tax, 0, "مالیات خرید"),
                    ("2000", 0, total, "حساب پرداختنی"),
                ])
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_COMMERCIAL_DOCUMENT",entity=doc_type,details=f"{number} total={total}; stock={qty if inventory_doc else 0}"))
            s.commit(); return True,f"سند {number} ثبت شد؛ گردش انبار نیز به‌صورت اتمیک ثبت گردید. مبلغ: {total:,} ریال"

    def sales_orders(self, statuses=None):
        with SessionLocal() as s:
            q=s.query(CommercialDocument).filter(CommercialDocument.document_type=="SalesOrder")
            if statuses:
                q=q.filter(CommercialDocument.status.in_(list(statuses)))
            rows=q.order_by(CommercialDocument.id.desc()).limit(500).all()
            result=[]
            for d in rows:
                partner=s.get(BusinessPartner,d.partner_id)
                line=s.query(CommercialLine).filter_by(document_id=d.id).order_by(CommercialLine.id).first()
                result.append((d, partner.name if partner else "-", line))
            return result

    def create_sales_order_from_quote(self, quote_id, actor="system"):
        with SessionLocal() as s:
            quote=s.get(CommercialDocument, quote_id)
            if not quote or quote.document_type!="SalesQuote":
                return False,"پیشنهاد فروش معتبر پیدا نشد."
            if quote.status in ("Cancelled","Converted"):
                return False,"این پیشنهاد دیگر قابل تبدیل نیست."
            existing=s.query(CommercialDocument).filter(
                CommercialDocument.document_type=="SalesOrder",
                CommercialDocument.notes.like(f"%quote_id={quote.id}%")
            ).first()
            if existing:
                return False,f"برای این پیشنهاد قبلاً سفارش {existing.document_no} ایجاد شده است."

            quote_line=s.query(CommercialLine).filter_by(document_id=quote.id).order_by(CommercialLine.id).first()
            if not quote_line:
                return False,"پیشنهاد فروش فاقد ردیف کالا/خدمت است."

            number=f"SO-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            order=CommercialDocument(
                document_no=number, document_type="SalesOrder", partner_id=quote.partner_id,
                status="Confirmed", subtotal=quote.subtotal, discount=quote.discount,
                tax=quote.tax, total=quote.total, created_by=actor,
                notes=f"تبدیل از پیشنهاد {quote.document_no}; quote_id={quote.id}"
            )
            s.add(order); s.flush()
            s.add(CommercialLine(
                document_id=order.id, description=quote_line.description,
                quantity=quote_line.quantity, unit_price=quote_line.unit_price,
                line_total=quote_line.line_total, product_id=quote_line.product_id,
                warehouse_id=quote_line.warehouse_id
            ))
            quote.status="Converted"
            s.add(AuditLog(actor=actor,username=actor,action="CONVERT_QUOTE_TO_ORDER",
                            entity="SalesOrder",details=f"{quote.document_no} -> {number}"))
            s.commit()
            return True,f"سفارش {number} با موفقیت از پیشنهاد {quote.document_no} ایجاد شد."

    def convert_sales_order_to_invoice(self, order_id, actor="system"):
        with SessionLocal() as s:
            order=s.get(CommercialDocument, order_id)
            if not order or order.document_type!="SalesOrder":
                return False,"سفارش فروش معتبر پیدا نشد."
            if order.status in ("Cancelled","Invoiced"):
                return False,"این سفارش قبلاً فاکتور شده یا لغو شده است."
            line=s.query(CommercialLine).filter_by(document_id=order.id).order_by(CommercialLine.id).first()
            if not line:
                return False,"سفارش فروش فاقد ردیف کالا/خدمت است."
            if not line.product_id or not line.warehouse_id:
                return False,"برای تبدیل سفارش به فاکتور باید کالا و انبار در ردیف سفارش مشخص شده باشد."

            # Do not keep the transaction open while CommerceService creates the invoice.
            partner_id=order.partner_id
            description=line.description
            qty=line.quantity
            price=line.unit_price
            discount=order.discount
            tax=order.tax
            notes=f"فاکتور از سفارش {order.document_no}; order_id={order.id}"
        result=self.create_document(
            "SalesInvoice", partner_id, description, qty, price, discount, tax,
            actor=actor, notes=notes, product_id=line.product_id, warehouse_id=line.warehouse_id
        )
        if not result[0]:
            return result

        with SessionLocal() as s:
            order=s.get(CommercialDocument, order_id)
            order.status="Invoiced"
            s.add(AuditLog(actor=actor,username=actor,action="CONVERT_ORDER_TO_INVOICE",
                            entity="SalesInvoice",details=f"order_id={order_id}; {result[1]}"))
            s.commit()
        return True,result[1]

    def create_sales_return(self, invoice_id, quantity, actor="system", reason=""):
        """Create a sales return against an issued/paid SalesInvoice and reverse stock/accounting."""
        try:
            qty=int(quantity)
        except (TypeError, ValueError):
            return False, "تعداد برگشتی باید عدد صحیح باشد."
        if qty <= 0:
            return False, "تعداد برگشتی باید بیشتر از صفر باشد."
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)

        with SessionLocal() as s:
            invoice=s.get(CommercialDocument, invoice_id)
            if not invoice or invoice.document_type!="SalesInvoice":
                return False, "فاکتور فروش معتبر پیدا نشد."
            if invoice.status=="Cancelled":
                return False, "فاکتور قبلاً لغو شده است."
            line=s.query(CommercialLine).filter_by(document_id=invoice.id).order_by(CommercialLine.id).first()
            if not line or not line.product_id or not line.warehouse_id:
                return False, "فاکتور فاقد ردیف کالای قابل برگشت است."
            already=s.query(StockMovement).filter_by(reference=f"RETURN-{invoice.document_no}").with_entities(
                func.coalesce(func.sum(StockMovement.quantity),0)
            ).scalar()
            already=int(already or 0)
            if already + qty > line.quantity:
                return False, f"تعداد برگشتی از مقدار فاکتور بیشتر است. حداکثر قابل برگشت: {line.quantity-already}"

            ratio=qty / line.quantity
            return_subtotal=int(round(line.line_total * ratio))
            return_discount=int(round(invoice.discount * ratio))
            return_tax=int(round(invoice.tax * ratio))
            return_total=max(0, return_subtotal-return_discount+return_tax)

            number=f"SR-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            ret=CommercialDocument(
                document_no=number, document_type="SalesReturn", partner_id=invoice.partner_id,
                status="Issued", subtotal=return_subtotal, discount=return_discount,
                tax=return_tax, total=return_total, created_by=actor,
                notes=f"برگشت از فاکتور {invoice.document_no}; invoice_id={invoice.id}; reason={reason.strip()}"
            )
            s.add(ret); s.flush()
            s.add(CommercialLine(
                document_id=ret.id, description=f"برگشت: {line.description}",
                quantity=qty, unit_price=line.unit_price, line_total=return_subtotal,
                product_id=line.product_id, warehouse_id=line.warehouse_id
            ))
            movement=StockMovement(
                product_id=line.product_id, warehouse_id=line.warehouse_id,
                movement_type="RETURN", quantity=qty, unit_cost=line.unit_price,
                reference=f"RETURN-{invoice.document_no}", notes=f"برگشت کالا از {invoice.document_no}",
                created_by=actor
            )
            s.add(movement); s.flush()
            s.add(CommercialStockPosting(document_id=ret.id,movement_id=movement.id))

            # Reverse sales revenue/receivable for the returned portion.
            net=max(0, return_subtotal-return_discount)
            self._post_journal(s, "SalesReturn", ret.id, f"برگشت فروش {number}", actor, [
                ("4100", net, 0, "کاهش درآمد فروش"),
                ("2100", return_tax, 0, "کاهش مالیات فروش"),
                ("1100", 0, return_total, "کاهش حساب دریافتنی"),
            ])
            cost=max(0, int(s.get(Product,line.product_id).purchase_price or 0)*qty)
            if cost:
                self._post_journal(s, "SalesReturnCost", ret.id, f"برگشت بهای تمام‌شده {number}", actor, [
                    ("1200", cost, 0, "افزایش موجودی کالا"),
                    ("5100", 0, cost, "کاهش بهای تمام‌شده"),
                ])
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_SALES_RETURN",
                            entity="SalesReturn",details=f"{number} invoice={invoice.document_no}; qty={qty}"))
            s.commit()
            return True,f"برگشت فروش {number} ثبت شد؛ مبلغ برگشت: {return_total:,} ریال"

    def cancel_sales_invoice(self, invoice_id, actor="system", reason=""):
        """Cancel an invoice only when it has no payment and has not already been reversed."""
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)
        with SessionLocal() as s:
            invoice=s.get(CommercialDocument, invoice_id)
            if not invoice or invoice.document_type!="SalesInvoice":
                return False,"فاکتور فروش معتبر پیدا نشد."
            if invoice.status=="Cancelled":
                return False,"فاکتور قبلاً لغو شده است."
            if int(invoice.paid_amount or 0)>0:
                return False,"فاکتور دارای دریافت است؛ ابتدا فرآیند اصلاح/برگشت وجه باید انجام شود."
            line=s.query(CommercialLine).filter_by(document_id=invoice.id).order_by(CommercialLine.id).first()
            if not line:
                return False,"فاکتور فاقد ردیف است."
            existing=s.query(CommercialDocument).filter(
                CommercialDocument.document_type=="SalesReturn",
                CommercialDocument.notes.like(f"%invoice_id={invoice.id}%")
            ).first()
            if existing:
                return False,"برای این فاکتور قبلاً سند اصلاح/برگشت ایجاد شده است."

            # Reverse the original stock issue by an equal RETURN movement.
            if line.product_id and line.warehouse_id:
                movement=StockMovement(
                    product_id=line.product_id, warehouse_id=line.warehouse_id,
                    movement_type="RETURN", quantity=line.quantity, unit_cost=line.unit_price,
                    reference=f"CANCEL-{invoice.document_no}", notes=f"لغو فاکتور {invoice.document_no}",
                    created_by=actor
                )
                s.add(movement); s.flush()
                invoice.status="Cancelled"
                self._post_journal(s, "SalesInvoiceCancel", invoice.id, f"لغو فاکتور فروش {invoice.document_no}", actor, [
                    ("4100", invoice.subtotal-invoice.discount, 0, "برگشت درآمد"),
                    ("2100", invoice.tax, 0, "برگشت مالیات"),
                    ("1100", 0, invoice.total, "برگشت دریافتنی"),
                ])
                cost=max(0, int(s.get(Product,line.product_id).purchase_price or 0)*line.quantity)
                if cost:
                    self._post_journal(s, "SalesInvoiceCancelCost", invoice.id, f"لغو بهای تمام‌شده {invoice.document_no}", actor, [
                        ("1200", cost, 0, "برگشت موجودی"),
                        ("5100", 0, cost, "برگشت بهای تمام‌شده"),
                    ])
                s.add(AuditLog(actor=actor,username=actor,action="CANCEL_SALES_INVOICE",
                                entity="SalesInvoice",details=f"{invoice.document_no}; reason={reason.strip()}"))
                s.commit()
                return True,f"فاکتور {invoice.document_no} لغو شد و موجودی نیز برگشت خورد."
            return False,"فاکتور فاقد اطلاعات انبار است."

    def create_purchase_return(self, invoice_id, quantity, actor="system", reason=""):
        try: qty=int(quantity)
        except (TypeError,ValueError): return False,"تعداد برگشتی باید عدد صحیح باشد."
        if qty<=0: return False,"تعداد برگشتی باید بیشتر از صفر باشد."
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            invoice=s.get(CommercialDocument,invoice_id)
            if not invoice or invoice.document_type!="PurchaseInvoice": return False,"فاکتور خرید معتبر پیدا نشد."
            if invoice.status=="Cancelled": return False,"فاکتور قبلاً لغو شده است."
            line=s.query(CommercialLine).filter_by(document_id=invoice.id).order_by(CommercialLine.id).first()
            if not line or not line.product_id or not line.warehouse_id: return False,"فاکتور فاقد ردیف کالای قابل برگشت است."
            already=int(s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter(StockMovement.reference==f"PRETURN-{invoice.document_no}").scalar() or 0)
            if already+qty>line.quantity: return False,f"تعداد برگشتی از مقدار فاکتور بیشتر است. حداکثر قابل برگشت: {line.quantity-already}"
            ratio=qty/line.quantity; subtotal=int(round(line.line_total*ratio)); discount=int(round(invoice.discount*ratio)); tax=int(round(invoice.tax*ratio)); total=max(0,subtotal-discount+tax)
            number=f"PR-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            ret=CommercialDocument(document_no=number,document_type="PurchaseReturn",partner_id=invoice.partner_id,status="Issued",subtotal=subtotal,discount=discount,tax=tax,total=total,created_by=actor,notes=f"برگشت خرید از فاکتور {invoice.document_no}; invoice_id={invoice.id}; reason={reason.strip()}")
            s.add(ret); s.flush()
            s.add(CommercialLine(document_id=ret.id,description=f"برگشت خرید: {line.description}",quantity=qty,unit_price=line.unit_price,line_total=subtotal,product_id=line.product_id,warehouse_id=line.warehouse_id))
            movement=StockMovement(product_id=line.product_id,warehouse_id=line.warehouse_id,movement_type="ISSUE",quantity=qty,unit_cost=line.unit_price,reference=f"PRETURN-{invoice.document_no}",notes=f"برگشت کالا به تأمین‌کننده از {invoice.document_no}",created_by=actor)
            s.add(movement); s.flush(); s.add(CommercialStockPosting(document_id=ret.id,movement_id=movement.id))
            net=max(0,subtotal-discount)
            self._post_journal(s,"PurchaseReturn",ret.id,f"برگشت خرید {number}",actor,[("2000",total,0,"کاهش حساب پرداختنی تأمین‌کننده"),("1200",0,net,"کاهش موجودی کالا"),("1300",0,tax,"کاهش مالیات خرید")])
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_PURCHASE_RETURN",entity="PurchaseReturn",details=f"{number} invoice={invoice.document_no}; qty={qty}")); s.commit()
            return True,f"برگشت خرید {number} ثبت شد؛ مبلغ برگشت: {total:,} ریال"

    def cancel_purchase_invoice(self, invoice_id, actor="system", reason=""):
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            invoice=s.get(CommercialDocument,invoice_id)
            if not invoice or invoice.document_type!="PurchaseInvoice": return False,"فاکتور خرید معتبر پیدا نشد."
            if invoice.status=="Cancelled": return False,"فاکتور قبلاً لغو شده است."
            if int(invoice.paid_amount or 0)>0: return False,"فاکتور دارای پرداخت است؛ ابتدا فرآیند اصلاح/تسویه تأمین‌کننده را انجام دهید."
            line=s.query(CommercialLine).filter_by(document_id=invoice.id).order_by(CommercialLine.id).first()
            if not line or not line.product_id or not line.warehouse_id: return False,"فاکتور فاقد اطلاعات انبار است."
            existing=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseReturn",CommercialDocument.notes.like(f"%invoice_id={invoice.id}%")).first()
            if existing: return False,"برای این فاکتور قبلاً سند اصلاح/برگشت ایجاد شده است."
            movement=StockMovement(product_id=line.product_id,warehouse_id=line.warehouse_id,movement_type="ISSUE",quantity=line.quantity,unit_cost=line.unit_price,reference=f"PCANCEL-{invoice.document_no}",notes=f"لغو فاکتور خرید {invoice.document_no}",created_by=actor)
            s.add(movement); s.flush(); invoice.status="Cancelled"
            net=max(0,int(invoice.subtotal or 0)-int(invoice.discount or 0))
            self._post_journal(s,"PurchaseInvoiceCancel",invoice.id,f"لغو فاکتور خرید {invoice.document_no}",actor,[("2000",invoice.total,0,"برگشت حساب پرداختنی"),("1200",0,net,"برگشت موجودی"),("1300",0,invoice.tax,"برگشت مالیات خرید")])
            s.add(AuditLog(actor=actor,username=actor,action="CANCEL_PURCHASE_INVOICE",entity="PurchaseInvoice",details=f"{invoice.document_no}; reason={reason.strip()}")); s.commit()
            return True,f"فاکتور {invoice.document_no} لغو شد و موجودی نیز برگشت خورد."

    def create_supplier_debit_note(self, invoice_id, amount, actor="system", reason=""):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,"مبلغ بدهکارنامه تأمین‌کننده باید عدد صحیح باشد."
        if amount<=0: return False,"مبلغ بدهکارنامه باید بیشتر از صفر باشد."
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            invoice=s.get(CommercialDocument,invoice_id)
            if not invoice or invoice.document_type!="PurchaseInvoice": return False,"فاکتور خرید معتبر پیدا نشد."
            if invoice.status=="Cancelled": return False,"برای فاکتور لغوشده امکان صدور بدهکارنامه وجود ندارد."
            paid=int(invoice.paid_amount or 0)
            if paid<=0: return False,"بدهکارنامه این مرحله برای فاکتور دارای پرداخت ثبت می‌شود."
            existing=int(s.query(func.coalesce(func.sum(CommercialDocument.total),0)).filter(CommercialDocument.document_type=="PurchaseDebitNote",CommercialDocument.notes.like(f"%invoice_id={invoice.id}%")).scalar() or 0)
            available=paid-existing
            if amount>available: return False,f"مبلغ از اعتبار قابل مطالبه بیشتر است. حداکثر: {available:,} ریال"
            tax0=max(0,int(invoice.tax or 0)); total0=max(1,int(invoice.total or 0)); debit_tax=int(round(amount*tax0/total0)); debit_net=max(0,amount-debit_tax)
            number=f"SDN-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            note=CommercialDocument(document_no=number,document_type="PurchaseDebitNote",partner_id=invoice.partner_id,status="Issued",subtotal=debit_net,tax=debit_tax,total=amount,paid_amount=0,created_by=actor,notes=f"بدهکارنامه از فاکتور خرید {invoice.document_no}; invoice_id={invoice.id}; reason={reason.strip()}")
            s.add(note); s.flush(); s.add(CommercialLine(document_id=note.id,description=f"بدهکارنامه بابت {invoice.document_no}",quantity=1,unit_price=amount,line_total=amount))
            self._post_journal(s,"PurchaseDebitNote",note.id,f"بدهکارنامه خرید {number}",actor,[("2000",amount,0,"کاهش بدهی به تأمین‌کننده"),("1200",0,debit_net,"کاهش ارزش خرید"),("1300",0,debit_tax,"کاهش مالیات خرید")])
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_SUPPLIER_DEBIT_NOTE",entity="PurchaseDebitNote",details=f"{number} invoice={invoice.document_no}; amount={amount}")); s.commit()
            return True,f"بدهکارنامه تأمین‌کننده {number} ثبت شد؛ مبلغ: {amount:,} ریال"

    def list_supplier_debit_notes(self, invoice_id=None):
        with SessionLocal() as s:
            q=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseDebitNote")
            if invoice_id: q=q.filter(CommercialDocument.notes.like(f"%invoice_id={int(invoice_id)}%"))
            rows=q.order_by(CommercialDocument.id.desc()).limit(500).all(); result=[]
            for note in rows:
                refunded=int(s.query(func.coalesce(func.sum(CommercialPayment.amount),0)).filter(CommercialPayment.document_id==note.id,CommercialPayment.payment_type=="Refund").scalar() or 0); partner=s.get(BusinessPartner,note.partner_id)
                result.append((note,partner.name if partner else "-",refunded,max(0,note.total-refunded)))
            return result

    def refund_supplier_debit_note(self, debit_note_id, amount, method="Cash", reference="", actor="system"):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,"مبلغ برگشت وجه باید عدد صحیح باشد."
        if amount<=0: return False,"مبلغ برگشت وجه باید بیشتر از صفر باشد."
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            note=s.get(CommercialDocument,debit_note_id)
            if not note or note.document_type!="PurchaseDebitNote": return False,"بدهکارنامه معتبر پیدا نشد."
            refunded=int(s.query(func.coalesce(func.sum(CommercialPayment.amount),0)).filter(CommercialPayment.document_id==note.id,CommercialPayment.payment_type=="Refund").scalar() or 0); remaining=int(note.total or 0)-refunded
            if amount>remaining: return False,f"مبلغ از مانده قابل دریافت بیشتر است. مانده: {remaining:,} ریال"
            payment=CommercialPayment(document_id=note.id,payment_type="Refund",amount=amount,method=(method or "Cash").strip(),reference=(reference or "").strip(),created_by=actor)
            s.add(payment); s.flush(); self._post_journal(s,"SupplierRefund",payment.id,f"دریافت از تأمین‌کننده {note.document_no}",actor,[("1000",amount,0,"دریافت وجه از تأمین‌کننده"),("2000",0,amount,"تسویه بستانکاری تأمین‌کننده")])
            refunded+=amount; note.status="Refunded" if refunded>=note.total else "PartiallyRefunded"
            s.add(AuditLog(actor=actor,username=actor,action="REFUND_SUPPLIER_DEBIT_NOTE",entity="PurchaseDebitNote",details=f"{note.document_no} amount={amount}; method={method}")); s.commit()
            return True,f"دریافت {amount:,} ریال از تأمین‌کننده با موفقیت ثبت شد."

    def create_sales_credit_note(self, invoice_id, amount, actor="system", reason=""):
        """Create a monetary sales credit note for a paid/partially-paid invoice.

        The credit note does not touch inventory; physical returns remain handled by SalesReturn.
        Its accounting entry reduces sales/tax and creates a customer credit (negative receivable)
        which can later be settled through refund_sales_credit_note().
        """
        try:
            amount = int(amount)
        except (TypeError, ValueError):
            return False, "مبلغ یادداشت بستانکاری باید عدد صحیح باشد."
        if amount <= 0:
            return False, "مبلغ یادداشت بستانکاری باید بیشتر از صفر باشد."
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)

        with SessionLocal() as s:
            invoice = s.get(CommercialDocument, invoice_id)
            if not invoice or invoice.document_type != "SalesInvoice":
                return False, "فاکتور فروش معتبر پیدا نشد."
            if invoice.status == "Cancelled":
                return False, "برای فاکتور لغوشده امکان صدور یادداشت بستانکاری وجود ندارد."
            paid = int(invoice.paid_amount or 0)
            if paid <= 0:
                return False, "یادداشت بستانکاری این مرحله برای فاکتور دارای دریافت ثبت می‌شود."

            existing = s.query(func.coalesce(func.sum(CommercialDocument.total), 0)).filter(
                CommercialDocument.document_type == "SalesCreditNote",
                CommercialDocument.notes.like(f"%invoice_id={invoice.id}%")
            ).scalar()
            existing = int(existing or 0)
            available = paid - existing
            if amount > available:
                return False, f"مبلغ از اعتبار قابل برگشت بیشتر است. حداکثر: {available:,} ریال"

            original_net = max(0, int(invoice.subtotal or 0) - int(invoice.discount or 0))
            original_tax = max(0, int(invoice.tax or 0))
            original_total = max(1, int(invoice.total or 0))
            credit_tax = int(round(amount * original_tax / original_total))
            credit_net = max(0, amount - credit_tax)

            number = f"SCN-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            note = CommercialDocument(
                document_no=number, document_type="SalesCreditNote", partner_id=invoice.partner_id,
                status="Issued", subtotal=credit_net, discount=0, tax=credit_tax,
                total=amount, paid_amount=0, created_by=actor,
                notes=f"یادداشت بستانکاری از فاکتور {invoice.document_no}; invoice_id={invoice.id}; reason={reason.strip()}"
            )
            s.add(note)
            s.flush()
            s.add(CommercialLine(
                document_id=note.id, description=f"بستانکاری بابت فاکتور {invoice.document_no}",
                quantity=1, unit_price=amount, line_total=amount
            ))

            self._post_journal(s, "SalesCreditNote", note.id, f"یادداشت بستانکاری فروش {number}", actor, [
                ("4100", credit_net, 0, "کاهش درآمد فروش"),
                ("2100", credit_tax, 0, "کاهش مالیات فروش"),
                ("1100", 0, amount, "ایجاد بستانکاری مشتری"),
            ])
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_SALES_CREDIT_NOTE",
                           entity="SalesCreditNote", details=f"{number} invoice={invoice.document_no}; amount={amount}"))
            s.commit()
            return True, f"یادداشت بستانکاری {number} ثبت شد؛ مبلغ: {amount:,} ریال"

    def list_sales_credit_notes(self, invoice_id=None):
        with SessionLocal() as s:
            q = s.query(CommercialDocument).filter(CommercialDocument.document_type == "SalesCreditNote")
            if invoice_id:
                q = q.filter(CommercialDocument.notes.like(f"%invoice_id={int(invoice_id)}%"))
            rows = q.order_by(CommercialDocument.id.desc()).limit(500).all()
            result = []
            for note in rows:
                refunded = int(s.query(func.coalesce(func.sum(CommercialPayment.amount), 0)).filter(
                    CommercialPayment.document_id == note.id,
                    CommercialPayment.payment_type == "Refund"
                ).scalar() or 0)
                partner = s.get(BusinessPartner, note.partner_id)
                result.append((note, partner.name if partner else "-", refunded, max(0, note.total - refunded)))
            return result

    def refund_sales_credit_note(self, credit_note_id, amount, method="Cash", reference="", actor="system"):
        """Refund a customer credit note through the selected cash/bank method."""
        try:
            amount = int(amount)
        except (TypeError, ValueError):
            return False, "مبلغ برگشت وجه باید عدد صحیح باشد."
        if amount <= 0:
            return False, "مبلغ برگشت وجه باید بیشتر از صفر باشد."
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)

        with SessionLocal() as s:
            note = s.get(CommercialDocument, credit_note_id)
            if not note or note.document_type != "SalesCreditNote":
                return False, "یادداشت بستانکاری معتبر پیدا نشد."
            refunded = int(s.query(func.coalesce(func.sum(CommercialPayment.amount), 0)).filter(
                CommercialPayment.document_id == note.id,
                CommercialPayment.payment_type == "Refund"
            ).scalar() or 0)
            remaining = int(note.total or 0) - refunded
            if amount > remaining:
                return False, f"مبلغ از مانده قابل برگشت بیشتر است. مانده: {remaining:,} ریال"

            payment = CommercialPayment(
                document_id=note.id, payment_type="Refund", amount=amount,
                method=(method or "Cash").strip(), reference=(reference or "").strip(), created_by=actor
            )
            s.add(payment)
            s.flush()
            self._post_journal(s, "CommercialRefund", payment.id, f"برگشت وجه {note.document_no}", actor, [
                ("1100", amount, 0, "تسویه بستانکاری مشتری"),
                ("1000", 0, amount, "برگشت وجه به مشتری"),
            ])
            refunded += amount
            note.status = "Refunded" if refunded >= note.total else "PartiallyRefunded"
            s.add(AuditLog(actor=actor, username=actor, action="REFUND_SALES_CREDIT_NOTE",
                           entity="SalesCreditNote", details=f"{note.document_no} amount={amount}; method={method}"))
            s.commit()
            return True, f"برگشت وجه {amount:,} ریال با موفقیت ثبت شد."


    def receivables_aging(self, partner_id=None, as_of=None):
        """Return open customer receivables grouped by standard aging buckets.

        Aging is calculated from invoice due_date; legacy invoices without a due date
        fall back to their document_date. Credit notes are reported separately as
        customer credit and are not silently netted into invoice balances.
        """
        as_of = as_of or datetime.utcnow()
        with SessionLocal() as s:
            q = s.query(CommercialDocument).filter(
                CommercialDocument.document_type == "SalesInvoice",
                CommercialDocument.status != "Cancelled",
            )
            if partner_id:
                q = q.filter(CommercialDocument.partner_id == int(partner_id))
            invoices = q.order_by(CommercialDocument.due_date.asc(), CommercialDocument.id.asc()).all()

            buckets = {"current": 0, "1_30": 0, "31_60": 0, "61_90": 0, "over_90": 0}
            rows = []
            for inv in invoices:
                outstanding = max(0, int(inv.total or 0) - int(inv.paid_amount or 0))
                if outstanding <= 0:
                    continue
                due = inv.due_date or inv.document_date
                due_date = due.date() if hasattr(due, "date") else due
                as_of_date = as_of.date() if hasattr(as_of, "date") else as_of
                overdue_days = max(0, (as_of_date - due_date).days)
                if overdue_days <= 0:
                    bucket = "current"
                elif overdue_days <= 30:
                    bucket = "1_30"
                elif overdue_days <= 60:
                    bucket = "31_60"
                elif overdue_days <= 90:
                    bucket = "61_90"
                else:
                    bucket = "over_90"
                buckets[bucket] += outstanding
                partner = s.get(BusinessPartner, inv.partner_id)
                rows.append({
                    "invoice_id": inv.id,
                    "document_no": inv.document_no,
                    "partner_id": inv.partner_id,
                    "partner": partner.name if partner else "-",
                    "document_date": inv.document_date,
                    "due_date": due,
                    "total": int(inv.total or 0),
                    "paid": int(inv.paid_amount or 0),
                    "outstanding": outstanding,
                    "overdue_days": overdue_days,
                    "bucket": bucket,
                })

            cq = s.query(CommercialDocument).filter(
                CommercialDocument.document_type == "SalesCreditNote"
            )
            if partner_id:
                cq = cq.filter(CommercialDocument.partner_id == int(partner_id))
            credit_balance = 0
            for note in cq.all():
                refunded = int(s.query(func.coalesce(func.sum(CommercialPayment.amount), 0)).filter(
                    CommercialPayment.document_id == note.id,
                    CommercialPayment.payment_type == "Refund"
                ).scalar() or 0)
                credit_balance += max(0, int(note.total or 0) - refunded)

            total_open = sum(buckets.values())
            return {
                "as_of": as_of,
                "rows": rows,
                "buckets": buckets,
                "total_open": total_open,
                "credit_balance": credit_balance,
                "net_balance": total_open - credit_balance,
            }

    def customer_statement(self, partner_id, limit=500):
        """Build a chronological customer statement with signed balance impact.

        Debit increases the customer's receivable; credit decreases it.
        """
        with SessionLocal() as s:
            partner = s.get(BusinessPartner, int(partner_id))
            if not partner:
                return None

            events = []
            invoices = s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == partner.id,
                CommercialDocument.document_type == "SalesInvoice",
                CommercialDocument.status != "Cancelled",
            ).order_by(CommercialDocument.document_date.asc(), CommercialDocument.id.asc()).all()

            for inv in invoices:
                events.append({
                    "date": inv.document_date, "type": "invoice",
                    "document_no": inv.document_no, "description": f"فاکتور فروش {inv.document_no}",
                    "debit": int(inv.total or 0), "credit": 0, "reference_id": inv.id,
                })
                receipts = s.query(CommercialPayment).filter(
                    CommercialPayment.document_id == inv.id,
                    CommercialPayment.payment_type == "Receipt",
                ).order_by(CommercialPayment.paid_at.asc(), CommercialPayment.id.asc()).all()
                for payment in receipts:
                    events.append({
                        "date": payment.paid_at, "type": "receipt",
                        "document_no": inv.document_no,
                        "description": f"دریافت بابت {inv.document_no} ({payment.method})",
                        "debit": 0, "credit": int(payment.amount or 0), "reference_id": payment.id,
                    })

            notes = s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == partner.id,
                CommercialDocument.document_type == "SalesCreditNote",
            ).order_by(CommercialDocument.document_date.asc(), CommercialDocument.id.asc()).all()
            for note in notes:
                events.append({
                    "date": note.document_date, "type": "credit_note",
                    "document_no": note.document_no,
                    "description": f"یادداشت بستانکاری {note.document_no}",
                    "debit": 0, "credit": int(note.total or 0), "reference_id": note.id,
                })
                refunds = s.query(CommercialPayment).filter(
                    CommercialPayment.document_id == note.id,
                    CommercialPayment.payment_type == "Refund",
                ).order_by(CommercialPayment.paid_at.asc(), CommercialPayment.id.asc()).all()
                for payment in refunds:
                    events.append({
                        "date": payment.paid_at, "type": "refund",
                        "document_no": note.document_no,
                        "description": f"برگشت وجه بابت {note.document_no} ({payment.method})",
                        "debit": int(payment.amount or 0), "credit": 0, "reference_id": payment.id,
                    })

            events.sort(key=lambda x: (x["date"] or datetime.min, x["reference_id"] or 0))
            balance = 0
            for event in events:
                balance += event["debit"] - event["credit"]
                event["balance"] = balance
            return {"partner": partner, "rows": events[-limit:], "balance": balance}

    def payables_aging(self, partner_id=None, as_of=None):
        """Return open supplier payables grouped by standard aging buckets.

        Aging is calculated from invoice due_date; legacy invoices without a due date
        fall back to their document_date. Supplier debit notes are reported separately
        as supplier credit and are not silently netted into invoice balances.
        """
        as_of = as_of or datetime.utcnow()
        with SessionLocal() as s:
            q = s.query(CommercialDocument).filter(
                CommercialDocument.document_type == "PurchaseInvoice",
                CommercialDocument.status != "Cancelled",
            )
            if partner_id:
                q = q.filter(CommercialDocument.partner_id == int(partner_id))
            invoices = q.order_by(CommercialDocument.due_date.asc(), CommercialDocument.id.asc()).all()

            buckets = {"current": 0, "1_30": 0, "31_60": 0, "61_90": 0, "over_90": 0}
            rows = []
            as_of_date = as_of.date() if hasattr(as_of, "date") else as_of
            for inv in invoices:
                outstanding = max(0, int(inv.total or 0) - int(inv.paid_amount or 0))
                if outstanding <= 0:
                    continue
                due = inv.due_date or inv.document_date
                due_date = due.date() if hasattr(due, "date") else due
                overdue_days = max(0, (as_of_date - due_date).days)
                if overdue_days <= 0:
                    bucket = "current"
                elif overdue_days <= 30:
                    bucket = "1_30"
                elif overdue_days <= 60:
                    bucket = "31_60"
                elif overdue_days <= 90:
                    bucket = "61_90"
                else:
                    bucket = "over_90"
                buckets[bucket] += outstanding
                partner = s.get(BusinessPartner, inv.partner_id)
                rows.append({
                    "invoice_id": inv.id,
                    "document_no": inv.document_no,
                    "partner_id": inv.partner_id,
                    "partner": partner.name if partner else "-",
                    "document_date": inv.document_date,
                    "due_date": due,
                    "total": int(inv.total or 0),
                    "paid": int(inv.paid_amount or 0),
                    "outstanding": outstanding,
                    "overdue_days": overdue_days,
                    "bucket": bucket,
                })

            dq = s.query(CommercialDocument).filter(
                CommercialDocument.document_type == "PurchaseDebitNote"
            )
            if partner_id:
                dq = dq.filter(CommercialDocument.partner_id == int(partner_id))
            supplier_credit = 0
            for note in dq.all():
                refunded = int(s.query(func.coalesce(func.sum(CommercialPayment.amount), 0)).filter(
                    CommercialPayment.document_id == note.id,
                    CommercialPayment.payment_type == "Refund"
                ).scalar() or 0)
                supplier_credit += max(0, int(note.total or 0) - refunded)

            total_open = sum(buckets.values())
            return {
                "as_of": as_of,
                "rows": rows,
                "buckets": buckets,
                "total_open": total_open,
                "supplier_credit": supplier_credit,
                "net_balance": total_open - supplier_credit,
            }

    def create_purchase_rfq(self, product_id, warehouse_id, description, quantity, target_price=0, notes="", actor="system"):
        try: qty=int(quantity); target=int(target_price or 0)
        except (TypeError,ValueError): return False,"تعداد و قیمت هدف باید عددی باشند."
        if qty<=0 or target<0 or not product_id or not warehouse_id or not description.strip(): return False,"اطلاعات RFQ معتبر نیست."
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            product=s.get(Product,product_id); warehouse=s.get(Warehouse,warehouse_id)
            if not product or not product.is_active or not warehouse or not warehouse.is_active: return False,"کالا یا انبار معتبر/فعال نیست."
            number=f"RFQ-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            doc=CommercialDocument(document_no=number,document_type="PurchaseRFQ",partner_id=0,status="Open",subtotal=qty*target,total=qty*target,created_by=actor,notes=notes.strip())
            # partner_id is required by the existing schema; use a neutral active supplier when the RFQ is sent to multiple suppliers.
            neutral=s.query(BusinessPartner).filter(BusinessPartner.partner_type.in_(["Supplier","Both"]),BusinessPartner.is_active==True).order_by(BusinessPartner.id).first()
            if not neutral: return False,"حداقل یک تأمین‌کننده فعال برای ثبت RFQ لازم است."
            doc.partner_id=neutral.id
            s.add(doc); s.flush()
            s.add(CommercialLine(document_id=doc.id,description=description.strip(),quantity=qty,unit_price=target,line_total=qty*target,product_id=product.id,warehouse_id=warehouse.id))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_PURCHASE_RFQ",entity="PurchaseRFQ",details=f"{number} qty={qty}; product={product.id}"))
            s.commit(); return True,f"درخواست استعلام {number} ثبت شد."

    def list_purchase_rfqs(self, statuses=None):
        with SessionLocal() as s:
            q=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseRFQ")
            if statuses: q=q.filter(CommercialDocument.status.in_(list(statuses)))
            rows=q.order_by(CommercialDocument.id.desc()).limit(500).all(); out=[]
            for d in rows:
                line=s.query(CommercialLine).filter_by(document_id=d.id).order_by(CommercialLine.id).first()
                out.append((d,line))
            return out

    def add_supplier_quote(self, rfq_id, supplier_id, unit_price, quantity=None, delivery_days=0, notes="", actor="system"):
        try: price=int(unit_price); days=int(delivery_days or 0)
        except (TypeError,ValueError): return False,"قیمت و زمان تحویل باید عددی باشند."
        if price<0 or days<0: return False,"قیمت یا زمان تحویل معتبر نیست."
        with SessionLocal() as s:
            rfq=s.get(CommercialDocument,rfq_id); supplier=s.get(BusinessPartner,supplier_id)
            if not rfq or rfq.document_type!="PurchaseRFQ": return False,"RFQ معتبر پیدا نشد."
            if not supplier or not supplier.is_active or supplier.partner_type not in ("Supplier","Both"): return False,"تأمین‌کننده معتبر نیست."
            line=s.query(CommercialLine).filter_by(document_id=rfq.id).order_by(CommercialLine.id).first()
            if not line: return False,"RFQ فاقد ردیف کالا است."
            qty=line.quantity if quantity in (None,"") else int(quantity)
            if qty<=0: return False,"تعداد پیشنهاد معتبر نیست."
            existing=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseSupplierQuote",CommercialDocument.partner_id==supplier.id,CommercialDocument.notes.like(f"%rfq_id={rfq.id}%"),CommercialDocument.status.notin_(["Rejected","Cancelled"])).first()
            if existing: return False,"این تأمین‌کننده قبلاً برای این RFQ پیشنهاد داده است."
            number=f"SQP-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            total=qty*price
            doc=CommercialDocument(document_no=number,document_type="PurchaseSupplierQuote",partner_id=supplier.id,status="Quoted",subtotal=total,total=total,created_by=actor,notes=f"rfq_id={rfq.id}; delivery_days={days}; {notes.strip()}")
            s.add(doc); s.flush(); s.add(CommercialLine(document_id=doc.id,description=line.description,quantity=qty,unit_price=price,line_total=total,product_id=line.product_id,warehouse_id=line.warehouse_id))
            s.add(AuditLog(actor=actor,username=actor,action="ADD_SUPPLIER_QUOTE",entity="PurchaseSupplierQuote",details=f"{number} rfq={rfq.document_no}; supplier={supplier.id}; total={total}")); s.commit()
            return True,f"پیشنهاد {number} ثبت شد."

    def supplier_quote_comparison(self, rfq_id):
        with SessionLocal() as s:
            rfq=s.get(CommercialDocument,rfq_id)
            if not rfq or rfq.document_type!="PurchaseRFQ": return []
            rows=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseSupplierQuote",CommercialDocument.notes.like(f"%rfq_id={rfq.id}%")).order_by(CommercialDocument.total.asc()).all()
            out=[]
            for d in rows:
                supplier=s.get(BusinessPartner,d.partner_id); line=s.query(CommercialLine).filter_by(document_id=d.id).order_by(CommercialLine.id).first()
                delivery=0
                marker="delivery_days="
                if marker in d.notes:
                    try: delivery=int(d.notes.split(marker,1)[1].split(";",1)[0])
                    except ValueError: pass
                out.append({"quote":d,"supplier":supplier,"line":line,"delivery_days":delivery,"total":int(d.total or 0)})
            return out

    def convert_supplier_quote_to_po(self, quote_id, actor="system"):
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            quote=s.get(CommercialDocument,quote_id)
            if not quote or quote.document_type!="PurchaseSupplierQuote": return False,"پیشنهاد تأمین‌کننده معتبر پیدا نشد."
            if quote.status in ("Converted","Cancelled","Rejected"): return False,"این پیشنهاد دیگر قابل تبدیل نیست."
            line=s.query(CommercialLine).filter_by(document_id=quote.id).order_by(CommercialLine.id).first()
            if not line: return False,"پیشنهاد فاقد ردیف کالا است."
            existing=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseOrder",CommercialDocument.notes.like(f"%quote_id={quote.id}%")).first()
            if existing: return False,f"برای این پیشنهاد قبلاً سفارش {existing.document_no} ایجاد شده است."
            number=f"PO-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            po=CommercialDocument(document_no=number,document_type="PurchaseOrder",partner_id=quote.partner_id,status="Confirmed",subtotal=quote.subtotal,discount=quote.discount,tax=quote.tax,total=quote.total,created_by=actor,notes=f"تبدیل از پیشنهاد {quote.document_no}; quote_id={quote.id}; rfq_id={quote.notes.split('rfq_id=',1)[1].split(';',1)[0] if 'rfq_id=' in quote.notes else ''}")
            s.add(po); s.flush(); s.add(CommercialLine(document_id=po.id,description=line.description,quantity=line.quantity,unit_price=line.unit_price,line_total=line.line_total,product_id=line.product_id,warehouse_id=line.warehouse_id))
            quote.status="Converted"
            s.add(AuditLog(actor=actor,username=actor,action="CONVERT_SUPPLIER_QUOTE_TO_PO",entity="PurchaseOrder",details=f"{po.document_no} quote={quote.document_no}")); s.commit(); return True,f"سفارش خرید {number} ایجاد شد."

    def create_purchase_receipt(self, po_id, quantity, actor="system", notes=""):
        try: qty=int(quantity)
        except (TypeError,ValueError): return False,"تعداد دریافت باید عدد صحیح باشد."
        if qty<=0: return False,"تعداد دریافت باید بیشتر از صفر باشد."
        try: FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc: return False,str(exc)
        with SessionLocal() as s:
            po=s.get(CommercialDocument,po_id)
            if not po or po.document_type!="PurchaseOrder": return False,"سفارش خرید معتبر پیدا نشد."
            line=s.query(CommercialLine).filter_by(document_id=po.id).order_by(CommercialLine.id).first()
            if not line or not line.product_id or not line.warehouse_id: return False,"سفارش فاقد اطلاعات کالا/انبار است."
            received=int(s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter(StockMovement.reference.like(f"RECEIPT-{po.document_no}-%")).scalar() or 0)
            if received+qty>line.quantity: return False,f"دریافت از مقدار سفارش بیشتر است. حداکثر: {line.quantity-received}"
            number=f"GRN-{datetime.utcnow():%Y%m%d%H%M%S%f}"
            receipt=CommercialDocument(document_no=number,document_type="PurchaseReceipt",partner_id=po.partner_id,status="Received",subtotal=qty*line.unit_price,total=qty*line.unit_price,created_by=actor,notes=f"دریافت از سفارش {po.document_no}; po_id={po.id}; {notes.strip()}")
            s.add(receipt); s.flush(); s.add(CommercialLine(document_id=receipt.id,description=line.description,quantity=qty,unit_price=line.unit_price,line_total=qty*line.unit_price,product_id=line.product_id,warehouse_id=line.warehouse_id))
            movement=StockMovement(product_id=line.product_id,warehouse_id=line.warehouse_id,movement_type="RECEIPT",quantity=qty,unit_cost=line.unit_price,reference=f"RECEIPT-{po.document_no}-{receipt.id}",notes=f"رسید انبار از {po.document_no}",created_by=actor)
            s.add(movement); s.flush(); s.add(CommercialStockPosting(document_id=receipt.id,movement_id=movement.id))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_PURCHASE_RECEIPT",entity="PurchaseReceipt",details=f"{number} po={po.document_no}; qty={qty}")); s.commit()
            return True,f"رسید انبار {number} ثبت شد."

    def procurement_match(self, invoice_id):
        with SessionLocal() as s:
            invoice=s.get(CommercialDocument,invoice_id)
            if not invoice or invoice.document_type!="PurchaseInvoice": return None
            line=s.query(CommercialLine).filter_by(document_id=invoice.id).order_by(CommercialLine.id).first()
            po_id=None
            if invoice.notes and "po_id=" in invoice.notes:
                try: po_id=int(invoice.notes.split("po_id=",1)[1].split(";",1)[0])
                except ValueError: pass
            po=s.get(CommercialDocument,po_id) if po_id else None
            po_line=s.query(CommercialLine).filter_by(document_id=po.id).order_by(CommercialLine.id).first() if po else None
            received=0
            if po:
                received=int(s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter(StockMovement.reference.like(f"RECEIPT-{po.document_no}-%")).scalar() or 0)
            qty_invoice=int(line.quantity if line else 0); qty_po=int(po_line.quantity if po_line else 0); price_invoice=int(line.unit_price if line else 0); price_po=int(po_line.unit_price if po_line else 0)
            return {"invoice":invoice,"po":po,"po_qty":qty_po,"received_qty":received,"invoice_qty":qty_invoice,"po_price":price_po,"invoice_price":price_invoice,"qty_match":(not po or qty_invoice<=received) and (not po or qty_invoice<=qty_po),"price_match":(not po or price_invoice==price_po),"overall":(not po) or (qty_invoice<=received and qty_invoice<=qty_po and price_invoice==price_po)}

    def supplier_performance_scorecard(self):
        """Return procurement performance KPIs and a weighted supplier scorecard.

        Metrics are derived from existing PurchaseOrder, PurchaseReceipt, PurchaseInvoice,
        PurchaseReturn and supplier quotation records; no schema changes are required.
        """
        with SessionLocal() as s:
            suppliers = s.query(BusinessPartner).filter(
                BusinessPartner.is_active == True,
                BusinessPartner.partner_type.in_(["Supplier", "Both"])
            ).order_by(BusinessPartner.name).all()
            rows = []
            totals = {
                "suppliers": len(suppliers), "purchase_orders": 0, "purchase_invoices": 0,
                "purchase_value": 0, "ordered_qty": 0, "received_qty": 0,
                "return_qty": 0, "invoice_qty": 0, "linked_invoices": 0, "matched_invoices": 0,
                "on_time_cases": 0, "on_time_total": 0, "price_cases": 0, "price_variance": 0.0,
            }

            for supplier in suppliers:
                orders = s.query(CommercialDocument).filter(
                    CommercialDocument.partner_id == supplier.id,
                    CommercialDocument.document_type == "PurchaseOrder",
                    CommercialDocument.status != "Cancelled",
                ).all()
                invoices = s.query(CommercialDocument).filter(
                    CommercialDocument.partner_id == supplier.id,
                    CommercialDocument.document_type == "PurchaseInvoice",
                    CommercialDocument.status != "Cancelled",
                ).all()
                returns = s.query(CommercialDocument).filter(
                    CommercialDocument.partner_id == supplier.id,
                    CommercialDocument.document_type == "PurchaseReturn",
                ).all()

                ordered_qty = received_qty = invoice_qty = return_qty = 0
                on_time_cases = on_time_total = 0
                order_value = sum(int(o.total or 0) for o in orders)

                for po in orders:
                    pol = s.query(CommercialLine).filter_by(document_id=po.id).order_by(CommercialLine.id).first()
                    if not pol:
                        continue
                    ordered_qty += int(pol.quantity or 0)
                    receipts = s.query(CommercialDocument).filter(
                        CommercialDocument.document_type == "PurchaseReceipt",
                        CommercialDocument.notes.like(f"%po_id={po.id}%"),
                    ).order_by(CommercialDocument.document_date.asc(), CommercialDocument.id.asc()).all()
                    received_for_po = sum(
                        int((s.query(CommercialLine).filter_by(document_id=r.id).order_by(CommercialLine.id).first().quantity) or 0)
                        if s.query(CommercialLine).filter_by(document_id=r.id).order_by(CommercialLine.id).first() else 0
                        for r in receipts
                    )
                    received_qty += received_for_po
                    if receipts:
                        promised = None
                        if po.notes and "quote_id=" in po.notes:
                            try:
                                quote_id = int(po.notes.split("quote_id=", 1)[1].split(";", 1)[0])
                                quote = s.get(CommercialDocument, quote_id)
                                if quote and "delivery_days=" in (quote.notes or ""):
                                    promised = int(quote.notes.split("delivery_days=", 1)[1].split(";", 1)[0])
                            except (ValueError, TypeError):
                                promised = None
                        if promised is not None:
                            delivery_days = max(0, (receipts[0].document_date - po.document_date).days)
                            on_time_total += 1
                            if delivery_days <= promised:
                                on_time_cases += 1

                for inv in invoices:
                    il = s.query(CommercialLine).filter_by(document_id=inv.id).order_by(CommercialLine.id).first()
                    if il:
                        invoice_qty += int(il.quantity or 0)
                    if inv.notes and "po_id=" in inv.notes:
                        try:
                            po_id = int(inv.notes.split("po_id=", 1)[1].split(";", 1)[0])
                        except (ValueError, TypeError):
                            po_id = None
                        if po_id:
                            totals["linked_invoices"] += 1
                            match = self.procurement_match(inv.id)
                            if match and match.get("overall"):
                                totals["matched_invoices"] += 1
                            if match and match.get("po_price") is not None and match.get("invoice_price") is not None and match.get("po_price"):
                                variance = ((match["invoice_price"] - match["po_price"]) / match["po_price"]) * 100
                                totals["price_variance"] += variance
                                totals["price_cases"] += 1

                for ret in returns:
                    rl = s.query(CommercialLine).filter_by(document_id=ret.id).order_by(CommercialLine.id).first()
                    if rl:
                        return_qty += int(rl.quantity or 0)

                return_rate = (return_qty / invoice_qty * 100) if invoice_qty else 0.0
                on_time_rate = (on_time_cases / on_time_total * 100) if on_time_total else None
                linked_count = sum(1 for inv in invoices if inv.notes and "po_id=" in inv.notes)
                matched_count = 0
                price_variances = []
                for inv in invoices:
                    if not inv.notes or "po_id=" not in inv.notes:
                        continue
                    match = self.procurement_match(inv.id)
                    if match:
                        if match.get("overall"):
                            matched_count += 1
                        if match.get("po_price"):
                            price_variances.append(((match.get("invoice_price", 0) - match["po_price"]) / match["po_price"]) * 100)
                match_rate = (matched_count / linked_count * 100) if linked_count else None
                avg_price_variance = sum(price_variances) / len(price_variances) if price_variances else 0.0
                price_score = max(0.0, min(100.0, 100.0 - max(0.0, avg_price_variance) * 5)) if price_variances else 100.0
                quality_score = max(0.0, 100.0 - return_rate)
                on_time_score = on_time_rate if on_time_rate is not None else 100.0
                match_score = match_rate if match_rate is not None else 100.0
                score = round(on_time_score * 0.30 + price_score * 0.25 + quality_score * 0.25 + match_score * 0.20, 1)

                rows.append({
                    "supplier_id": supplier.id, "supplier": supplier.name, "code": supplier.code,
                    "purchase_orders": len(orders), "purchase_invoices": len(invoices),
                    "purchase_value": order_value, "ordered_qty": ordered_qty, "received_qty": received_qty,
                    "invoice_qty": invoice_qty, "return_qty": return_qty, "return_rate": round(return_rate, 1),
                    "on_time_rate": None if on_time_rate is None else round(on_time_rate, 1),
                    "price_variance": round(avg_price_variance, 2),
                    "match_rate": None if match_rate is None else round(match_rate, 1),
                    "score": score,
                })

                totals["purchase_orders"] += len(orders); totals["purchase_invoices"] += len(invoices)
                totals["purchase_value"] += order_value; totals["ordered_qty"] += ordered_qty
                totals["received_qty"] += received_qty; totals["invoice_qty"] += invoice_qty; totals["return_qty"] += return_qty
                totals["on_time_cases"] += on_time_cases; totals["on_time_total"] += on_time_total

            rows.sort(key=lambda x: (-x["score"], x["supplier"]))
            for i, row in enumerate(rows, 1):
                row["rank"] = i
            totals["return_rate"] = round((totals["return_qty"] / totals["invoice_qty"] * 100) if totals["invoice_qty"] else 0.0, 1)
            totals["on_time_rate"] = round((totals["on_time_cases"] / totals["on_time_total"] * 100) if totals["on_time_total"] else 0.0, 1)
            totals["match_rate"] = round((totals["matched_invoices"] / totals["linked_invoices"] * 100) if totals["linked_invoices"] else 0.0, 1)
            totals["avg_price_variance"] = round(totals["price_variance"] / totals["price_cases"], 2) if totals["price_cases"] else 0.0
            return {"rows": rows, "totals": totals}

    def supplier_statement(self, partner_id, limit=500):
        """Build a chronological supplier statement with signed payable balance.

        Credit increases the payable to the supplier; debit decreases it.
        """
        with SessionLocal() as s:
            partner = s.get(BusinessPartner, int(partner_id))
            if not partner:
                return None

            events = []
            invoices = s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == partner.id,
                CommercialDocument.document_type == "PurchaseInvoice",
                CommercialDocument.status != "Cancelled",
            ).order_by(CommercialDocument.document_date.asc(), CommercialDocument.id.asc()).all()

            for inv in invoices:
                events.append({
                    "date": inv.document_date, "type": "invoice",
                    "document_no": inv.document_no, "description": f"فاکتور خرید {inv.document_no}",
                    "debit": 0, "credit": int(inv.total or 0), "reference_id": inv.id,
                })
                payments = s.query(CommercialPayment).filter(
                    CommercialPayment.document_id == inv.id,
                    CommercialPayment.payment_type == "Payment",
                ).order_by(CommercialPayment.paid_at.asc(), CommercialPayment.id.asc()).all()
                for payment in payments:
                    events.append({
                        "date": payment.paid_at, "type": "payment",
                        "document_no": inv.document_no,
                        "description": f"پرداخت بابت {inv.document_no} ({payment.method})",
                        "debit": int(payment.amount or 0), "credit": 0, "reference_id": payment.id,
                    })

            notes = s.query(CommercialDocument).filter(
                CommercialDocument.partner_id == partner.id,
                CommercialDocument.document_type == "PurchaseDebitNote",
            ).order_by(CommercialDocument.document_date.asc(), CommercialDocument.id.asc()).all()
            for note in notes:
                events.append({
                    "date": note.document_date, "type": "debit_note",
                    "document_no": note.document_no,
                    "description": f"بدهکارنامه تأمین‌کننده {note.document_no}",
                    "debit": int(note.total or 0), "credit": 0, "reference_id": note.id,
                })
                refunds = s.query(CommercialPayment).filter(
                    CommercialPayment.document_id == note.id,
                    CommercialPayment.payment_type == "Refund",
                ).order_by(CommercialPayment.paid_at.asc(), CommercialPayment.id.asc()).all()
                for payment in refunds:
                    events.append({
                        "date": payment.paid_at, "type": "supplier_refund",
                        "document_no": note.document_no,
                        "description": f"دریافت از تأمین‌کننده بابت {note.document_no} ({payment.method})",
                        "debit": 0, "credit": int(payment.amount or 0), "reference_id": payment.id,
                    })

            events.sort(key=lambda x: (x["date"] or datetime.min, x["reference_id"] or 0))
            balance = 0
            for event in events:
                balance += event["credit"] - event["debit"]
                event["balance"] = balance
            return {"partner": partner, "rows": events[-limit:], "balance": balance}

    def documents(self, doc_type=None):
        with SessionLocal() as s:
            q=s.query(CommercialDocument)
            if doc_type: q=q.filter_by(document_type=doc_type)
            rows=q.order_by(CommercialDocument.id.desc()).limit(500).all(); result=[]
            for d in rows:
                partner=s.get(BusinessPartner,d.partner_id); result.append((d,partner.name if partner else "-",d.total-d.paid_amount))
            return result

    def record_payment(self, document_id, amount, method, reference, actor):
        try: amount=int(amount)
        except (TypeError,ValueError): return False,"مبلغ پرداخت باید عدد صحیح باشد."
        if amount<=0: return False,"مبلغ پرداخت باید مثبت باشد."
        try:
            FiscalPeriodService().ensure_date_open(datetime.utcnow())
        except ValueError as exc:
            return False, str(exc)
        with SessionLocal() as s:
            d=s.get(CommercialDocument,document_id)
            if not d or d.document_type not in ("SalesInvoice","PurchaseInvoice"): return False,"فقط فاکتور فروش یا خرید قابل تسویه است."
            remaining=d.total-d.paid_amount
            if amount>remaining: return False,f"مبلغ از مانده فاکتور بیشتر است. مانده: {remaining:,}"
            d.paid_amount+=amount
            if d.paid_amount==d.total: d.status="Paid"
            payment_type="Receipt" if d.document_type=="SalesInvoice" else "Payment"
            payment = CommercialPayment(document_id=d.id,payment_type=payment_type,amount=amount,method=method,reference=reference.strip(),created_by=actor)
            s.add(payment); s.flush()
            if payment_type == "Receipt":
                payment_lines = [("1000", amount, 0, "دریافت وجه"), ("1100", 0, amount, "کاهش دریافتنی")]
            else:
                payment_lines = [("2000", amount, 0, "کاهش پرداختنی"), ("1000", 0, amount, "پرداخت وجه")]
            self._post_journal(s, "CommercialPayment", payment.id, f"تسویه {d.document_no}", actor, payment_lines)
            s.add(AuditLog(actor=actor,username=actor,action=payment_type.upper(),entity="CommercialDocument",details=f"{d.document_no} amount={amount}")); s.commit()
        return True,"دریافت/پرداخت با موفقیت ثبت شد."

    def summary(self):
        with SessionLocal() as s:
            sales=s.query(func.coalesce(func.sum(CommercialDocument.total),0)).filter(CommercialDocument.document_type=="SalesInvoice").scalar()
            purchases=s.query(func.coalesce(func.sum(CommercialDocument.total),0)).filter(CommercialDocument.document_type=="PurchaseInvoice").scalar()
            receivable=s.query(func.coalesce(func.sum(CommercialDocument.total-CommercialDocument.paid_amount),0)).filter(CommercialDocument.document_type=="SalesInvoice").scalar()
            payable=s.query(func.coalesce(func.sum(CommercialDocument.total-CommercialDocument.paid_amount),0)).filter(CommercialDocument.document_type=="PurchaseInvoice").scalar()
            return {"sales":int(sales or 0),"purchases":int(purchases or 0),"receivable":int(receivable or 0),"payable":int(payable or 0)}
