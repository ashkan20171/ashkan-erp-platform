import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

class SandboxE2EService:
    """Phase 128: real transactional E2E tests executed against a disposable DB copy."""
    def __init__(self, root=None):
        self.root = Path(root) if root else Path(__file__).resolve().parents[2]
        self.source_db = Path(os.getenv('ASHKANERP_DATA_DIR', self.root / 'data')) / 'ashkanerp.db'
        self.runner = self.root / 'qa' / 'sandbox_runner.py'

    def run(self):
        started = time.perf_counter()
        if not self.source_db.exists():
            return {'status':'BLOCKED','score':0,'reason':'Live database not found','source_db':str(self.source_db),'non_destructive':True}
        with tempfile.TemporaryDirectory(prefix='ashkanerp_e2e_') as td:
            data_dir = Path(td) / 'data'; data_dir.mkdir()
            sandbox_db = data_dir / 'ashkanerp.db'
            shutil.copy2(self.source_db, sandbox_db)
            env = os.environ.copy(); env['ASHKANERP_DATA_DIR'] = str(data_dir); env['PYTHONPATH'] = str(self.root) + os.pathsep + env.get('PYTHONPATH','')
            proc = subprocess.run([sys.executable, str(self.runner)], cwd=self.root, env=env, capture_output=True, text=True, timeout=120)
            raw = proc.stdout.strip().splitlines()
            payload = None
            for line in reversed(raw):
                try:
                    payload = json.loads(line); break
                except Exception: pass
            if payload is None:
                return {'status':'BLOCKED' if 'ModuleNotFoundError' in proc.stderr else 'FAIL','score':0,'non_destructive':True,'stderr':proc.stderr[-4000:]}
            payload['source_db_preserved'] = True
            payload['sandbox_database'] = True
            payload['duration_ms'] = int((time.perf_counter()-started)*1000)
            payload['runner_exit_code'] = proc.returncode
            if proc.returncode != 0 and payload.get('status') == 'PASS': payload['status'] = 'FAIL'
            return payload

    @staticmethod
    def export_json(result, path):
        target=Path(path); target.parent.mkdir(parents=True,exist_ok=True); target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); return str(target)
