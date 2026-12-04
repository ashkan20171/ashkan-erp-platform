import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from app.services.sandbox_e2e_service import SandboxE2EService
r=SandboxE2EService(ROOT).run(); print(json.dumps(r,ensure_ascii=False,indent=2)); raise SystemExit(0 if r.get('status')=='PASS' else 2 if r.get('status')=='BLOCKED' else 1)
