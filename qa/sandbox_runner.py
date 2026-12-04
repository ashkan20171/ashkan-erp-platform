import json
from datetime import datetime
from app.db.models import SessionLocal, BusinessPartner, Product, Warehouse, StockMovement, FinanceAccount, CommercialDocument, CommercialLine
from app.services.commerce_service import CommerceService
from sqlalchemy import text
from app.db.models import engine

def ensure_accounts(s):
    defaults=[('1000','Cash','Asset'),('1100','Accounts Receivable','Asset'),('1200','Inventory','Asset'),('1300','Purchase Tax','Asset'),('2000','Accounts Payable','Liability'),('2100','Sales Tax','Liability'),('4100','Sales Revenue','Revenue'),('5100','COGS','Expense')]
    for code,name,typ in defaults:
        if not s.query(FinanceAccount).filter_by(code=code).first(): s.add(FinanceAccount(code=code,name=name,account_type=typ,is_active=True))

def seed():
    with SessionLocal() as s:
        ensure_accounts(s)
        customer=s.query(BusinessPartner).filter_by(code='QA-SBX-CUST').first() or BusinessPartner(partner_type='Customer',code='QA-SBX-CUST',name='QA Sandbox Customer',is_active=True)
        supplier=s.query(BusinessPartner).filter_by(code='QA-SBX-SUP').first() or BusinessPartner(partner_type='Supplier',code='QA-SBX-SUP',name='QA Sandbox Supplier',is_active=True)
        if customer.id is None:s.add(customer)
        if supplier.id is None:s.add(supplier)
        product=s.query(Product).filter_by(sku='QA-SBX-SKU').first() or Product(sku='QA-SBX-SKU',name='QA Sandbox Product',sale_price=1000,purchase_price=600,is_active=True)
        wh=s.query(Warehouse).filter_by(code='QA-SBX-WH').first() or Warehouse(code='QA-SBX-WH',name='QA Sandbox Warehouse',is_active=True)
        if product.id is None:s.add(product)
        if wh.id is None:s.add(wh)
        s.flush()
        if not s.query(StockMovement).filter_by(reference='QA-SBX-OPENING').first():
            s.add(StockMovement(product_id=product.id,warehouse_id=wh.id,movement_type='OPENING',quantity=100,unit_cost=600,reference='QA-SBX-OPENING',created_by='qa'))
        s.commit(); return customer.id,supplier.id,product.id,wh.id

def run():
    started=datetime.utcnow().isoformat(timespec='seconds')
    customer_id,supplier_id,product_id,wh_id=seed(); svc=CommerceService(); checks=[]
    # Sales: quote -> order -> invoice -> payment
    ok,msg=svc.create_document('SalesQuote',customer_id,'QA Sandbox Sale',2,1000,actor='qa',product_id=product_id,warehouse_id=wh_id)
    checks.append(('Sales Quote',ok,msg));
    with SessionLocal() as s: quote=s.query(CommercialDocument).filter_by(document_type='SalesQuote').filter(CommercialDocument.notes.like('%QA%')).order_by(CommercialDocument.id.desc()).first(); quote_id=quote.id if quote else None
    ok,msg=svc.create_sales_order_from_quote(quote_id,'qa') if quote_id else (False,'quote missing'); checks.append(('Quote → Sales Order',ok,msg))
    with SessionLocal() as s: order=s.query(CommercialDocument).filter_by(document_type='SalesOrder').filter(CommercialDocument.notes.like(f'%quote_id={quote_id}%')).first(); order_id=order.id if order else None
    ok,msg=svc.convert_sales_order_to_invoice(order_id,'qa') if order_id else (False,'order missing'); checks.append(('Sales Order → Invoice',ok,msg))
    with SessionLocal() as s: inv=s.query(CommercialDocument).filter_by(document_type='SalesInvoice',created_by='qa').order_by(CommercialDocument.id.desc()).first(); inv_id=inv.id if inv else None; inv_total=inv.total if inv else 0
    ok,msg=svc.record_payment(inv_id,inv_total,'Sandbox','QA-SBX-PAY','qa') if inv_id else (False,'invoice missing'); checks.append(('Invoice → Payment',ok,msg))
    # Purchase invoice -> payable -> payment
    ok,msg=svc.create_document('PurchaseInvoice',supplier_id,'QA Sandbox Purchase',1,600,actor='qa',product_id=product_id,warehouse_id=wh_id); checks.append(('Purchase Invoice',ok,msg))
    with SessionLocal() as s: pinv=s.query(CommercialDocument).filter_by(document_type='PurchaseInvoice',created_by='qa').order_by(CommercialDocument.id.desc()).first(); pinv_id=pinv.id if pinv else None; pinv_total=pinv.total if pinv else 0
    ok,msg=svc.record_payment(pinv_id,pinv_total,'Sandbox','QA-SBX-SUP-PAY','qa') if pinv_id else (False,'purchase invoice missing'); checks.append(('Purchase Invoice → Payment',ok,msg))
    # rollback safety: create a transaction, insert audit marker, rollback and verify absence
    with engine.begin() as conn:
        before=conn.execute(text("SELECT COUNT(*) FROM commercial_documents WHERE notes LIKE '%QA-SBX-ROLLBACK%'" )).scalar()
    with engine.connect() as conn:
        tx=conn.begin(); conn.execute(text("INSERT INTO commercial_documents (document_no,document_type,partner_id,status,subtotal,discount,tax,total,paid_amount,notes,created_by) VALUES ('QA-SBX-ROLLBACK','SalesOrder',:p,'Draft',0,0,0,0,0,'QA-SBX-ROLLBACK','qa')"),{'p':customer_id}); tx.rollback()
    with engine.begin() as conn: after=conn.execute(text("SELECT COUNT(*) FROM commercial_documents WHERE notes LIKE '%QA-SBX-ROLLBACK%'" )).scalar()
    checks.append(('Transaction Rollback', before==after, f'before={before}, after={after}'))
    passed=sum(1 for _,ok,_ in checks if ok); failed=len(checks)-passed
    return {'status':'PASS' if failed==0 else 'FAIL','score':round(passed/len(checks)*100),'checks':[{'name':n,'status':'PASS' if ok else 'FAIL','details':d} for n,ok,d in checks],'passed':passed,'failed':failed,'checked_at':started,'non_destructive':True,'sandbox_only':True}

if __name__=='__main__': print(json.dumps(run(),ensure_ascii=False))
