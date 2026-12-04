import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.module_qa_service import ModuleQATestService

result = ModuleQATestService().run()
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["failed"] == 0 and result.get("blocked", 0) == 0 else (2 if result["failed"] == 0 else 1))
