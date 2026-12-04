from datetime import datetime, timedelta
from math import ceil, sqrt
import secrets
from sqlalchemy import func
from app.db.models import SessionLocal, Product, Warehouse, StockMovement, StockReservation, DemandHistory, DemandForecast, SafetyStockPolicy, SupplyPlan, ReplenishmentPlan, AuditLog

class PlanningService:
    def products(self):
        with SessionLocal() as s:
            return s.query(Product).filter_by(is_active=True).order_by(Product.sku).all()

    def warehouses(self):
        with SessionLocal() as s:
            return s.query(Warehouse).filter_by(is_active=True).order_by(Warehouse.code).all()

    def _demand_from_movements(self, product_id, warehouse_id, start, end):
        with SessionLocal() as s:
            q=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter(
                StockMovement.product_id==product_id,
                StockMovement.created_at>=start,
                StockMovement.created_at<end,
                StockMovement.movement_type.in_(["ISSUE"])
            )
            if warehouse_id is not None: q=q.filter(StockMovement.warehouse_id==warehouse_id)
            return int(q.scalar() or 0)

    def demand_history(self, product_id=None, warehouse_id=None, periods=12):
        end=datetime.utcnow(); rows=[]
        for i in range(periods,0,-1):
            start=end-timedelta(days=30); period_end=end
            if product_id:
                with SessionLocal() as s:
                    q=s.query(func.coalesce(func.sum(DemandHistory.demand_qty),0)).filter(DemandHistory.product_id==product_id,DemandHistory.period_start>=start,DemandHistory.period_end<=period_end)
                    if warehouse_id is not None:q=q.filter(DemandHistory.warehouse_id==warehouse_id)
                    qty=int(q.scalar() or 0)
                if qty==0: qty=self._demand_from_movements(product_id,warehouse_id,start,period_end)
            else: qty=0
            rows.append({"period_start":start,"period_end":period_end,"demand_qty":qty})
            end=start
        return rows

    def record_demand(self, product_id, warehouse_id, period_start, period_end, qty, source="Manual", reference="", actor="system"):
        try: qty=int(qty)
        except: return False,"تقاضا باید عدد صحیح باشد."
        if qty<0 or period_end<=period_start:return False,"بازه یا مقدار تقاضا معتبر نیست."
        with SessionLocal() as s:
            if not s.get(Product,product_id): return False,"کالا معتبر نیست."
            s.add(DemandHistory(product_id=product_id,warehouse_id=warehouse_id,period_start=period_start,period_end=period_end,demand_qty=qty,source=source,reference=reference,created_at=datetime.utcnow()))
            s.add(AuditLog(actor=actor,username=actor,action="DEMAND_HISTORY_CREATE",entity="DemandHistory",details=f"product={product_id} qty={qty}"))
            s.commit()
        return True,"سابقه تقاضا ثبت شد."

    def forecast_product(self, product_id, warehouse_id=None, periods=3, history_periods=6, method="Weighted Moving Average"):
        hist=self.demand_history(product_id,warehouse_id,history_periods)
        values=[x["demand_qty"] for x in hist]
        if not values:return []
        if method=="Moving Average": base=sum(values)/len(values)
        elif method=="Weighted Moving Average":
            weights=list(range(1,len(values)+1)); base=sum(v*w for v,w in zip(values,weights))/sum(weights)
        else: base=values[-1]
        avg=sum(values)/len(values); variance=sum((v-avg)**2 for v in values)/len(values); cv=(sqrt(variance)/avg) if avg else 1
        confidence=max(50,min(98,int(95-(cv*30))))
        out=[]; start=datetime.utcnow().replace(hour=0,minute=0,second=0,microsecond=0)
        for i in range(periods):
            ps=start+timedelta(days=30*i); pe=ps+timedelta(days=30)
            qty=max(0,int(round(base)))
            out.append({"period_start":ps,"period_end":pe,"forecast_qty":qty,"method":method,"confidence_pct":confidence})
        return out

    def save_forecast(self, product_id, warehouse_id=None, periods=3, history_periods=6, method="Weighted Moving Average", actor="system"):
        rows=self.forecast_product(product_id,warehouse_id,periods,history_periods,method)
        with SessionLocal() as s:
            for x in rows:
                s.add(DemandForecast(product_id=product_id,warehouse_id=warehouse_id,period_start=x["period_start"],period_end=x["period_end"],forecast_qty=x["forecast_qty"],method=x["method"],confidence_pct=x["confidence_pct"]))
            s.add(AuditLog(actor=actor,username=actor,action="DEMAND_FORECAST_GENERATE",entity="DemandForecast",details=f"product={product_id} periods={periods}")); s.commit()
        return rows

    def _policy(self,s,product_id,warehouse_id,avg_demand):
        p=s.query(SafetyStockPolicy).filter_by(product_id=product_id,warehouse_id=warehouse_id).first()
        if not p:
            p=SafetyStockPolicy(product_id=product_id,warehouse_id=warehouse_id); s.add(p); s.flush()
        lead=max(1,p.lead_time_days); daily=avg_demand/30; safety=p.safety_stock_qty or int(round(daily*lead*max(0,(p.service_level_pct-80)/20)*0.25)); reorder=max(p.reorder_point_qty,int(round(daily*lead+safety)))
        return p,safety,reorder

    def build_supply_plan(self, warehouse_id=None, horizon_days=30, history_periods=6, actor="system", persist=True):
        products=self.products(); plans=[]
        with SessionLocal() as s:
            whs=[s.get(Warehouse,warehouse_id)] if warehouse_id else s.query(Warehouse).filter_by(is_active=True).all()
            for w in whs:
                if not w: continue
                for p in products:
                    hist=self.demand_history(p.id,w.id,history_periods); vals=[x["demand_qty"] for x in hist]; avg=sum(vals)/len(vals) if vals else 0
                    forecasts=self.forecast_product(p.id,w.id,max(1,ceil(horizon_days/30)),history_periods)
                    forecast_qty=sum(x["forecast_qty"] for x in forecasts)
                    on_hand=self._balance(s,p.id,w.id); reserved=self._reserved(s,p.id,w.id); available=max(0,on_hand-reserved)
                    pol,safety,reorder=self._policy(s,p.id,w.id,avg)
                    net=max(0,forecast_qty+safety-available); multiple=max(1,pol.order_multiple); suggested=max(pol.min_order_qty,ceil(net/multiple)*multiple) if net else 0
                    purchase=suggested; production=0
                    source="Forecast" if forecast_qty else "Reorder Point"
                    plan=SupplyPlan(plan_no=f"SP-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}-{p.id}-{w.id}-{secrets.token_hex(2)}",product_id=p.id,warehouse_id=w.id,forecast_qty=forecast_qty,on_hand_qty=on_hand,reserved_qty=reserved,safety_stock_qty=safety,net_requirement_qty=net,suggested_purchase_qty=purchase,suggested_production_qty=production,source=source,status="Proposed")
                    if persist: s.add(plan)
                    plans.append((p,w,plan,reorder))
            if persist: s.commit()
        return plans

    def _balance(self,s,pid,wid):
        inc=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=pid,warehouse_id=wid).filter(StockMovement.movement_type.in_(["OPENING","RECEIPT","TRANSFER_IN","RETURN"])).scalar()
        out=s.query(func.coalesce(func.sum(StockMovement.quantity),0)).filter_by(product_id=pid,warehouse_id=wid).filter(StockMovement.movement_type.in_(["ISSUE","TRANSFER_OUT"])).scalar()
        return int(inc or 0)-int(out or 0)
    def _reserved(self,s,pid,wid):
        return int(s.query(func.coalesce(func.sum(StockReservation.quantity),0)).filter_by(product_id=pid,warehouse_id=wid,status="Active").scalar() or 0)

    def dashboard(self, horizon_days=30):
        plans=self.build_supply_plan(horizon_days=horizon_days,persist=False)
        return {"items":len(plans),"forecast":sum(x[2].forecast_qty for x in plans),"net_requirement":sum(x[2].net_requirement_qty for x in plans),"purchase":sum(x[2].suggested_purchase_qty for x in plans),"production":sum(x[2].suggested_production_qty for x in plans),"shortages":sum(1 for x in plans if x[2].net_requirement_qty>0)}
