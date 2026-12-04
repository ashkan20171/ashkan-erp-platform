from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
required = [
    ROOT / "run.py",
    ROOT / "requirements.txt",
    ROOT / "packaging" / "AshkanERP.spec",
    ROOT / "packaging" / "AshkanERP.iss",
    ROOT / "packaging" / "build_release.ps1",
]
missing = [str(p.relative_to(ROOT)) for p in required if not p.exists()]
if missing:
    print("Missing release files:")
    print("\n".join(missing))
    sys.exit(1)
print("Release packaging files: OK")
print("Database packaging rule: source DB must not be included.")
