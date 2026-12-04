from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QLineEdit,QPushButton,QMessageBox,QComboBox,QFrame
from app.i18n import tr
from app.services.auth_service import authenticate
from app.ui.main_window import MainWindow
from app.ui.theme import LIGHT

class LoginWindow(QWidget):
    def __init__(self,lang="fa"):
        super().__init__(); self.lang=lang; self.setMinimumSize(520,620); self.setWindowTitle("AshkanERP"); self.setStyleSheet(LIGHT)
        self.build()
    def build(self):
        self.setLayoutDirection(Qt.RightToLeft if self.lang=="fa" else Qt.LeftToRight)
        r=QVBoxLayout(self); r.setContentsMargins(70,60,70,60); r.setSpacing(14)
        t=QLabel("AshkanERP"); t.setAlignment(Qt.AlignCenter); t.setStyleSheet("font-size:32px;font-weight:800;color:#315EFB")
        s=QLabel(tr("login",self.lang)); s.setAlignment(Qt.AlignCenter); card=QFrame(); card.setObjectName("card"); f=QVBoxLayout(card)
        self.user=QLineEdit(); self.user.setPlaceholderText(tr("username",self.lang))
        self.pwd=QLineEdit(); self.pwd.setPlaceholderText(tr("password",self.lang)); self.pwd.setEchoMode(QLineEdit.Password)
        b=QPushButton(tr("login_btn",self.lang)); b.clicked.connect(self.login)
        c=QComboBox(); c.addItem("فارسی","fa"); c.addItem("English","en"); c.setCurrentIndex(0 if self.lang=="fa" else 1); c.currentIndexChanged.connect(lambda i:self.switch(c.itemData(i)))
        for x in [QLabel(tr("username",self.lang)),self.user,QLabel(tr("password",self.lang)),self.pwd,b,QLabel(tr("language",self.lang)),c]: f.addWidget(x)
        r.addWidget(t); r.addWidget(s); r.addSpacing(18); r.addWidget(card); r.addStretch(); r.addWidget(QLabel(tr("admin_demo",self.lang)))
    def switch(self,lang):
        if lang==self.lang:return
        self.w=LoginWindow(lang); self.w.show(); self.close()
    def login(self):
        x=authenticate(self.user.text().strip(),self.pwd.text())
        if not x: QMessageBox.warning(self,tr("login",self.lang),tr("invalid_login",self.lang)); return
        self.w=MainWindow(*x,self.lang); self.w.show(); self.close()
