import sys
from PySide6.QtWidgets import QApplication
from app.db.database import init_db
from app.services.auth_service import ensure_seed_data
from app.ui.login_window import LoginWindow

def main():
    init_db()
    ensure_seed_data()
    app = QApplication(sys.argv)
    app.setApplicationName("AshkanERP")
    LoginWindow().show()
    sys.exit(app.exec())
