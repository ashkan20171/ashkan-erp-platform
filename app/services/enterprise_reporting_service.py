from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import func, or_
from app.db.models import (
    SessionLocal, EnterpriseReportTemplate, EnterpriseReportRun, EnterpriseReportSchedule,
    CommercialDocument, CommercialPayment, BusinessPartner, JournalEntry, JournalLine,
    FinanceAccount, TreasuryTransaction, Product, StockMovement, CRMOpportunity,
    Project, ProjectRevenueEntry, ProjectCostEntry, AuditLog
)
from app.services.report_export_service import ReportExportService

class EnterpriseReportingService:
    def __init__(self):
        self.exporter = ReportExportService()

    def templates(self):
        with SessionLocal() as s:
            return s.query(EnterpriseReportTemplate).filter_by(active=True).order_by(EnterpriseReportTemplate.category, EnterpriseReportTemplate.name).all()

    def runs(self, limit=30):
        with SessionLocal() as s:
            rows=s.query(EnterpriseReportRun).order_by(EnterpriseReportRun.id.desc()).limit(limit).all()
            return [(r.id,r.run_no,r.template_id,r.period_days,r.output_format,r.status,r.row_count,r.file_path,r.completed_at) for r in rows]

    def schedules(self):
        with SessionLocal() as s:
            return s.query(EnterpriseReportSchedule).order_by(EnterpriseReportSchedule.id.desc()).all()

    def _sum_commercial(self, s, days, doc_types):
        since=datetime.utcnow()-timedelta(days=days)
        q=s.query(func.coalesce(func.sum(CommercialDocument.subtotal),0)).filter(CommercialDocument.document_date>=since)
        if doc_types: q=q.filter(CommercialDocument.document_type.in_(doc_types))
        return int(q.scalar() or 0)

    def data(self, code, days=30):
        with SessionLocal() as s:
            since=datetime.utcnow()-timedelta(days=days)
            if code=="FIN-PERF":
                revenue=self._sum_commercial(s,days,["SalesInvoice"])
                purchases=self._sum_commercial(s,days,["PurchaseInvoice","PurchaseOrder"])
                journal_count=s.query(JournalEntry).filter(JournalEntry.entry_date>=since).count()
                return [("Revenue",revenue),("Purchases",purchases),("Gross Proxy",revenue-purchases),("Journal Entries",journal_count)]
            if code=="SALES-PERF":
                q=s.query(CommercialDocument).filter(CommercialDocument.document_date>=since, CommercialDocument.document_type.in_(["SalesInvoice","SalesOrder","SalesQuote"]))
                return [(d.document_no,d.document_type,d.document_date.strftime("%Y-%m-%d"),d.status,d.subtotal) for d in q.order_by(CommercialDocument.document_date.desc()).all()]
            if code=="AR-AGING":
                docs=s.query(CommercialDocument,BusinessPartner).join(BusinessPartner,BusinessPartner.id==CommercialDocument.partner_id).filter(CommercialDocument.document_type=="SalesInvoice").all()
                rows=[]
                for d,p in docs:
                    due=d.due_date or d.document_date
                    overdue=max(0,(datetime.utcnow()-due).days)
                    if overdue>0 or d.status not in ("Paid","Cancelled"):
                        rows.append((p.name,d.document_no,d.due_date.strftime("%Y-%m-%d") if d.due_date else "",overdue,d.subtotal,d.status))
                return rows
            if code=="AP-AGING":
                docs=s.query(CommercialDocument,BusinessPartner).join(BusinessPartner,BusinessPartner.id==CommercialDocument.partner_id).filter(CommercialDocument.document_type.in_(["PurchaseInvoice","PurchaseOrder"])).all()
                rows=[]
                for d,p in docs:
                    due=d.due_date or d.document_date
                    overdue=max(0,(datetime.utcnow()-due).days)
                    if overdue>0 or d.status not in ("Paid","Cancelled"):
                        rows.append((p.name,d.document_no,d.due_date.strftime("%Y-%m-%d") if d.due_date else "",overdue,d.subtotal,d.status))
                return rows
            if code=="INV-HEALTH":
                movements=s.query(StockMovement).filter(StockMovement.created_at>=since).all()
                by_product={}
                for m in movements:
                    by_product[m.product_id]=by_product.get(m.product_id,0)+(m.quantity if getattr(m,'movement_type','') in ('IN','Receipt','Purchase','Production') else -m.quantity)
                products={p.id:p.name for p in s.query(Product).all()}
                return [(pid,products.get(pid,f"Product {pid}"),qty) for pid,qty in sorted(by_product.items(), key=lambda x:x[1])]
            if code=="CRM-PIPE":
                opps=s.query(CRMOpportunity).order_by(CRMOpportunity.id.desc()).all()
                return [(o.id,getattr(o,'title',''),getattr(o,'stage',''),getattr(o,'amount',0),getattr(o,'probability',0)) for o in opps]
            if code=="PROJECT-PROFIT":
                projects=s.query(Project).all(); rows=[]
                for p in projects:
                    rev=int(s.query(func.coalesce(func.sum(ProjectRevenueEntry.amount),0)).filter(ProjectRevenueEntry.project_id==p.id).scalar() or 0)
                    cost=int(s.query(func.coalesce(func.sum(ProjectCostEntry.amount),0)).filter(ProjectCostEntry.project_id==p.id).scalar() or 0)
                    rows.append((p.code,p.name,rev,cost,rev-cost))
                return rows
            # EXECUTIVE
            revenue=self._sum_commercial(s,days,["SalesInvoice"])
            purchases=self._sum_commercial(s,days,["PurchaseInvoice","PurchaseOrder"])
            cash=int(s.query(func.coalesce(func.sum(TreasuryTransaction.amount),0)).filter(TreasuryTransaction.transaction_date>=since).scalar() or 0)
            open_sales=s.query(CommercialDocument).filter(CommercialDocument.document_type=="SalesInvoice",CommercialDocument.status.notin_(["Paid","Cancelled"])).count()
            opp_count=s.query(CRMOpportunity).count()
            return [("Revenue",revenue),("Purchases",purchases),("Gross Proxy",revenue-purchases),("Treasury Flow",cash),("Open AR Documents",open_sales),("CRM Opportunities",opp_count)]

    def run(self, code, days, output_format, actor, output_dir="reports"):
        Path(output_dir).mkdir(parents=True,exist_ok=True)
        tpl=next((x for x in self.templates() if x.code==code),None)
        if not tpl: raise ValueError("Report template not found")
        rows=self.data(code,days)
        headers={
            "FIN-PERF":["Metric","Value"],"SALES-PERF":["Document No","Type","Date","Status","Amount"],
            "AR-AGING":["Customer","Document","Due Date","Overdue Days","Amount","Status"],
            "AP-AGING":["Supplier","Document","Due Date","Overdue Days","Amount","Status"],
            "INV-HEALTH":["Product ID","Product","Net Movement"],"CRM-PIPE":["ID","Title","Stage","Amount","Probability"],
            "PROJECT-PROFIT":["Code","Project","Revenue","Cost","Margin"],"EXECUTIVE":["KPI","Value"]
        }[code]
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
        ext="csv" if output_format.upper()=="CSV" else "pdf"
        path=Path(output_dir)/f"{code}_{stamp}.{ext}"
        if ext=="csv": self.exporter.export_csv(path,headers,rows)
        else: self.exporter.export_pdf(path,tpl.name,headers,rows,rtl=True)
        with SessionLocal() as s:
            r=EnterpriseReportRun(template_id=tpl.id,run_no=f"RPT-{stamp}-{tpl.id}",period_days=days,output_format=output_format.upper(),status="Completed",row_count=len(rows),file_path=str(path),completed_at=datetime.utcnow(),created_by=actor)
            s.add(r); s.add(AuditLog(actor=actor,action="enterprise_report.run",entity="EnterpriseReportRun",details=f"{code}|{output_format}|{days}|rows={len(rows)}")); s.commit()
        return path,len(rows)

    def scan_due_schedules(self, actor):
        now=datetime.utcnow(); processed=0; generated=[]
        with SessionLocal() as s:
            due=s.query(EnterpriseReportSchedule).filter(EnterpriseReportSchedule.active==True, EnterpriseReportSchedule.next_run_at<=now).all()
            for item in due:
                tpl=s.query(EnterpriseReportTemplate).filter_by(id=item.template_id).first()
                if not tpl: continue
                try:
                    path,count=self.run(tpl.code,30,item.output_format,actor)
                    generated.append((tpl.code,str(path),count))
                    item.next_run_at=now+timedelta(minutes=max(1,item.frequency_minutes)); processed+=1
                except Exception:
                    item.next_run_at=now+timedelta(minutes=max(1,item.frequency_minutes))
            s.commit()
        return generated

    def schedule(self, code, minutes, output_format, recipients, actor):
        with SessionLocal() as s:
            tpl=s.query(EnterpriseReportTemplate).filter_by(code=code).first()
            if not tpl: raise ValueError("Report template not found")
            x=EnterpriseReportSchedule(template_id=tpl.id,frequency_minutes=max(1,int(minutes)),output_format=output_format.upper(),recipients=recipients,next_run_at=datetime.utcnow()+timedelta(minutes=max(1,int(minutes))),created_by=actor)
            s.add(x); s.add(AuditLog(actor=actor,action="enterprise_report.schedule",entity="EnterpriseReportSchedule",details=f"{code}|{minutes}|{output_format}")); s.commit()
            return x.id
