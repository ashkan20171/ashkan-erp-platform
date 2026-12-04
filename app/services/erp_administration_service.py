import json
from datetime import datetime
from pathlib import Path
from sqlalchemy import inspect, text
from app.core.config import DB_PATH, DATA_DIR, BACKUP_DIR
from app.db.models import SessionLocal, SystemSetting, AuditLog, Base, engine
from app.core.erp_modules import ERP_MODULES

class ERPAdministrationService:
    def settings(self, prefix=None):
        with SessionLocal() as s:
            q=s.query(SystemSetting).order_by(SystemSetting.key)
            if prefix:
                q=q.filter(SystemSetting.key.like(prefix + "%"))
            return q.all()

    def set_setting(self, key, value, actor="system"):
        key=(key or "").strip(); value="" if value is None else str(value)
        if not key:
            return False, "کلید تنظیمات الزامی است."
        with SessionLocal() as s:
            item=s.query(SystemSetting).filter_by(key=key).first()
            if not item:
                item=SystemSetting(key=key); s.add(item)
            item.value=value
            s.add(AuditLog(actor=actor, username=actor, action="ERP_ADMIN_SET_SETTING", entity="SystemSetting", details=f"{key}={value}"))
            s.commit()
        return True, "تنظیم ذخیره شد."

    def feature_flags(self):
        return self.settings("feature.")

    def set_feature(self, module_key, enabled, actor="system"):
        return self.set_setting(f"feature.{module_key}", "1" if enabled else "0", actor)

    def numbering_rules(self):
        return self.settings("numbering.")

    def set_numbering(self, document_key, prefix, actor="system"):
        return self.set_setting(f"numbering.{document_key}", prefix, actor)

    def modules(self):
        flags={x.key.removeprefix("feature."): x.value for x in self.feature_flags()}
        out=[]
        for en,fa,status,key in ERP_MODULES:
            enabled=flags.get(key, "1" if status=="فعال" else "0") == "1"
            out.append({"key":key,"name_en":en,"name_fa":fa,"status":status,"enabled":enabled})
        return out

    def diagnostics(self):
        inspector=inspect(engine)
        tables=inspector.get_table_names()
        missing=[]
        for table in Base.metadata.sorted_tables:
            if table.name not in tables:
                missing.append(table.name)
        db_size=Path(DB_PATH).stat().st_size if Path(DB_PATH).exists() else 0
        with SessionLocal() as s:
            settings=s.query(SystemSetting).count()
            audit=s.query(AuditLog).count()
        return {"database": "OK" if not missing else "MISSING TABLES", "table_count":len(tables), "orm_tables":len(Base.metadata.tables), "missing_tables":len(missing), "db_size_mb":round(db_size/1024/1024,2), "settings":settings, "audit_rows":audit, "backup_dir":str(BACKUP_DIR), "missing":missing}

    def integrity_checks(self):
        checks=[]
        with engine.connect() as conn:
            for table, column in [("users","role_id"),("role_permissions","role_id"),("role_permissions","permission_id")]:
                try:
                    count=conn.execute(text(f'SELECT COUNT(*) FROM "{table}" WHERE "{column}" IS NULL')).scalar()
                    checks.append((f"{table}.{column} بدون مقدار", "OK" if not count else f"{count} مورد"))
                except Exception as exc:
                    checks.append((f"{table}.{column}", f"ERROR: {exc}"))
        return checks

    def configuration_export(self, actor="system"):
        rows=self.settings()
        payload={"exported_at":datetime.utcnow().isoformat(),"settings":{x.key:x.value for x in rows},"modules":self.modules()}
        target=DATA_DIR / f"ashkanerp_config_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        target.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
        with SessionLocal() as s:
            s.add(AuditLog(actor=actor, username=actor, action="ERP_ADMIN_CONFIG_EXPORT", entity="ERPConfiguration", details=str(target)))
            s.commit()
        return target

    def seed_defaults(self, actor="system"):
        defaults={
            "system.locale":"fa-IR", "system.currency":"IRR", "system.date_format":"Jalali",
            "system.session_timeout_minutes":"30", "system.maintenance_mode":"0",
            "numbering.sales_invoice":"SI-{YYYY}-{000000}", "numbering.purchase_invoice":"PI-{YYYY}-{000000}",
            "numbering.sales_order":"SO-{YYYY}-{000000}", "numbering.purchase_order":"PO-{YYYY}-{000000}",
            "numbering.journal":"JE-{YYYY}-{000000}",
        }
        for key,value in defaults.items():
            with SessionLocal() as s:
                if not s.query(SystemSetting).filter_by(key=key).first():
                    s.add(SystemSetting(key=key,value=value))
                    s.add(AuditLog(actor=actor,username=actor,action="ERP_ADMIN_SEED_SETTING",entity="SystemSetting",details=f"{key}={value}"))
                    s.commit()
