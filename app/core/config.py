from pathlib import Path
import os
import sys

# In development, keep data under the project root. In a frozen build, prefer a
# writable directory next to the executable. An environment override is provided
# for enterprise deployments and installer-managed data locations.
if os.getenv("ASHKANERP_DATA_DIR"):
    DATA_DIR = Path(os.environ["ASHKANERP_DATA_DIR"]).expanduser().resolve()
elif getattr(sys, "frozen", False):
    DATA_DIR = Path(os.getenv("PROGRAMDATA", Path(sys.executable).resolve().parent)) / "AshkanERP" / "data"
else:
    BASE_DIR = Path(__file__).resolve().parents[2]
    DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "ashkanerp.db"
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
