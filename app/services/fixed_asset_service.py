from datetime import datetime
from sqlalchemy import func
from app.db.models import SessionLocal, FixedAsset, AssetDepreciation, FinanceAccount, JournalEntry, JournalLine, AuditLog
from app.services.fiscal_period_service import FiscalPeriodService


class FixedAssetService:
    """Fixed-asset register and monthly depreciation; integer Rial amounts."""
    METHODS = ("StraightLine", "DecliningBalance")

    def create_asset(self, code, name, category, acquisition_date, cost, salvage,
                     life_months, method, department, location, actor, notes=""):
        try:
            cost, salvage, life_months = int(cost), int(salvage), int(life_months)
            acquired = datetime.strptime(acquisition_date, "%Y-%m-%d")
        except (TypeError, ValueError):
            return False, "تاریخ باید میلادی YYYY-MM-DD و مبالغ و عمر مفید عدد معتبر باشند."
        code, name = code.strip(), name.strip()
        if not code or not name or cost <= 0 or salvage < 0 or salvage >= cost or life_months <= 0:
            return False, "کد و نام، بهای مثبت، ارزش اسقاط کمتر از بهای تمام‌شده و عمر مفید معتبر الزامی است."
        if method not in self.METHODS:
            return False, "روش استهلاک نامعتبر است."
        with SessionLocal() as s:
            if s.query(FixedAsset).filter_by(asset_code=code).first():
                return False, "کد دارایی تکراری است."
            obj = FixedAsset(asset_code=code, name=name, category=category.strip() or "سایر",
                acquisition_date=acquired, acquisition_cost=cost, salvage_value=salvage,
                useful_life_months=life_months, depreciation_method=method,
                department=department.strip() or "عمومی", location=location.strip(),
                notes=notes.strip(), created_by=actor)
            s.add(obj)
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_FIXED_ASSET",
                entity="FixedAsset", details=f"{code} | {name} | {cost}"))
            s.commit()
            return True, "دارایی ثابت با موفقیت ثبت شد."

    def list_assets(self):
        with SessionLocal() as s:
            result = []
            for asset in s.query(FixedAsset).order_by(FixedAsset.id.desc()).all():
                accumulated = int(s.query(func.coalesce(func.sum(AssetDepreciation.amount), 0))
                                  .filter_by(asset_id=asset.id).scalar() or 0)
                book = max(asset.salvage_value, asset.acquisition_cost - accumulated)
                result.append((asset, accumulated, book))
            return result

    @staticmethod
    def _period_months(acquired, period_key):
        try:
            year, month = map(int, period_key.split("-"))
            period = datetime(year, month, 1)
        except (TypeError, ValueError):
            raise ValueError("دوره باید به شکل YYYY-MM باشد.")
        if period < datetime(acquired.year, acquired.month, 1):
            raise ValueError("دوره استهلاک نمی‌تواند قبل از تاریخ تحصیل دارایی باشد.")
        return (year - acquired.year) * 12 + month - acquired.month + 1

    def post_monthly_depreciation(self, period_key, actor):
        try:
            datetime.strptime(period_key + "-01", "%Y-%m-%d")
            FiscalPeriodService().ensure_date_open(datetime.strptime(period_key + "-01", "%Y-%m-%d"))
        except ValueError as exc:
            return False, str(exc)
        posted, skipped = 0, 0
        with SessionLocal() as s:
            expense = s.query(FinanceAccount).filter_by(code="5200").first()
            if not expense:
                expense = FinanceAccount(code="5200", name="هزینه استهلاک", account_type="Expense")
                s.add(expense)
            accumulated_account = s.query(FinanceAccount).filter_by(code="1500").first()
            if not accumulated_account:
                accumulated_account = FinanceAccount(code="1500", name="استهلاک انباشته دارایی‌ها", account_type="Asset")
                s.add(accumulated_account)
            s.flush()
            for asset in s.query(FixedAsset).filter_by(status="Active").all():
                if s.query(AssetDepreciation).filter_by(asset_id=asset.id, period_key=period_key).first():
                    skipped += 1
                    continue
                elapsed = self._period_months(asset.acquisition_date, period_key)
                if elapsed > asset.useful_life_months:
                    continue
                depreciable = asset.acquisition_cost - asset.salvage_value
                if asset.depreciation_method == "StraightLine":
                    amount = depreciable // asset.useful_life_months
                else:
                    # Double-declining balance, capped at salvage value.
                    rate = min(2 / asset.useful_life_months, 1.0)
                    book_before = asset.acquisition_cost
                    previous = (s.query(func.coalesce(func.sum(AssetDepreciation.amount), 0))
                                .filter_by(asset_id=asset.id).scalar() or 0)
                    book_before -= int(previous)
                    amount = int(book_before * rate)
                accumulated = int(s.query(func.coalesce(func.sum(AssetDepreciation.amount), 0))
                                  .filter_by(asset_id=asset.id).scalar() or 0)
                amount = min(max(0, int(amount)), max(0, depreciable - accumulated))
                if amount <= 0:
                    continue
                try:
                    entry_date = datetime.strptime(period_key + "-01", "%Y-%m-%d")
                    FiscalPeriodService().ensure_date_open(entry_date)
                except ValueError as exc:
                    s.rollback()
                    return False, str(exc)
                entry = JournalEntry(entry_no=f"DEP-{asset.id}-{period_key}",
                    entry_date=entry_date, description=f"استهلاک ماهانه دارایی {asset.asset_code}",
                    status="Posted", created_by=actor, source_type="AssetDepreciation", source_id=asset.id * 100000 + int(period_key.replace("-", "")))
                s.add(entry)
                s.flush()
                s.add_all([
                    JournalLine(entry_id=entry.id, account_id=expense.id, debit=amount, credit=0, memo="هزینه استهلاک"),
                    JournalLine(entry_id=entry.id, account_id=accumulated_account.id, debit=0, credit=amount, memo="استهلاک انباشته"),
                ])
                s.add(AssetDepreciation(asset_id=asset.id, period_key=period_key,
                    amount=amount, journal_entry_id=entry.id, created_by=actor))
                s.add(AuditLog(actor=actor, username=actor, action="POST_ASSET_DEPRECIATION",
                    entity="FixedAsset", details=f"{asset.asset_code} | {period_key} | {amount}"))
                posted += 1
            s.commit()
        return True, f"استهلاک {posted} دارایی ثبت شد؛ {skipped} مورد قبلاً ثبت شده بود."

    def transfer_asset(self, asset_id, department, location, actor):
        with SessionLocal() as s:
            asset = s.get(FixedAsset, int(asset_id))
            if not asset or asset.status != "Active":
                return False, "دارایی فعال پیدا نشد."
            old = f"{asset.department} / {asset.location}"
            asset.department, asset.location = department.strip(), location.strip()
            s.add(AuditLog(actor=actor, username=actor, action="TRANSFER_FIXED_ASSET",
                entity="FixedAsset", details=f"{asset.asset_code}: {old} -> {department} / {location}"))
            s.commit()
            return True, "محل و واحد دارایی به‌روزرسانی شد."

    def change_status(self, asset_id, status, actor):
        if status not in ("Active", "Disposed", "Retired"):
            return False, "وضعیت نامعتبر است."
        with SessionLocal() as s:
            asset = s.get(FixedAsset, int(asset_id))
            if not asset:
                return False, "دارایی پیدا نشد."
            asset.status = status
            s.add(AuditLog(actor=actor, username=actor, action="CHANGE_FIXED_ASSET_STATUS",
                entity="FixedAsset", details=f"{asset.asset_code} -> {status}"))
            s.commit()
            return True, "وضعیت دارایی تغییر کرد."
