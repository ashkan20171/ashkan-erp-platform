from types import SimpleNamespace
from app.db.models import SessionLocal, SalesCampaign, SalesQuote, SalesForecast

class SalesMarketingService:
    def create_campaign(self, name, channel, budget=0, target_sales=0):
        if not (name or "").strip(): return False, "نام کمپین الزامی است."
        with SessionLocal() as s:
            s.add(SalesCampaign(name=name.strip(), channel=channel, budget=max(0,int(budget or 0)), target_sales=max(0,int(target_sales or 0))))
            s.commit()
        return True, "کمپین ثبت شد."

    def list_campaigns(self):
        with SessionLocal() as s:
            rows=s.query(SalesCampaign).order_by(SalesCampaign.created_at.desc()).all()
            return [SimpleNamespace(id=x.id,name=x.name,channel=x.channel,budget=x.budget,target_sales=x.target_sales,lead_count=0,sales_amount=0) for x in rows]

    def create_quote(self, title, partner_name, amount=0, status="پیش‌نویس"):
        if not (title or "").strip(): return False, "عنوان پیشنهاد قیمت الزامی است."
        with SessionLocal() as s:
            s.add(SalesQuote(title=title.strip(),partner_name=(partner_name or "").strip(),amount=max(0,int(amount or 0)),status=status))
            s.commit()
        return True, "پیشنهاد قیمت ثبت شد."

    def list_quotes(self):
        with SessionLocal() as s:
            return s.query(SalesQuote).order_by(SalesQuote.created_at.desc()).all()

    def forecast(self):
        with SessionLocal() as s:
            rows=s.query(SalesForecast).order_by(SalesForecast.month.asc()).all()
            out=[]
            for x in rows:
                attainment=(x.actual/x.forecast*100) if x.forecast else 0
                status="محقق‌شده" if attainment>=100 else ("نزدیک به هدف" if attainment>=80 else "نیازمند پیگیری")
                out.append(SimpleNamespace(month=x.month,forecast=x.forecast,actual=x.actual,variance=x.actual-x.forecast,attainment=attainment,status=status))
            return out
