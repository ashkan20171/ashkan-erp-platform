from app.core.erp_modules import ERP_MODULES

class ERPModuleService:
    def modules(self):
        return [dict(name_en=en, name_fa=fa, status=status, key=key) for en, fa, status, key in ERP_MODULES]

    def summary(self):
        items = self.modules()
        return {
            "total": len(items),
            "active": sum(x["status"] == "فعال" for x in items),
            "new": sum(x["status"] == "جدید" for x in items),
            "developing": sum(x["status"] == "در حال توسعه" for x in items),
        }
