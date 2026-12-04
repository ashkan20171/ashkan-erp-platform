from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTableWidget,QTableWidgetItem,QDialog,QLineEdit,QComboBox,QFormLayout,QDialogButtonBox,QMessageBox
from app.i18n import tr
from app.db.database import SessionLocal
from app.db.models import Company
from app.services.accounting_service import list_accounts,create_account

class AccountDialog(QDialog):
    def __init__(self,lang):
        super().__init__(); self.lang=lang; self.setWindowTitle(tr("accounts",lang)); f=QFormLayout(self)
        self.code=QLineEdit(); self.name=QLineEdit(); self.kind=QComboBox()
        self.kind.addItem("گروه / Group","group"); self.kind.addItem("کل / Ledger","ledger"); self.kind.addItem("معین / Subsidiary","subsidiary")
        f.addRow(tr("company_code",lang),self.code); f.addRow(tr("company_name",lang),self.name); f.addRow("Type",self.kind)
        bs=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); bs.accepted.connect(self.accept); bs.rejected.connect(self.reject); f.addRow(bs)

class AccountingPage(QWidget):
    def __init__(self,username,lang="fa"):
        super().__init__(); self.username=username; self.lang=lang; self.setLayoutDirection(Qt.RightToLeft if lang=="fa" else Qt.LeftToRight)
        db=SessionLocal()
        try: self.company=db.query(Company).first()
        finally: db.close()
        self.build()
    def build(self):
        l=QVBoxLayout(self); top=QHBoxLayout(); title=QLabel(tr("accounts",self.lang)); title.setStyleSheet("font-size:28px;font-weight:800")
        add=QPushButton("+ "+tr("add",self.lang)); add.clicked.connect(self.add); top.addWidget(title); top.addStretch(); top.addWidget(add); l.addLayout(top)
        self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels(["Code","Name","Type","Active"]); self.table.horizontalHeader().setStretchLastSection(True); l.addWidget(self.table); self.refresh()
    def refresh(self):
        rows=list_accounts(self.company.id); self.table.setRowCount(len(rows))
        for r,a in enumerate(rows):
            for c,v in enumerate([a.code,a.name_fa,a.account_type,"Yes" if a.is_active else "No"]): self.table.setItem(r,c,QTableWidgetItem(str(v)))
    def add(self):
        d=AccountDialog(self.lang)
        if d.exec()==QDialog.Accepted and d.code.text().strip() and d.name.text().strip():
            create_account({"company_id":self.company.id,"code":d.code.text().strip(),"name_fa":d.name.text().strip(),"account_type":d.kind.currentData(),"level":1},self.username)
            self.refresh()
