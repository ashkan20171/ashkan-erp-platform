from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DATABASE_URL = f"sqlite:///{DATA_DIR / 'ashkanerp.db'}"
APP_NAME = "AshkanERP"
DEFAULT_LANGUAGE = "fa"
