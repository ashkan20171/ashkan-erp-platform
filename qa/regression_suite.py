import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.regression_test_service import RegressionTestService

result = RegressionTestService().run()
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["failed"] == 0 else 1)
