import sys
from app.core.config import DATA_DIR
from app.services.enterprise_hardening_service import EnterpriseHardeningService

def _excepthook(exc_type, exc_value, exc_tb):
    service=EnterpriseHardeningService()
    try:
        import traceback
        class Captured(Exception): pass
        exc=exc_value if isinstance(exc_value, BaseException) else Exception(str(exc_value))
        service.record_exception(exc, module="global", severity="Fatal", traceback_text="".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc_value, exc_tb)

sys.excepthook=_excepthook
from app.ui.main_window import run

if __name__ == '__main__':
    run()
