from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTableWidget,QTableWidgetItem,QDialog,QLineEdit,QFormLayout,QDialogButtonBox
from app.i18n import tr
from app.services.organization_service import list_companies, create_company

class CompanyDialog(QDialog):
    def __init__(self, lang):
        super().__init__(); self.lang=lang; self.setWindowTitle(tr("add_company",lang))
        form=QFormLayout(self)
        self.code=QLineEdit(); self.name=QLineEdit()
        form.addRow(tr("company_code",lang),self.code); form.addRow(tr("company_name",lang),self.name)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); form.addRow(buttons)

class OrganizationPage(QWidget):
    def __init__(self, username, lang="fa"):
        super().__init__(); self.username=username; self.lang=lang
        self.layout_direction=Qt.RightToLeft if lang=="fa" else Qt.LeftToRight
        self.setLayoutDirection(self.layout_direction)
        self.build()

    def build(self):
        layout=QVBoxLayout(self)
        top=QHBoxLayout()
        title=QLabel(tr("organization",self.lang)); title.setStyleSheet("font-size:28px;font-weight:800;")
        add=QPushButton("+ "+tr("add_company",self.lang)); add.clicked.connect(self.add_company)
        top.addWidget(title); top.addStretch(); top.addWidget(add)
        layout.addLayout(top)
        self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels([
            tr("company_code",self.lang),tr("company_name",self.lang),"ID","Status"
        ]); self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table); self.refresh()

    def refresh(self):
        companies=list_companies(); self.table.setRowCount(len(companies))
        for r,c in enumerate(companies):
            vals=[c.code,c.name_fa,str(c.id),"Active" if c.is_active else "Inactive"]
            for col,v in enumerate(vals): self.table.setItem(r,col,QTableWidgetItem(v))

    def add_company(self):
        dialog=CompanyDialog(self.lang)
        if dialog.exec()==QDialog.Accepted and dialog.code.text().strip() and dialog.name.text().strip():
            create_company({"code":dialog.code.text().strip(),"name_fa":dialog.name.text().strip(),"name_en":""},self.username)
            self.refresh()
