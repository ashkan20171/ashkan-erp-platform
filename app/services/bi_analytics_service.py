import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import func, case
from app.db.models import (
    SessionLocal, AuditLog, BIAnalyticsSnapshot, CommercialDocument, CommercialLine,
    BusinessPartner, Product, StockMovement, TreasuryAccount, TreasuryTransaction,
    ManufacturingWorkOrder, QualityNonconformance, QualityCAPA, MaintenanceWorkOrder,
    Project, ProjectExpense, ProjectRevenueEntry, CRMOpportunity, ServiceTicket,
    LogisticsShipment, Employee, PayrollRun, SupplyChainException, ProcurementExpectedReceipt,
)


class BIAnalyticsService:
    """Cross-module executive analytics built on the existing ERP transaction model."""

    def _money(self, value):
        return int(value or 0)

    def _sales(self, s, start=None):
        q = s.query(CommercialDocument).filter(CommercialDocument.document_type == "SalesInvoice")
        if start is not None:
            q = q.filter(CommercialDocument.document_date >= start)
        docs = q.all()
        revenue = sum(self._money(x.total) for x in docs if x.status not in ("Cancelled", "Void"))
        outstanding = sum(max(0, self._money(x.total) - self._money(x.paid_amount)) for x in docs if x.status not in ("Cancelled", "Void"))
        return docs, revenue, outstanding

    def _cogs(self, s, docs):
        if not docs:
            return 0
        ids=[d.id for d in docs]
        lines=s.query(CommercialLine).filter(CommercialLine.document_id.in_(ids)).all()
        products={p.id:p for p in s.query(Product).all()}
        return sum(self._money(l.quantity) * self._money(getattr(products.get(l.product_id), "purchase_price", 0)) for l in lines)

    def _inventory_value(self, s):
        rows=s.query(StockMovement.product_id, func.sum(case((StockMovement.movement_type.in_(["OPENING","RECEIPT","RETURN"]), StockMovement.quantity), else_=-StockMovement.quantity))).group_by(StockMovement.product_id).all()
        prices={p.id:self._money(p.purchase_price) for p in s.query(Product).all()}
        return sum(max(0,int(q or 0))*prices.get(pid,0) for pid,q in rows)

    def _cash(self, s):
        accounts=s.query(TreasuryAccount).filter(TreasuryAccount.is_active.is_(True)).all()
        tx=s.query(TreasuryTransaction).all()
        balances={a.id:self._money(a.opening_balance) for a in accounts}
        for t in tx:
            if t.account_id not in balances: continue
            if t.transaction_type in ("Deposit","TransferIn"): balances[t.account_id]+=self._money(t.amount)
            elif t.transaction_type in ("Withdrawal","TransferOut"): balances[t.account_id]-=self._money(t.amount)
            else: balances[t.account_id]+=self._money(t.amount)
        return sum(balances.values())

    def _project_profit(self, s):
        rev=self._money(s.query(func.coalesce(func.sum(ProjectRevenueEntry.amount),0)).filter(ProjectRevenueEntry.status=="Posted").scalar())
        cost=self._money(s.query(func.coalesce(func.sum(ProjectExpense.amount),0)).scalar())
        return rev-cost

    def _trend(self, s, days):
        end=datetime.utcnow(); start=end-timedelta(days=days)
        sales_docs, revenue, _ = self._sales(s,start)
        purchase_q=s.query(CommercialDocument).filter(CommercialDocument.document_type.in_(["PurchaseInvoice","PurchaseOrder"]),CommercialDocument.document_date>=start)
        purchases=sum(self._money(x.total) for x in purchase_q.all() if x.status not in ("Cancelled","Void"))
        return {"period_days":days,"revenue":revenue,"purchases":purchases,"cogs":self._cogs(s,sales_docs)}

    def dashboard(self, period_days=30):
        period_days=max(1,int(period_days or 30)); start=datetime.utcnow()-timedelta(days=period_days)
        with SessionLocal() as s:
            sales_docs,revenue,ar=self._sales(s,start)
            cogs=self._cogs(s,sales_docs); gross_profit=revenue-cogs
            purchase_q=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseInvoice")
            purchases=sum(self._money(x.total) for x in purchase_q.all() if x.status not in ("Cancelled","Void"))
            ap=sum(max(0,self._money(x.total)-self._money(x.paid_amount)) for x in purchase_q.all() if x.status not in ("Cancelled","Void"))
            inv=self._inventory_value(s); cash=self._cash(s)
            opp=s.query(CRMOpportunity).filter(CRMOpportunity.status=="Open").all()
            pipeline=sum(self._money(x.amount) for x in opp); weighted=sum(self._money(x.amount)*max(0,self._money(x.probability))/100 for x in opp)
            prod=s.query(ManufacturingWorkOrder).filter(ManufacturingWorkOrder.planned_start>=start).all()
            produced=sum(self._money(x.produced_qty) for x in prod)
            ncr=s.query(QualityNonconformance).filter(QualityNonconformance.status=="Open").count()
            capa=s.query(QualityCAPA).filter(QualityCAPA.status=="Open").count()
            maint=s.query(MaintenanceWorkOrder).filter(MaintenanceWorkOrder.status.notin_(["Completed","Closed"])).count()
            projects=s.query(Project).filter(Project.status.notin_(["Completed","Closed"])).all()
            project_budget=sum(self._money(x.budget) for x in projects); project_profit=self._project_profit(s)
            tickets=s.query(ServiceTicket).filter(ServiceTicket.status.notin_(["Closed","Resolved"])).count()
            shipments=s.query(LogisticsShipment).filter(LogisticsShipment.status.notin_(["Delivered","Cancelled"])).all()
            delayed=sum(1 for x in shipments if x.estimated_arrival and x.estimated_arrival < datetime.utcnow())
            employees=s.query(Employee).filter(Employee.is_active.is_(True)).count()
            payroll=self._money(s.query(func.coalesce(func.sum(PayrollRun.net_total),0)).scalar())
            exceptions=s.query(SupplyChainException).filter(SupplyChainException.status=="Open").count()
            overdue=s.query(ProcurementExpectedReceipt).filter(ProcurementExpectedReceipt.expected_date.is_not(None),ProcurementExpectedReceipt.expected_date < datetime.utcnow(),ProcurementExpectedReceipt.status.notin_(["Received","Cancelled"]),ProcurementExpectedReceipt.expected_qty>ProcurementExpectedReceipt.received_qty).count()
            margin=(gross_profit/revenue*100) if revenue else 0
            health=max(0,min(100,round(100-(exceptions*4+delayed*5+ncr*3+overdue*4))))
            return {
                "period_days":period_days,"revenue":revenue,"gross_profit":gross_profit,"gross_margin_pct":round(margin,1),
                "ar_outstanding":ar,"ap_outstanding":ap,"cash_position":cash,"inventory_value":inv,
                "procurement_spend":purchases,"crm_pipeline":pipeline,"crm_weighted_pipeline":int(weighted),
                "production_output":produced,"open_ncr":ncr,"open_capa":capa,"maintenance_open":maint,
                "project_budget":project_budget,"project_profit":project_profit,"service_open_tickets":tickets,
                "active_shipments":len(shipments),"delayed_shipments":delayed,"active_employees":employees,
                "payroll_net_total":payroll,"supply_exceptions":exceptions,"overdue_receipts":overdue,"health_score":health,
            }

    def trends(self):
        with SessionLocal() as s:
            return [self._trend(s,d) for d in (7,30,90)]

    def module_health(self):
        d=self.dashboard(30)
        return [
            ("Finance",100 if d["ar_outstanding"]+d["ap_outstanding"]>=0 else 0, f"AR {d['ar_outstanding']:,} | AP {d['ap_outstanding']:,}"),
            ("Commercial",100 if d["revenue"]>=0 else 0, f"Revenue {d['revenue']:,} | Margin {d['gross_margin_pct']}%"),
            ("Supply Chain",max(0,100-d["supply_exceptions"]*5-d["overdue_receipts"]*5), f"Exceptions {d['supply_exceptions']} | Overdue {d['overdue_receipts']}"),
            ("Quality",max(0,100-d["open_ncr"]*5-d["open_capa"]*3), f"NCR {d['open_ncr']} | CAPA {d['open_capa']}"),
            ("Logistics",max(0,100-d["delayed_shipments"]*8), f"Delayed {d['delayed_shipments']} / Active {d['active_shipments']}"),
            ("Service",max(0,100-d["service_open_tickets"]*2), f"Open tickets {d['service_open_tickets']}"),
            ("Maintenance",max(0,100-d["maintenance_open"]*3), f"Open work orders {d['maintenance_open']}"),
            ("CRM",100 if d["crm_pipeline"]>=0 else 0, f"Pipeline {d['crm_pipeline']:,} | Weighted {d['crm_weighted_pipeline']:,}"),
        ]

    def snapshot(self, actor, period_days=30):
        metrics=self.dashboard(period_days); no=f"BI-{datetime.utcnow():%Y%m%d%H%M%S}"
        with SessionLocal() as s:
            s.add(BIAnalyticsSnapshot(snapshot_no=no,period_days=int(period_days),metrics_json=json.dumps(metrics,ensure_ascii=False),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_BI_ANALYTICS_SNAPSHOT",entity="BIAnalyticsSnapshot",details=no))
            s.commit()
        return no

    def snapshots(self):
        with SessionLocal() as s:
            return s.query(BIAnalyticsSnapshot).order_by(BIAnalyticsSnapshot.id.desc()).limit(50).all()

    def export_csv(self, path, period_days=30):
        d=self.dashboard(period_days)
        rows=[(k,v) for k,v in d.items()]
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        with open(path,"w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f); w.writerow(["KPI","Value"]); w.writerows(rows)
        return path
