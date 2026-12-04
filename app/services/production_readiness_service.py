import ast
import json
import py_compile
import sqlite3
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text
from app.db.models import SessionLocal, AuditLog

from app.core.config import DB_PATH
from app.core.version import APP_VERSION, APP_PHASE


class ProductionReadinessService:
    """Final release certification checks for AshkanERP.

    Checks are deliberately non-destructive: source files are parsed/compiled,
    the database is inspected read-only, and release metadata is validated.
    """

    def _check(self, name, ok, details, severity="PASS"):
        return {"name": name, "ok": bool(ok), "details": str(details), "severity": severity}

    def run(self):
        root = Path(__file__).resolve().parents[2]
        checks = []
        py_files = list((root / "app").rglob("*.py")) + [root / "run.py"]
        compile_errors = []
        ast_errors = []
        for path in py_files:
            try:
                source = path.read_text(encoding="utf-8")
                ast.parse(source, filename=str(path))
            except Exception as exc:
                ast_errors.append(f"{path.relative_to(root)}: {exc}")
            try:
                py_compile.compile(str(path), doraise=True)
            except Exception as exc:
                compile_errors.append(f"{path.relative_to(root)}: {exc}")
        checks.append(self._check("AST Parse", not ast_errors, f"Files={len(py_files)}; Errors={len(ast_errors)}", "FAIL" if ast_errors else "PASS"))
        checks.append(self._check("Python Compile", not compile_errors, f"Files={len(py_files)}; Errors={len(compile_errors)}", "FAIL" if compile_errors else "PASS"))

        required = [
            root / "packaging" / "AshkanERP.iss",
            root / "packaging" / "AshkanERP.spec",
            root / "packaging" / "build_release.ps1",
            root / "packaging" / "README_RELEASE.md",
            root / "RELEASE_VERSION.json",
        ]
        missing_release = [str(p.relative_to(root)) for p in required if not p.exists()]
        checks.append(self._check("Release Artifacts", not missing_release, "Missing: " + ", ".join(missing_release) if missing_release else "All release artifacts present", "FAIL" if missing_release else "PASS"))

        version_file = root / "RELEASE_VERSION.json"
        version_ok = False
        version_details = ""
        try:
            meta = json.loads(version_file.read_text(encoding="utf-8"))
            version_ok = meta.get("product") == "AshkanERP" and meta.get("version") == APP_VERSION and int(meta.get("phase")) == APP_PHASE and meta.get("ships_with_database") is False
            version_details = f"{meta.get('version')} / Phase {meta.get('phase')} / DB bundled={meta.get('ships_with_database')}"
        except Exception as exc:
            version_details = str(exc)
        checks.append(self._check("Release Version", version_ok, version_details, "FAIL" if not version_ok else "PASS"))

        db_ok = Path(DB_PATH).exists()
        db_details = "Database not present in build environment" if not db_ok else str(DB_PATH)
        if db_ok:
            try:
                conn = sqlite3.connect(str(DB_PATH))
                result = conn.execute("PRAGMA integrity_check").fetchone()[0]
                conn.close()
                db_ok = result == "ok"
                db_details = f"integrity_check={result}"
            except Exception as exc:
                db_ok = False
                db_details = str(exc)
        checks.append(self._check("Database Integrity", db_ok, db_details, "FAIL" if not db_ok else "PASS"))

        schema_ok = True
        schema_details = ""
        try:
            from app.db.models import Base, engine
            inspector = inspect(engine)
            actual = set(inspector.get_table_names())
            expected = set(Base.metadata.tables.keys())
            missing = sorted(expected - actual)
            schema_ok = not missing
            schema_details = f"ORM={len(expected)}; DB={len(actual)}; Missing={len(missing)}"
        except Exception as exc:
            schema_ok = False
            schema_details = str(exc)
        checks.append(self._check("ORM Schema", schema_ok, schema_details, "FAIL" if not schema_ok else "PASS"))

        permission_ok = True
        permission_details = ""
        try:
            from app.db.models import SessionLocal
            with SessionLocal() as session:
                rows = session.execute(text("SELECT code FROM permissions"))
                codes = {r[0] for r in rows}
                required_codes = {"system.hardening", "security.performance", "data.integrity", "disaster.recovery", "system.admin.center"}
                missing = sorted(required_codes - codes)
                permission_ok = not missing
                permission_details = "Required enterprise permissions present" if not missing else "Missing: " + ", ".join(missing)
        except Exception as exc:
            permission_ok = False
            permission_details = str(exc)
        checks.append(self._check("Security Permissions", permission_ok, permission_details, "FAIL" if not permission_ok else "PASS"))

        score = round((sum(1 for c in checks if c["ok"]) / len(checks)) * 100) if checks else 0
        status = "CERTIFIED" if score == 100 else ("READY_WITH_WARNINGS" if score >= 80 else "NOT_READY")
        return {
            "status": status,
            "score": score,
            "phase": APP_PHASE,
            "version": APP_VERSION,
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "checks": checks,
            "ast_errors": ast_errors,
            "compile_errors": compile_errors,
        }

    def snapshot(self, actor="system"):
        result = self.run()
        with SessionLocal() as session:
            session.add(AuditLog(actor=actor, username=actor, action="PRODUCTION_READINESS_SCAN", entity="ReleaseCertification", details=f"status={result['status']}; score={result['score']}"))
            session.commit()
        return result

    def export_json(self, target, actor="system"):
        result = self.snapshot(actor)
        Path(target).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return target, result
