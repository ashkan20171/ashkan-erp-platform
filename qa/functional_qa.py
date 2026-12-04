import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.db.migration import migrate_existing_schema
from app.db.models import init_db
from app.services.functional_qa_service import FunctionalQAService

migrate_existing_schema()
init_db()
result=FunctionalQAService().run(actor="qa-cli", persist=True)
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["failed"] == 0 else 1)
