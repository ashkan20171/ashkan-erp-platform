import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.e2e_workflow_service import E2EWorkflowService
result = E2EWorkflowService().run()
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["failed_steps"] == 0 and result["blocked_steps"] == 0 else (2 if result["failed_steps"] == 0 else 1))
