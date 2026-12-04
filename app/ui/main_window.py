import traceback
from datetime import datetime, timedelta
import sys
from pathlib import Path as pathlib
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QFormLayout, QTextEdit, QStackedWidget, QFrame, QGridLayout, QComboBox,
    QAbstractItemView, QHeaderView,
    QCheckBox, QSizePolicy, QScrollArea, QTabWidget, QFileDialog, QInputDialog, QGroupBox
)
from PySide6.QtCore import Qt, Signal, QTimer, QRectF, QUrl
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QDesktopServices
from app.db.models import (
    init_db, SessionLocal as DBSessionLocal, SupplyPlan, BusinessPartner,
    CommercialDocument, ProcurementExpectedReceipt, QualityNonconformance,
    ManufacturingWorkCenter, ManufacturingWorkOrder, ManufacturingRouting,
    ManufacturingRoutingOperation, ServiceWarranty, ServiceRequest, ServiceWorkOrder,
    ServicePartUsage, ServiceActivity, ServiceSLA, LegalEntity, IntercompanyTransaction,
    SystemBackupRecord, PerformanceMetric,
)
from app.db.migration import migrate_existing_schema
from app.services.admin_service import AdminService
from app.services.enterprise_service import EnterpriseService
from app.services.auth_service import AuthService
from app.services.security_service import SecurityService
from app.services.security_governance_service import SecurityGovernanceService
from app.services.integration_hub_service import IntegrationHubService
from app.services.finance_service import FinanceService
from app.services.commerce_service import CommerceService
from app.services.inventory_service import InventoryService
from app.services.inventory_financial_service import InventoryFinancialService
from app.services.receivable_payable_service import ReceivablePayableService
from app.services.treasury_service import TreasuryService
from app.services.payment_gateway_service import PaymentGatewayService
from app.services.fx_service import FXService
from app.services.international_trade_service import InternationalTradeService
from app.services.logistics_service import LogisticsService
from app.services.fulfillment_service import FulfillmentService
from app.services.order_fulfillment_service import OrderFulfillmentService
from app.services.planning_service import PlanningService
from app.services.supply_chain_control_tower_service import SupplyChainControlTowerService
from app.services.bi_analytics_service import BIAnalyticsService
from app.services.multi_company_service import MultiCompanyService
from app.services.group_consolidation_service import GroupConsolidationService
from app.services.compliance_audit_service import ComplianceAuditService
from app.services.enterprise_workflow_service import EnterpriseWorkflowService
from app.services.procurement_planning_service import ProcurementPlanningService
from app.services.fleet_service import FleetService
from app.services.financial_reports_service import FinancialReportsService
from app.services.fiscal_period_service import FiscalPeriodService
from app.services.general_ledger_service import GeneralLedgerService
from app.services.analytics_service import AnalyticsService
from app.services.report_export_service import ReportExportService
from app.services.enterprise_reporting_service import EnterpriseReportingService
from app.services.budget_service import BudgetService
from app.services.financial_planning_service import FinancialPlanningService
from app.services.fixed_asset_service import FixedAssetService
from app.services.maintenance_service import MaintenanceService
from app.services.hr_service import HRService
from app.services.crm_service import CRMService
from app.services.field_service_service import FieldServiceService
from app.services.sales_marketing_service import SalesMarketingService
from app.services.contract_service import ContractService
from app.services.project_service import ProjectService
from app.services.project_accounting_service import ProjectAccountingService
from app.services.workflow_automation_service import WorkflowAutomationService
from app.services.document_management_service import DocumentManagementService
from app.services.erp_module_service import ERPModuleService
from app.services.erp_administration_service import ERPAdministrationService
from app.services.enterprise_hardening_service import EnterpriseHardeningService
from app.services.security_performance_service import SecurityPerformanceService
from app.services.production_readiness_service import ProductionReadinessService
from app.services.functional_qa_service import FunctionalQAService
from app.services.stability_service import StabilityService
from app.services.regression_test_service import RegressionTestService
from app.services.module_qa_service import ModuleQATestService
from app.services.e2e_workflow_service import E2EWorkflowService
from app.services.sandbox_e2e_service import SandboxE2EService
from app.services.data_integrity_service import DataIntegrityService
from app.services.backup_disaster_recovery_service import BackupDisasterRecoveryService
from app.services.manufacturing_service import ManufacturingService
from app.services.quality_service import QualityService
from app.services.supplier_quality_service import SupplierQualityService
from app.services.ap_service import APAutomationService
from app.services.ar_service import ARAutomationService
from app.services.tax_service import TaxService
from app.core.erp_modules import ERP_MODULES, MODULE_CATEGORIES
from app.core.version import APP_DISPLAY_VERSION
from app.ui.ux_ui import apply_accessibility, set_application_font, toggle_high_contrast

APP_STYLE = """
QWidget {
    font-family: 'Segoe UI', 'Tahoma';
    font-size: 13px;
    color: #172033;
}
QMainWindow { background: #f4f7fb; }
QLineEdit, QComboBox, QTextEdit {
    background: white;
    border: 1px solid #d8dfeb;
    border-radius: 10px;
    padding: 10px;
}
QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
    border: 2px solid #6d5dfc;
}
QPushButton {
    background: #6d5dfc;
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 16px;
    font-weight: 700;
}
QPushButton:hover { background: #5848e8; }
QPushButton[secondary="true"] {
    background: #eef0ff;
    color: #5548d1;
}
QTableWidget {
    background: white;
    border: 1px solid #e9edf5;
    border-radius: 12px;
    gridline-color: #edf0f5;
}
QHeaderView::section {
    background: #eef1f7;
    padding: 9px;
    border: none;
    font-weight: 700;
}
QCheckBox { spacing: 8px; }
"""

class LoginWindow(QWidget):
    authenticated = Signal(dict)

    def __init__(self):
        super().__init__()
        self.auth = AuthService()
        self.setWindowTitle("AshkanERP | ورود")
        self.setMinimumSize(980, 650)
        self.setLayoutDirection(Qt.RightToLeft)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        hero = QFrame()
        hero.setStyleSheet(
            "background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            "stop:0 #3327a8,stop:.55 #6d5dfc,stop:1 #00b8a9);"
        )
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(55, 55, 55, 55)
        brand = QLabel("ASHKANERP")
        brand.setStyleSheet("color:white;font-size:32px;font-weight:900;letter-spacing:2px;")
        hl.addWidget(brand)
        title = QLabel("مدیریت هوشمند سازمان،\nدر یک تجربه یکپارچه")
        title.setStyleSheet("color:white;font-size:30px;font-weight:800;")
        hl.addWidget(title)
        desc = QLabel("ERP سازمانی Ashkan با دسترسی مبتنی بر نقش، امنیت، گردش‌کار و داشبورد مدیریتی.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color:#eefaff;font-size:15px;")
        hl.addWidget(desc)
        hl.addStretch()
        foot = QLabel("Clean Architecture • RBAC • Persian RTL • English LTR")
        foot.setStyleSheet("color:#e8ecff;font-size:12px;")
        hl.addWidget(foot)

        card = QFrame()
        card.setStyleSheet("QFrame { background:#ffffff; }")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(65, 55, 65, 55)
        cl.setSpacing(14)
        logo = QLabel("خوش آمدید 👋")
        logo.setStyleSheet("font-size:28px;font-weight:900;color:#18233b;")
        cl.addWidget(logo)
        subtitle = QLabel("برای ادامه وارد حساب کاربری خود شوید یا حساب جدید بسازید.")
        subtitle.setStyleSheet("color:#718096;")
        cl.addWidget(subtitle)
        self.stack = QStackedWidget()
        cl.addWidget(self.stack)
        self.login_page = self.build_login()
        self.register_page = self.build_register()
        self.stack.addWidget(self.login_page)
        self.stack.addWidget(self.register_page)
        root.addWidget(hero, 1)
        root.addWidget(card, 1)

    def field(self, placeholder, password=False):
        e = QLineEdit()
        e.setPlaceholderText(placeholder)
        if password:
            e.setEchoMode(QLineEdit.Password)
        return e

    def build_login(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setSpacing(13)
        self.login_user = self.field("نام کاربری")
        self.login_pass = self.field("رمز عبور", True)
        l.addWidget(self.login_user)
        l.addWidget(self.login_pass)
        btn = QPushButton("ورود به AshkanERP")
        btn.setMinimumHeight(46)
        l.addWidget(btn)
        switch = QPushButton("حساب کاربری ندارید؟ ثبت‌نام کنید")
        switch.setProperty("secondary", True)
        switch.setStyleSheet("QPushButton { background:#eef0ff;color:#5548d1;border-radius:10px;padding:10px; }")
        l.addWidget(switch)
        l.addStretch()
        hint = QLabel("حساب پیش‌فرض مدیر سیستم: admin / Admin@123")
        hint.setStyleSheet("color:#8792a8;font-size:11px;")
        l.addWidget(hint)
        btn.clicked.connect(self.login)
        switch.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.login_pass.returnPressed.connect(self.login)
        return w

    def build_register(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setSpacing(13)
        self.reg_name = self.field("نام و نام خانوادگی")
        self.reg_user = self.field("نام کاربری")
        self.reg_pass = self.field("رمز عبور حداقل ۸ کاراکتر", True)
        self.reg_pass2 = self.field("تکرار رمز عبور", True)
        for x in (self.reg_name, self.reg_user, self.reg_pass, self.reg_pass2):
            l.addWidget(x)
        btn = QPushButton("ایجاد حساب کاربری")
        btn.setMinimumHeight(46)
        l.addWidget(btn)
        back = QPushButton("بازگشت به ورود")
        back.setStyleSheet("QPushButton { background:#eef0ff;color:#5548d1;border-radius:10px;padding:10px; }")
        l.addWidget(back)
        l.addStretch()
        btn.clicked.connect(self.register)
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        return w

    def login(self):
        try:
            user = self.auth.authenticate(self.login_user.text(), self.login_pass.text())
            if not user:
                QMessageBox.warning(self, "ورود ناموفق", "نام کاربری یا رمز عبور صحیح نیست یا حساب غیرفعال است.")
                return
            self.authenticated.emit(user)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "خطای ورود",
                "ورود انجام نشد. برنامه باز می‌ماند تا خطا را مشاهده و اصلاح کنید.\n\n" + str(exc)
            )
            return
        self.hide()

    def register(self):
        if self.reg_pass.text() != self.reg_pass2.text():
            QMessageBox.warning(self, "خطا", "تکرار رمز عبور با رمز اصلی یکسان نیست.")
            return
        ok, msg = self.auth.register(self.reg_user.text(), self.reg_name.text(), self.reg_pass.text())
        if ok:
            QMessageBox.information(self, "ثبت‌نام", msg)
            self.stack.setCurrentIndex(0)
        else:
            QMessageBox.warning(self, "ثبت‌نام", msg)


class MetricCard(QFrame):
    def __init__(self, title, value, icon="•"):
        super().__init__()
        self.setMinimumHeight(130)
        self.setStyleSheet(
            "QFrame { background:#ffffff; border:1px solid #e7ebf4; border-radius:18px; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        top = QHBoxLayout()
        icon_label = QLabel(icon)
        icon_label.setStyleSheet(
            "background:#eef0ff;color:#5b4ee0;border-radius:12px;padding:8px;font-size:18px;font-weight:900;"
        )
        top.addWidget(icon_label)
        top.addStretch()
        title_label = QLabel(title)
        title_label.setStyleSheet("color:#7a869d;font-weight:700;")
        top.addWidget(title_label)
        layout.addLayout(top)
        value_label = QLabel(str(value))
        value_label.setStyleSheet("font-size:30px;font-weight:900;color:#28324b;")
        layout.addWidget(value_label)
        layout.addStretch()


class MiniBarChart(QFrame):
    def __init__(self, values, labels):
        super().__init__()
        self.values = values
        self.labels = labels
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet("QFrame { background:#ffffff; border:1px solid #e7ebf4; border-radius:18px; }")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(22, 22, -22, -25)
        painter.setPen(QPen(QColor("#e9edf5"), 1))
        base_y = rect.bottom() - 25
        painter.drawLine(rect.left(), base_y, rect.right(), base_y)
        if not self.values:
            return
        max_value = max(max(self.values), 1)
        bar_w = max(24, int(rect.width() / (len(self.values) * 1.8)))
        gap = (rect.width() - len(self.values) * bar_w) / max(len(self.values) + 1, 1)
        for i, value in enumerate(self.values):
            x = rect.left() + gap + i * (bar_w + gap)
            h = (base_y - rect.top() - 25) * (value / max_value)
            y = base_y - h
            painter.setBrush(QBrush(QColor("#6d5dfc")))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(x, y, bar_w, h), 8, 8)
            painter.setPen(QPen(QColor("#55627b")))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(QRectF(x - 8, base_y + 7, bar_w + 16, 20), Qt.AlignCenter, self.labels[i])


class MainWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, session):
        super().__init__()
        self.session = session
        self.service = AdminService()
        self.security = SecurityService()
        self.security_governance = SecurityGovernanceService()
        self.integration_hub = IntegrationHubService()
        self.security_governance.seed_policies(self.session.get("username", "system"))
        self.finance = FinanceService()
        self.analytics = AnalyticsService()
        self.report_export = ReportExportService()
        self.enterprise_reporting = EnterpriseReportingService()
        self.budgets = BudgetService()
        self.financial_planning = FinancialPlanningService()
        self.fixed_assets = FixedAssetService()
        self.maintenance = MaintenanceService()
        self.contracts = ContractService()
        self.projects = ProjectService()
        self.project_accounting = ProjectAccountingService()
        self.workflow_automation = WorkflowAutomationService()
        self.document_manager = DocumentManagementService()
        self.erp_modules = ERPModuleService()
        self.erp_admin = ERPAdministrationService()
        self.hardening = EnterpriseHardeningService()
        self.security_performance = SecurityPerformanceService()
        self.data_integrity = DataIntegrityService()
        self.disaster_recovery = BackupDisasterRecoveryService()
        self.erp_admin.seed_defaults(self.session.get("username", "system"))
        self.manufacturing = ManufacturingService()
        self.hr = HRService()
        self.crm = CRMService()
        self.field_service = FieldServiceService()
        self.sales_marketing = SalesMarketingService()
        self.finance.seed_accounts()
        self.commerce = CommerceService()
        self.inventory = InventoryService()
        self.inventory_financial = InventoryFinancialService()
        self.receivable_payable = ReceivablePayableService()
        self.ap_automation = APAutomationService()
        self.ar_automation = ARAutomationService()
        self.tax = TaxService()
        self.general_ledger = GeneralLedgerService()
        self.treasury = TreasuryService()
        self.payment_gateway = PaymentGatewayService()
        self.fx = FXService()
        self.fx.seed_currencies()
        self.international_trade = InternationalTradeService()
        self.logistics = LogisticsService()
        self.fulfillment = FulfillmentService()
        self.order_fulfillment = OrderFulfillmentService()
        self.planning = PlanningService()
        self.supply_chain_tower = SupplyChainControlTowerService()
        self.bi = BIAnalyticsService()
        self.multi_company = MultiCompanyService()
        self.group_consolidation = GroupConsolidationService()
        self.compliance = ComplianceAuditService()
        self.enterprise_workflow = EnterpriseWorkflowService()
        self.procurement_planning = ProcurementPlanningService()
        self.fleet = FleetService()
        self.inventory.seed()
        self.enterprise = EnterpriseService()
        self.permissions = AuthService().permissions(session["id"])
        self.setWindowTitle(f"AshkanERP | {session['full_name'] or session['username']} | {APP_DISPLAY_VERSION}")
        self.resize(1500, 930)
        self.setLayoutDirection(Qt.RightToLeft)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(14)

        self.sidebar = QFrame()
        self.sidebar.setMinimumWidth(245)
        self.sidebar.setMaximumWidth(285)
        self.sidebar.setFixedWidth(255)
        self.sidebar.setStyleSheet(
            "QFrame { background:#171b3a; border-radius:22px; }"
            "QPushButton { background:transparent; color:#c9d0e5; text-align:right; "
            "padding:12px 16px; border-radius:11px; font-weight:700; }"
            "QPushButton:hover { background:#252b55; color:white; }"
            "QPushButton[active='true'] { background:#6d5dfc; color:white; }"
        )
        sl = QVBoxLayout(self.sidebar)
        sl.setContentsMargins(14, 18, 14, 18)
        sl.setSpacing(7)

        brand = QLabel("ASHKANERP")
        brand.setStyleSheet("color:white;font-size:23px;font-weight:900;letter-spacing:1px;padding:8px;")
        sl.addWidget(brand)
        version = QLabel("Enterprise Resource Planning")
        version.setStyleSheet("color:#8f99ba;font-size:10px;padding:0 8px 12px;")
        sl.addWidget(version)

        # Scrollable navigation: the ERP contains many modules and the sidebar
        # must remain usable in both normal and maximized window states.
        self.nav_scroll = QScrollArea()
        self.nav_scroll.setWidgetResizable(True)
        self.nav_scroll.setFrameShape(QFrame.NoFrame)
        self.nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.nav_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { width: 7px; background: transparent; margin: 4px 0; }"
            "QScrollBar::handle:vertical { background: #4a527a; border-radius: 3px; min-height: 28px; }"
            "QScrollBar::handle:vertical:hover { background: #6d5dfc; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }"
        )
        self.nav_container = QWidget()
        self.nav_container.setStyleSheet("background: transparent;")
        self.nav = QVBoxLayout(self.nav_container)
        self.nav.setContentsMargins(0, 0, 0, 0)
        self.nav.setSpacing(6)
        self.nav_scroll.setWidget(self.nav_container)
        sl.addWidget(self.nav_scroll, 1)

        profile = QFrame()
        profile.setStyleSheet("background:#22284d;border-radius:14px;")
        pl = QVBoxLayout(profile)
        pl.setContentsMargins(12, 12, 12, 12)
        name = QLabel(self.session["full_name"] or self.session["username"])
        name.setStyleSheet("color:white;font-weight:800;")
        role = QLabel(AuthService().role_title(self.session["id"]))
        role.setStyleSheet("color:#9da8c8;font-size:11px;")
        pl.addWidget(name)
        pl.addWidget(role)
        logout = QPushButton("خروج از حساب")
        logout.setStyleSheet("QPushButton { background:#343b68; color:#fff; } QPushButton:hover { background:#d9485f; }")
        logout.clicked.connect(lambda: self.logout_requested.emit())
        pl.addWidget(logout)
        sl.addWidget(profile)

        content = QFrame()
        content.setStyleSheet("background:#f4f7fb;")
        cv = QVBoxLayout(content)
        cv.setContentsMargins(4, 0, 4, 0)
        cv.setSpacing(12)

        header = QFrame()
        header.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        hv = QHBoxLayout(header)
        hv.setContentsMargins(20, 14, 20, 14)
        self.page_title = QLabel("داشبورد مدیریتی")
        self.page_title.setStyleSheet("font-size:20px;font-weight:900;color:#202942;")
        hv.addWidget(self.page_title)
        hv.addStretch()
        access = QLabel(f"{len(self.permissions)} مجوز فعال")
        access.setStyleSheet("background:#eef0ff;color:#5548d1;padding:8px 12px;border-radius:10px;font-weight:700;")
        hv.addWidget(access)
        cv.addWidget(header)

        self.pages = QStackedWidget()
        cv.addWidget(self.pages, 1)

        outer.addWidget(self.sidebar)
        outer.addWidget(content, 1)

        self.page_buttons = {}
        self.build_allowed_pages()
        apply_accessibility(self)

    def can(self, code):
        return code in self.permissions

    def add_page(self, key, title, builder, permission=None, icon="•"):
        if permission and not self.can(permission):
            return
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(16)
        builder(layout)
        self.pages.addWidget(page)

        button = QPushButton(f"{icon}   {title}")
        button.setProperty("active", False)
        button.clicked.connect(lambda checked=False, k=key: self.show_page(k))
        # Keep the stretch at the bottom of the scrollable navigation.
        if self.nav.count() and self.nav.itemAt(self.nav.count() - 1).spacerItem():
            self.nav.takeAt(self.nav.count() - 1)
        self.nav.addWidget(button)
        self.nav.addStretch(1)
        self.page_buttons[key] = (button, self.pages.indexOf(page), title)

    def build_allowed_pages(self):
        self.add_page("dashboard", "داشبورد", self.dashboard, icon="⌂")
        self.add_page("ux_ui", "UX / UI و دسترس‌پذیری", self.ux_ui_page, icon="✦")
        if self.can("security.performance"):
            self.add_page("security_performance", "تست امنیت و بهینه‌سازی عملکرد", self.security_performance_page, "security.performance", "⚡")
        if self.can("production.readiness"):
            self.add_page("production_readiness", "گواهی آمادگی Production", self.production_readiness_page, "production.readiness", "✓")
        if self.can("qa.functional"):
            self.add_page("functional_qa", "Final Functional QA", self.functional_qa_page, "qa.functional", "🧪")
        if self.can("qa.functional"):
            self.add_page("stability_qa", "Regression & Stability", self.stability_qa_page, "qa.functional", "🛡")
            self.add_page("regression_suite", "Automated Regression Suite", self.regression_suite_page, "qa.functional", "🧪")
            self.add_page("module_qa", "QA ماژول‌به‌ماژول", self.module_qa_page, "qa.functional", "▦")
            self.add_page("e2e_workflow_qa", "تست Workflowهای End-to-End", self.e2e_workflow_qa_page, "qa.functional", "🔗")
            self.add_page("sandbox_e2e", "Real Sandbox E2E Testing", self.sandbox_e2e_page, "qa.functional", "🧪")
        self.add_page("erp_modules", "مرکز ماژول‌های ERP", self.erp_module_center_page, "erp.modules.view", "▦")
        if self.can("manufacturing.view") or self.can("manufacturing.manage"):
            self.add_page("manufacturing", "تولید و MRP", self.manufacturing_page,
                          "manufacturing.view" if self.can("manufacturing.view") else "manufacturing.manage", "🏭")
        if any(self.can(p) for p in ("finance.view", "sales.view", "purchase.view", "inventory.view", "sales.manage", "purchase.manage", "inventory.manage")):
            self.add_page("bi_dashboard", "هوش تجاری و تحلیل مدیریت", self.bi_dashboard_page, icon="▥")
        self.add_page("profile", "پروفایل و امنیت", self.profile_security, icon="♙")
        if self.can("security.governance.view") or self.can("security.governance.manage"):
            self.add_page("security_governance", "امنیت و حاکمیت سازمانی", self.security_governance_page,
                          "security.governance.view" if self.can("security.governance.view") else "security.governance.manage", "🔐")
        if self.can("integration.view") or self.can("integration.manage"):
            self.add_page("integration_hub", "مرکز یکپارچه‌سازی سازمانی", self.integration_hub_page,
                          "integration.view" if self.can("integration.view") else "integration.manage", "🔌")
        if self.can("report.center.view") or self.can("report.center.manage"):
            self.add_page("enterprise_reporting", "Enterprise Report Center", self.enterprise_reporting_page,
                          "report.center.view" if self.can("report.center.view") else "report.center.manage", "📊")
        if self.can("projects.view") or self.can("projects.manage"):
            self.add_page("projects", "مدیریت پروژه‌ها", self.projects_page,
                          "projects.view" if self.can("projects.view") else "projects.manage", "▦")
        if self.can("project_accounting.view") or self.can("project_accounting.manage"):
            self.add_page("project_accounting", "حسابداری و سودآوری پروژه", self.project_accounting_page,
                          "project_accounting.view" if self.can("project_accounting.view") else "project_accounting.manage", "₿")
        if self.can("contracts.view") or self.can("contracts.manage") or self.can("contracts.approve"):
            self.add_page("contracts", "مدیریت قراردادها", self.contracts_page,
                          "contracts.view" if self.can("contracts.view") else ("contracts.manage" if self.can("contracts.manage") else "contracts.approve"), "▤")
        if self.can("hr.view") or self.can("hr.manage") or self.can("hr.payroll"):
            self.add_page("hr", "منابع انسانی و حقوق", self.hr_page,
                          "hr.view" if self.can("hr.view") else ("hr.manage" if self.can("hr.manage") else "hr.payroll"), "♟")
        if self.can("maintenance.view") or self.can("maintenance.manage"):
            self.add_page("maintenance", "تعمیرات و نگهداری", self.maintenance_page,
                          "maintenance.view" if self.can("maintenance.view") else "maintenance.manage", "⚙")
        if self.can("assets.view") or self.can("assets.manage"):
            self.add_page("fixed_assets", "دارایی‌های ثابت و استهلاک", self.fixed_assets_page,
                          "assets.view" if self.can("assets.view") else "assets.manage", "▣")
        if self.can("budget.view") or self.can("budget.manage"):
            self.add_page("budgets", "بودجه‌بندی و کنترل هزینه", self.budget_page,
                          "budget.view" if self.can("budget.view") else "budget.manage", "◫")
        if self.can("budget.view") or self.can("budget.manage"):
            self.add_page("financial_planning", "برنامه‌ریزی مالی و سناریوها", self.financial_planning_page,
                          "budget.view" if self.can("budget.view") else "budget.manage", "◈")
        if self.can("finance.view") or self.can("finance.manage"):
            self.add_page("finance", "حسابداری و اسناد مالی", self.finance_page,
                          "finance.view" if self.can("finance.view") else "finance.manage", "＄")
            self.add_page("financial_reports", "گزارش‌ها و صورت‌های مالی", self.financial_reports_page,
                          "finance.view" if self.can("finance.view") else "finance.manage", "▤")
            self.add_page("fiscal_periods", "دوره‌های مالی و اختتامیه", self.fiscal_periods_page,
                          "finance.manage", "◷")
            self.add_page("tax", "مالیات و VAT پیشرفته", self.tax_page,
                          "tax.view" if self.can("tax.view") else "tax.manage", "⚖")
            self.add_page("general_ledger", "دفترکل پیشرفته و اختتامیه مالی", self.general_ledger_page,
                          "finance.view" if self.can("finance.view") else "finance.manage", "▤")
        if self.can("sales.view") or self.can("sales.manage"):
            self.add_page("sales_marketing", "فروش و بازاریابی پیشرفته", self.sales_marketing_page,
                          "sales.view" if self.can("sales.view") else "sales.manage", "◈")
        if self.can("crm.view") or self.can("crm.manage"):
            self.add_page("crm", "مدیریت ارتباط با مشتریان (CRM)", self.crm_page,
                          "crm.view" if self.can("crm.view") else "crm.manage", "◎")
        if self.can("service.view") or self.can("service.manage"):
            self.add_page("field_service", "خدمات پس از فروش و Field Service", self.field_service_page,
                          "service.view" if self.can("service.view") else "service.manage", "🛠️")
        if self.can("partner.manage"):
            self.add_page("partners", "مشتریان و تأمین‌کنندگان", self.partners_page, "partner.manage", "♙")
        if self.can("sales.view") or self.can("sales.manage"):
            self.add_page("sales", "فروش و دریافت‌ها", self.sales_page,
                          "sales.view" if self.can("sales.view") else "sales.manage", "↗")
        if self.can("sales.view") or self.can("sales.manage") or self.can("finance.view") or self.can("finance.manage"):
            self.add_page("accounts_receivable", "دریافتنی و وصول مشتریان", self.accounts_receivable_page,
                          "sales.view" if self.can("sales.view") else ("sales.manage" if self.can("sales.manage") else ("finance.view" if self.can("finance.view") else "finance.manage")), "💳")
        if self.can("purchase.view") or self.can("purchase.manage"):
            self.add_page("purchases", "خرید و پرداخت‌ها", self.purchases_page,
                          "purchase.view" if self.can("purchase.view") else "purchase.manage", "↙")
        if self.can("trade.view") or self.can("trade.manage"):
            self.add_page("international_trade", "تجارت خارجی و واردات/صادرات", self.international_trade_page,
                          "trade.view" if self.can("trade.view") else "trade.manage", "🌐")
        if self.can("trade.view") or self.can("trade.manage"):
            self.add_page("logistics", "زنجیره تأمین و لجستیک", self.logistics_page,
                          "trade.view" if self.can("trade.view") else "trade.manage", "🚚")
        if self.can("fleet.view") or self.can("fleet.manage"):
            self.add_page("fleet", "ناوگان و تحویل نهایی", self.fleet_page,
                          "fleet.view" if self.can("fleet.view") else "fleet.manage", "🚛")
        if self.can("trade.view") or self.can("trade.manage") or self.can("inventory.manage"):
            self.add_page("fulfillment", "Fulfillment و تحویل سفارش", self.fulfillment_page,
                          "trade.view" if self.can("trade.view") else ("trade.manage" if self.can("trade.manage") else "inventory.manage"), "📦")
        if self.can("finance.view") or self.can("finance.manage"):
            self.add_page("receivable_payable", "وصول، پرداخت و نقدینگی", self.receivable_payable_page,
                          "finance.view" if self.can("finance.view") else "finance.manage", "◒")
            self.add_page("treasury", "خزانه‌داری و مدیریت نقدینگی", self.treasury_page,
                          "finance.view" if self.can("finance.view") else "finance.manage", "₿")
        if self.can("inventory.view") or self.can("inventory.manage"):
            self.add_page("inventory", "کالا و مدیریت انبار", self.inventory_page,
                          "inventory.view" if self.can("inventory.view") else "inventory.manage", "▦")
        if self.can("planning.view") or self.can("planning.manage"):
            self.add_page("planning", "برنامه‌ریزی تقاضا و تأمین", self.planning_page,
                          "planning.view" if self.can("planning.view") else "planning.manage", "◫")
        if self.can("supply_chain.view") or self.can("supply_chain.manage"):
            self.add_page("supply_chain_tower", "Control Tower زنجیره تأمین", self.supply_chain_tower_page,
                          "supply_chain.view" if self.can("supply_chain.view") else "supply_chain.manage", "◉")
        if self.can("bi.view") or self.can("bi.manage"):
            self.add_page("bi_analytics", "Enterprise BI و Analytics", self.bi_analytics_page,
                          "bi.view" if self.can("bi.view") else "bi.manage", "▥")
        if self.can("multi_company.view") or self.can("multi_company.manage"):
            self.add_page("multi_company", "Multi-Company و Intercompany", self.multi_company_page,
                          "multi_company.view" if self.can("multi_company.view") else "multi_company.manage", "🏢")
        if self.can("group.finance"):
            self.add_page("group_consolidation", "تجمیع مالی گروه", self.group_consolidation_page, "group.finance", "Σ")
        if self.can("compliance.view") or self.can("compliance.manage"):
            self.add_page("compliance", "Compliance و Audit", self.compliance_page, "compliance.view" if self.can("compliance.view") else "compliance.manage", "✓")
        if self.can("planning.view") or self.can("planning.manage"):
            self.add_page("procurement_planning", "برنامه‌ریزی خرید و تأمین خودکار", self.procurement_planning_page,
                          "planning.view" if self.can("planning.view") else "planning.manage", "🛒")
        if self.can("workflow.manage") or self.can("workflow.approve"):
            self.add_page("workflow", "گردش‌کار و اتوماسیون", self.workflow, "workflow.manage" if self.can("workflow.manage") else "workflow.approve", "↻")
        self.add_page("notifications", "اعلان‌ها", self.notifications, "notification.manage", "●")
        self.add_page("documents", "اسناد", self.documents, "document.manage", "▣")
        self.add_page("rbac", "RBAC و دسترسی", self.rbac, "rbac.manage", "◆")
        self.add_page("settings", "تنظیمات", self.settings, "settings.manage", "⚙")
        self.add_page("search", "جستجوی سراسری", self.search, "search.global", "⌕")
        self.add_page("reports", "گزارش‌ساز", self.reports, "report.design", "▤")
        self.add_page("backup", "پشتیبان‌گیری", self.backup, "backup.manage", "◈")
        self.add_page("audit", "Audit Log", self.audit, "audit.view", "◉")
        self.add_page("health", "Enterprise Health", self.health, "system.admin", "♥")
        self.add_page("erp_admin", "مرکز مدیریت ERP", self.erp_administration_page, "system.admin.center", "⚙")
        if self.can("system.hardening"):
            self.add_page("hardening", "Enterprise Hardening", self.enterprise_hardening_page, "system.hardening", "🛡")
        if self.can("data.integrity"):
            self.add_page("data_integrity", "مرکز یکپارچگی داده و Migration", self.data_integrity_page, "data.integrity", "🗄")
        if self.can("disaster.recovery"):
            self.add_page("disaster_recovery", "Backup و Disaster Recovery", self.disaster_recovery_page, "disaster.recovery", "💾")
        self.add_page("users", "مدیریت کاربران", self.users, "user.manage", "♙")
        self.show_page("dashboard")

    def bi_analytics_page(self, layout):
        can_manage=self.can("bi.manage")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.5 #4f46e5,stop:1 #06b6d4);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("▥ Enterprise BI & Analytics"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(title)
        desc=QLabel("داشبورد مدیریتی یکپارچه برای Finance • Sales • Supply Chain • Manufacturing • Quality • Service • CRM • Projects")
        desc.setStyleSheet("color:#eaf7ff;font-weight:700;"); hl.addWidget(desc); layout.addWidget(hero)
        toolbar=QHBoxLayout(); period=QComboBox(); period.addItem("۷ روز",7); period.addItem("۳۰ روز",30); period.addItem("۹۰ روز",90); period.setCurrentIndex(1)
        refresh=QPushButton("به‌روزرسانی BI"); snapshot=QPushButton("ثبت Snapshot"); snapshot.setEnabled(can_manage); export=QPushButton("خروجی CSV")
        toolbar.addWidget(QLabel("بازه:")); toolbar.addWidget(period); toolbar.addWidget(refresh); toolbar.addWidget(snapshot); toolbar.addWidget(export); toolbar.addStretch(); layout.addLayout(toolbar)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        dash=QWidget(); dl=QVBoxLayout(dash); grid=QGridLayout(); cards=[]
        keys=[("revenue","درآمد","₿"),("gross_profit","سود ناخالص","↗"),("ar_outstanding","مطالبات","◌"),("ap_outstanding","بدهی تأمین‌کنندگان","◍"),("cash_position","وضعیت نقدینگی","◈"),("inventory_value","ارزش موجودی","▦"),("crm_weighted_pipeline","Pipeline وزنی","◇"),("health_score","Health Score","♥")]
        for i,(k,t,ic) in enumerate(keys):
            card=MetricCard(t,"-",ic); grid.addWidget(card,i//4,i%4); cards.append((k,card))
        dl.addLayout(grid); insight=QLabel("-"); insight.setWordWrap(True); insight.setStyleSheet("background:white;border-radius:16px;padding:14px;font-weight:800;color:#334155;"); dl.addWidget(insight)
        def refresh_dashboard():
            d=self.bi.dashboard(period.currentData())
            for k,card in cards:
                labels=card.findChildren(QLabel)
                if labels: labels[-1].setText(f"{d.get(k,0):,}" if k not in ("health_score",) else f"{d.get(k,0)}%")
            insight.setText(f"حاشیه سود ناخالص: {d['gross_margin_pct']}%  •  Procurement: {d['procurement_spend']:,}  •  تولید: {d['production_output']:,}  •  تأخیر لجستیک: {d['delayed_shipments']}  •  NCR: {d['open_ncr']}  •  CAPA: {d['open_capa']}  •  تیکت باز: {d['service_open_tickets']}  •  سود پروژه‌ها: {d['project_profit']:,}")
        refresh.clicked.connect(refresh_dashboard); tabs.addTab(dash,"Executive Dashboard")

        trend=QWidget(); tl=QVBoxLayout(trend); trend_table=QTableWidget(0,5); trend_table.setHorizontalHeaderLabels(["بازه","درآمد","خرید","COGS","سود ناخالص"]); trend_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); tl.addWidget(trend_table)
        def refresh_trends():
            rows=self.bi.trends(); trend_table.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[f"{x['period_days']} روز",f"{x['revenue']:,}",f"{x['purchases']:,}",f"{x['cogs']:,}",f"{x['revenue']-x['cogs']:,}"]
                for c,v in enumerate(vals): trend_table.setItem(r,c,QTableWidgetItem(str(v)))
        refresh_trends(); tabs.addTab(trend,"Trend Analysis")

        health=QWidget(); hvl=QVBoxLayout(health); ht=QTableWidget(0,3); ht.setHorizontalHeaderLabels(["Module","Health","Summary"]); ht.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); hvl.addWidget(ht)
        def refresh_health():
            rows=self.bi.module_health(); ht.setRowCount(len(rows))
            for r,(name,score,summary) in enumerate(rows):
                for c,v in enumerate([name,f"{score}%",summary]): ht.setItem(r,c,QTableWidgetItem(str(v)))
        refresh_health(); tabs.addTab(health,"Module Health")

        snap=QWidget(); sl=QVBoxLayout(snap); st=QTableWidget(0,5); st.setHorizontalHeaderLabels(["Snapshot","Date","Period","Health","Created By"]); st.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sl.addWidget(st)
        def refresh_snapshots():
            rows=self.bi.snapshots(); st.setRowCount(len(rows))
            for r,x in enumerate(rows):
                metrics={}
                try: metrics=__import__('json').loads(x.metrics_json or '{}')
                except Exception: pass
                vals=[x.snapshot_no,x.as_of.strftime('%Y-%m-%d %H:%M') if x.as_of else '-',f"{x.period_days} روز",f"{metrics.get('health_score','-')}%",x.created_by]
                for c,v in enumerate(vals): st.setItem(r,c,QTableWidgetItem(str(v)))
        def create_snapshot():
            if not can_manage: return
            try:
                no=self.bi.snapshot(self.session.get("username","system"),period.currentData()); QMessageBox.information(self,"BI Snapshot",f"Snapshot {no} ثبت شد."); refresh_snapshots()
            except Exception as e: QMessageBox.warning(self,"BI Snapshot",str(e))
        def export_csv():
            path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش BI",f"AshkanERP_BI_{period.currentData()}d.csv","CSV (*.csv)")
            if path:
                try: self.bi.export_csv(path,period.currentData()); QMessageBox.information(self,"خروجی", "فایل CSV با موفقیت ذخیره شد.")
                except Exception as e: QMessageBox.warning(self,"خروجی",str(e))
        snapshot.clicked.connect(create_snapshot); export.clicked.connect(export_csv); refresh.clicked.connect(lambda: (refresh_dashboard(),refresh_trends(),refresh_health(),refresh_snapshots()))
        refresh_snapshots(); tabs.addTab(snap,"Snapshots"); refresh_dashboard()

    def multi_company_page(self, layout):
        can_manage=self.can("multi_company.manage")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.55 #7c3aed,stop:1 #ec4899);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        t=QLabel("🏢 Multi-Company & Intercompany"); t.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(t)
        d=QLabel("مدیریت Legal Entityها، دسترسی کاربران و تراکنش‌های بین‌شرکتی"); d.setStyleSheet("color:#f5eaff;font-weight:700;"); hl.addWidget(d); layout.addWidget(hero)
        summary=QGridLayout(); cards=[]
        for i,(k,title,ic) in enumerate([('entities','شرکت‌های فعال','🏢'),('transactions','تراکنش بین‌شرکتی','↔'),('open','باز','○'),('pending_elimination','در انتظار حذف','⊘')]):
            c=MetricCard(title,'-',ic); summary.addWidget(c,0,i); cards.append((k,c))
        layout.addLayout(summary)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        ent=QWidget(); el=QVBoxLayout(ent); eb=QHBoxLayout(); add=QPushButton('افزودن شرکت'); add.setEnabled(can_manage); grant=QPushButton('اعطای دسترسی کاربر'); grant.setEnabled(can_manage); toggle=QPushButton('فعال/غیرفعال'); toggle.setEnabled(can_manage); eb.addWidget(add); eb.addWidget(grant); eb.addWidget(toggle); eb.addStretch(); el.addLayout(eb)
        et=QTableWidget(0,7); et.setHorizontalHeaderLabels(['ID','کد','نام','نام حقوقی','کشور','ارز','وضعیت']); et.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); el.addWidget(et); tabs.addTab(ent,'Legal Entities')
        tx=QWidget(); xl=QVBoxLayout(tx); xb=QHBoxLayout(); addtx=QPushButton('ثبت تراکنش بین‌شرکتی'); addtx.setEnabled(can_manage); refresh=QPushButton('به‌روزرسانی'); xb.addWidget(addtx); xb.addWidget(refresh); xb.addStretch(); xl.addLayout(xb)
        xt=QTableWidget(0,8); xt.setHorizontalHeaderLabels(['ID','مبدأ','مقصد','مرجع','مبلغ','ارز','وضعیت','Elimination']); xt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); xl.addWidget(xt); tabs.addTab(tx,'Intercompany Transactions')
        def actor(): return self.session.get('username','system')
        def refresh_all():
            sm=self.multi_company.summary()
            for k,c in cards:
                labels=c.findChildren(QLabel)
                if labels: labels[-1].setText(f"{sm.get(k,0):,}")
            rows=self.multi_company.entities(); et.setRowCount(len(rows))
            for r,e in enumerate(rows):
                vals=[e.id,e.code,e.name,e.legal_name,e.country,e.currency,'فعال' if e.is_active else 'غیرفعال']
                for c,v in enumerate(vals): et.setItem(r,c,QTableWidgetItem(str(v)))
            rows=self.multi_company.intercompany(); xt.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x.id,x.source_entity,x.target_entity,x.reference,f'{x.amount:,}',x.currency,x.status,x.elimination_status]
                for c,v in enumerate(vals): xt.setItem(r,c,QTableWidgetItem(str(v)))
        def add_entity():
            code,ok=QInputDialog.getText(self,'شرکت جدید','کد شرکت:')
            if not ok: return
            name,ok=QInputDialog.getText(self,'شرکت جدید','نام شرکت:')
            if not ok: return
            currency,ok=QInputDialog.getText(self,'شرکت جدید','ارز پایه:','IRR')
            if not ok: return
            parent=QMessageBox.question(self,'شرکت مادر','این شرکت، شرکت مادر گروه باشد؟',QMessageBox.Yes|QMessageBox.No)==QMessageBox.Yes
            try: self.multi_company.create_entity(code,name,currency=currency,is_parent=parent,actor=actor()); refresh_all()
            except Exception as e: QMessageBox.warning(self,'خطا',str(e))
        def grant_access():
            row=et.currentRow()
            if row<0: QMessageBox.information(self,'انتخاب','ابتدا یک شرکت را انتخاب کنید.'); return
            entity_id=int(et.item(row,0).text()); username,ok=QInputDialog.getText(self,'دسترسی شرکت','نام کاربری:')
            if not ok: return
            default=QMessageBox.question(self,'شرکت پیش‌فرض','شرکت پیش‌فرض این کاربر باشد؟',QMessageBox.Yes|QMessageBox.No)==QMessageBox.Yes
            try: self.multi_company.grant_user(entity_id,username,default,actor()); QMessageBox.information(self,'انجام شد','دسترسی کاربر ثبت شد.')
            except Exception as e: QMessageBox.warning(self,'خطا',str(e))
        def toggle_entity():
            row=et.currentRow()
            if row<0: return
            entity_id=int(et.item(row,0).text()); active=et.item(row,6).text()!='فعال'
            try: self.multi_company.set_active(entity_id,active,actor()); refresh_all()
            except Exception as e: QMessageBox.warning(self,'خطا',str(e))
        def add_tx():
            src,ok=QInputDialog.getText(self,'Intercompany','مبدأ:');
            if not ok: return
            dst,ok=QInputDialog.getText(self,'Intercompany','مقصد:');
            if not ok: return
            amount,ok=QInputDialog.getInt(self,'Intercompany','مبلغ:',0,0,10**15); 
            if not ok: return
            ref,ok=QInputDialog.getText(self,'Intercompany','مرجع:');
            if not ok: return
            try: self.multi_company.create_intercompany(src,dst,amount,ref,actor=actor()); refresh_all()
            except Exception as e: QMessageBox.warning(self,'خطا',str(e))
        add.clicked.connect(add_entity); grant.clicked.connect(grant_access); toggle.clicked.connect(toggle_entity); addtx.clicked.connect(add_tx); refresh.clicked.connect(refresh_all); refresh_all()

    def supply_chain_tower_page(self, layout):
        can_manage=self.can("supply_chain.manage")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #14213d,stop:.55 #315c9b,stop:1 #00a99d);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("◉ Supply Chain Control Tower") ; title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(title)
        desc=QLabel("دید یکپارچه Procurement • Inventory • Manufacturing • Warehouse • Logistics • Delivery") ; desc.setStyleSheet("color:#eaf7ff;font-weight:700;"); hl.addWidget(desc); layout.addWidget(hero)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        dash_tab=QWidget(); dl=QVBoxLayout(dash_tab); grid=QGridLayout(); cards=[]
        keys=[("low_stock","موجودی بحرانی","▦"),("net_need","نیاز خالص","⌁"),("overdue_receipts","دریافت معوق","↙"),("delayed_shipments","محموله تأخیردار","🚚"),("backorders","Backorder","📦"),("delivery_exceptions","استثنای تحویل","⚠")]
        for i,(k,t,ic) in enumerate(keys):
            card=MetricCard(t,"-",ic); grid.addWidget(card,i//3,i%3); cards.append((k,card))
        dl.addLayout(grid); risk_label=QLabel("-"); risk_label.setStyleSheet("font-size:18px;font-weight:900;padding:14px;background:white;border-radius:14px;"); dl.addWidget(risk_label)
        buttons=QHBoxLayout(); refresh=QPushButton("به‌روزرسانی Control Tower"); snap=QPushButton("ثبت Snapshot"); snap.setEnabled(can_manage); exc=QPushButton("تشخیص Exceptionها"); exc.setEnabled(can_manage); buttons.addWidget(refresh); buttons.addWidget(exc); buttons.addWidget(snap); dl.addLayout(buttons)
        def refresh_dash():
            d=self.supply_chain_tower.dashboard(); r=self.supply_chain_tower.risk()
            for k,card in cards:
                val=d.get(k,0)
                labels=card.findChildren(QLabel)
                if labels: labels[-1].setText(f"{val:,}")
            risk_label.setText(f"ریسک کلی زنجیره: {r['overall']}%   |   تأمین {r['supply']}%   |   موجودی {r['inventory']}%   |   خرید {r['procurement']}%   |   تولید {r['production']}%   |   لجستیک {r['logistics']}%")
        def refresh_exceptions():
            if not can_manage: return
            n=self.supply_chain_tower.refresh_exceptions(self.session.get("username","system")); QMessageBox.information(self,"Control Tower",f"{n} Exception جدید شناسایی شد."); refresh_dash(); refresh_ex_table()
        def create_snapshot():
            try: no=self.supply_chain_tower.snapshot(self.session.get("username","system")); QMessageBox.information(self,"Snapshot",f"Snapshot {no} ثبت شد."); refresh_snapshots()
            except Exception as e: QMessageBox.warning(self,"Snapshot",str(e))
        refresh.clicked.connect(refresh_dash); exc.clicked.connect(refresh_exceptions); snap.clicked.connect(create_snapshot); tabs.addTab(dash_tab,"Control Tower")

        ex_tab=QWidget(); el=QVBoxLayout(ex_tab); ex_table=QTableWidget(0,7); ex_table.setHorizontalHeaderLabels(["Severity","Category","Title","Details","Status","Detected","ID"]); ex_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); el.addWidget(ex_table,1)
        def refresh_ex_table():
            rows=self.supply_chain_tower.exceptions(); ex_table.setRowCount(len(rows))
            for r,e in enumerate(rows):
                vals=[e.severity,e.category,e.title,e.details,e.status,e.detected_at.strftime('%Y-%m-%d %H:%M') if e.detected_at else '-',e.id]
                for c,v in enumerate(vals): ex_table.setItem(r,c,QTableWidgetItem(str(v)))
        refresh_ex_table(); tabs.addTab(ex_tab,"Exceptions")

        sn_tab=QWidget(); sl=QVBoxLayout(sn_tab); sn_table=QTableWidget(0,8); sn_table.setHorizontalHeaderLabels(["Snapshot","Date","Supply","Inventory","Procurement","Production","Logistics","Overall"]); sn_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sl.addWidget(sn_table,1)
        def refresh_snapshots():
            rows=self.supply_chain_tower.snapshots(); sn_table.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x.snapshot_no,x.as_of.strftime('%Y-%m-%d %H:%M') if x.as_of else '-',x.supply_risk,x.inventory_risk,x.procurement_risk,x.production_risk,x.logistics_risk,x.overall_risk]
                for c,v in enumerate(vals): sn_table.setItem(r,c,QTableWidgetItem(str(v)))
        refresh_snapshots(); tabs.addTab(sn_tab,"Risk Snapshots")
        refresh_dash()

    def compliance_page(self, layout):
        can_manage = self.can("compliance.manage")
        hero = QFrame(); hero.setStyleSheet("QFrame{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0f172a,stop:.55 #0f766e,stop:1 #06b6d4);border-radius:20px;}")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("✓ Compliance & Audit") ; title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(title)
        desc=QLabel("کنترل انطباق • Audit Trail • رویدادهای امنیتی • اقدامات حساس • Evidence • Review History"); desc.setStyleSheet("color:#e6fffb;font-weight:700;"); hl.addWidget(desc); layout.addWidget(hero)
        toolbar=QHBoxLayout(); period=QComboBox(); period.addItem("۷ روز",7); period.addItem("۳۰ روز",30); period.addItem("۹۰ روز",90); period.setCurrentIndex(1)
        refresh=QPushButton("به‌روزرسانی"); review=QPushButton("ایجاد Compliance Review"); review.setEnabled(can_manage); evidence=QPushButton("ثبت Evidence"); evidence.setEnabled(can_manage)
        toolbar.addWidget(QLabel("بازه:")); toolbar.addWidget(period); toolbar.addWidget(refresh); toolbar.addWidget(review); toolbar.addWidget(evidence); toolbar.addStretch(); layout.addLayout(toolbar)
        grid=QGridLayout(); cards=[]
        for i,(k,t,ic) in enumerate([("audit_events","Audit Events","◉"),("security_events","Security Events","⚿"),("failed_security","Failed Security","!"),("privileged_actions","Privileged Actions","♛"),("evidence","Evidence","▣"),("open_reviews","Open Reviews","◌"),("compliance_risk","Compliance Risk","△"),("health_score","Compliance Health","✓")]):
            card=MetricCard(t,"-",ic); grid.addWidget(card,i//4,i%4); cards.append((k,card))
        layout.addLayout(grid)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        audit_tab=QWidget(); al=QVBoxLayout(audit_tab); at=QTableWidget(0,6); at.setHorizontalHeaderLabels(["ID","Actor","Action","Entity","Details","Date"]); at.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); al.addWidget(at); tabs.addTab(audit_tab,"Audit Trail")
        sec_tab=QWidget(); sl=QVBoxLayout(sec_tab); st=QTableWidget(0,6); st.setHorizontalHeaderLabels(["ID","User","Event","Success","Details","Date"]); st.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sl.addWidget(st); tabs.addTab(sec_tab,"Security Events")
        priv_tab=QWidget(); pl=QVBoxLayout(priv_tab); pt=QTableWidget(0,5); pt.setHorizontalHeaderLabels(["Actor","Action","Entity","Details","Date"]); pt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); pl.addWidget(pt); tabs.addTab(priv_tab,"Privileged Actions")
        rev_tab=QWidget(); rl=QVBoxLayout(rev_tab); rt=QTableWidget(0,7); rt.setHorizontalHeaderLabels(["Review No","Scope","Status","Findings","Critical","Reviewer","Created"]); rt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); rl.addWidget(rt); tabs.addTab(rev_tab,"Reviews")
        ev_tab=QWidget(); el=QVBoxLayout(ev_tab); et=QTableWidget(0,6); et.setHorizontalHeaderLabels(["ID","Title","Category","Reference","Collected By","Created"]); et.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); el.addWidget(et); tabs.addTab(ev_tab,"Evidence")
        def refresh_page():
            try:
                d=self.compliance.dashboard(period.currentData())
                for k,card in cards: card.layout().itemAt(1).widget().setText(str(d.get(k,0)))
                rows=self.compliance.audit_events(period.currentData()); at.setRowCount(len(rows))
                for r,x in enumerate(rows):
                    for c,v in enumerate([x.id,x.actor,x.action,x.entity,x.details,x.created_at]): at.setItem(r,c,QTableWidgetItem(str(v)))
                rows=self.compliance.security_events(period.currentData()); st.setRowCount(len(rows))
                for r,x in enumerate(rows):
                    for c,v in enumerate([x.id,x.username,x.event_type,"موفق" if x.success else "ناموفق",x.details,x.created_at]): st.setItem(r,c,QTableWidgetItem(str(v)))
                rows=self.compliance.privileged_actions(period.currentData()); pt.setRowCount(len(rows))
                for r,x in enumerate(rows):
                    for c,v in enumerate([x.actor,x.action,x.entity,x.details,x.created_at]): pt.setItem(r,c,QTableWidgetItem(str(v)))
                rows=self.compliance.reviews(); rt.setRowCount(len(rows))
                for r,x in enumerate(rows):
                    for c,v in enumerate([x.review_no,x.scope,x.status,x.findings_count,x.critical_findings,x.reviewed_by,x.created_at]): rt.setItem(r,c,QTableWidgetItem(str(v)))
                rows=self.compliance.evidence(); et.setRowCount(len(rows))
                for r,x in enumerate(rows):
                    for c,v in enumerate([x.id,x.title,x.category,x.reference,x.collected_by,x.created_at]): et.setItem(r,c,QTableWidgetItem(str(v)))
            except Exception as exc: QMessageBox.warning(self,"خطا",str(exc))
        def create_review():
            scope,ok=QInputDialog.getText(self,"Compliance Review","دامنه بررسی:",text="Enterprise")
            if ok and scope.strip():
                try: QMessageBox.information(self,"موفق",self.compliance.create_review(scope,actor())); refresh_page()
                except Exception as exc: QMessageBox.warning(self,"خطا",str(exc))
        def add_evidence():
            title,ok=QInputDialog.getText(self,"Evidence","عنوان Evidence:")
            if not ok or not title.strip(): return
            ref,ok=QInputDialog.getText(self,"Evidence","Reference / سند:")
            if ok:
                try: self.compliance.add_evidence(title,"General",ref,actor()); refresh_page()
                except Exception as exc: QMessageBox.warning(self,"خطا",str(exc))
        refresh.clicked.connect(refresh_page); review.clicked.connect(create_review); evidence.clicked.connect(add_evidence); refresh_page()

    def group_consolidation_page(self, layout):
        can_manage = self.can("group.finance")
        hero = QFrame(); hero.setStyleSheet("QFrame{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #312e81,stop:1 #7c3aed);border-radius:20px;}")
        hl = QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title = QLabel("Σ  Group Consolidation")
        title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        hl.addWidget(title)
        desc = QLabel("تجمیع مالی گروه • حذف معاملات بین‌شرکتی • کنترل سود تلفیقی • تاریخچه اجرای Consolidation")
        desc.setStyleSheet("color:#f3e8ff;font-weight:700;")
        hl.addWidget(desc); layout.addWidget(hero)

        form = QGridLayout()
        period = QLineEdit(); period.setPlaceholderText("مثلاً FY2026 / Q4 2026")
        start = QLineEdit(); start.setPlaceholderText("YYYY-MM-DD")
        end = QLineEdit(); end.setPlaceholderText("YYYY-MM-DD")
        form.addWidget(QLabel("دوره"),0,0); form.addWidget(period,0,1)
        form.addWidget(QLabel("از تاریخ"),0,2); form.addWidget(start,0,3)
        form.addWidget(QLabel("تا تاریخ"),0,4); form.addWidget(end,0,5)
        run_btn = QPushButton("اجرای Consolidation")
        run_btn.setEnabled(can_manage); form.addWidget(run_btn,0,6)
        layout.addLayout(form)

        grid = QGridLayout(); cards = []
        keys = [("entities","شرکت‌های فعال","🏢"),("revenue","درآمد تلفیقی","↗"),("expense","هزینه تلفیقی","↘"),("profit_before_elimination","سود قبل از حذف","Σ"),("pending_elimination","موارد قابل حذف","↔"),("elimination_amount","مبلغ حذف","−"),("consolidated_profit","سود پس از حذف","✓")]
        for i,(k,t,ic) in enumerate(keys):
            card = MetricCard(t,"-",ic); grid.addWidget(card,i//4,i%4); cards.append((k,card))
        layout.addLayout(grid)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        pending_tab=QWidget(); pl=QVBoxLayout(pending_tab); pt=QTableWidget(0,7)
        pt.setHorizontalHeaderLabels(["ID","مبدأ","مقصد","مرجع","مبلغ","ارز","وضعیت حذف"]); pt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); pl.addWidget(pt); tabs.addTab(pending_tab,"Intercompany Elimination")
        runs_tab=QWidget(); rl=QVBoxLayout(runs_tab); rt=QTableWidget(0,7)
        rt.setHorizontalHeaderLabels(["Run No","دوره","شرکت‌ها","درآمد","هزینه","حذف","وضعیت"]); rt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); rl.addWidget(rt); tabs.addTab(runs_tab,"تاریخچه اجراها")

        def refresh():
            try:
                d=self.group_consolidation.dashboard(start.text().strip() or None,end.text().strip() or None)
                for k,card in cards:
                    card.layout().itemAt(1).widget().setText(str(d.get(k,0)))
                rows=self.group_consolidation.pending_eliminations(start.text().strip() or None,end.text().strip() or None); pt.setRowCount(len(rows))
                for r,x in enumerate(rows):
                    vals=[x.id,x.source_entity,x.target_entity,x.reference,x.amount,x.currency,x.elimination_status]
                    for c,v in enumerate(vals): pt.setItem(r,c,QTableWidgetItem(str(v)))
                hist=self.group_consolidation.runs(); rt.setRowCount(len(hist))
                for r,x in enumerate(hist):
                    vals=[x.run_no,x.period_name,x.entity_count,x.total_revenue,x.total_expense,x.elimination_amount,x.status]
                    for c,v in enumerate(vals): rt.setItem(r,c,QTableWidgetItem(str(v)))
            except Exception as exc: QMessageBox.warning(self,"خطا",str(exc))
        def execute():
            try:
                no=self.group_consolidation.execute(period.text(),start.text(),end.text(),actor=actor())
                QMessageBox.information(self,"موفق","Consolidation با موفقیت اجرا شد.\n"+no); refresh()
            except Exception as exc: QMessageBox.warning(self,"خطا",str(exc))
        run_btn.clicked.connect(execute); refresh()

    def planning_page(self, layout):
        summary = self.planning.dashboard(horizon_days=30)
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #132238,stop:.55 #385ca8,stop:1 #0aa37f);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("◫ برنامه‌ریزی تقاضا، Forecast و تأمین")
        title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(title)
        kpi=QLabel(f"اقلام: {summary['items']}   •   Forecast: {summary['forecast']:,}   •   نیاز خالص: {summary['net_requirement']:,}   •   خرید پیشنهادی: {summary['purchase']:,}   •   تولید پیشنهادی: {summary['production']:,}   •   اقلام دارای کمبود: {summary['shortages']}")
        kpi.setStyleSheet("color:white;font-weight:800;padding-top:8px;"); hl.addWidget(kpi); layout.addWidget(hero)
        tabs=QTabWidget(); layout.addWidget(tabs,1); can_manage=self.can("planning.manage")

        forecast_tab=QWidget(); fl=QVBoxLayout(forecast_tab); ff=QFormLayout()
        fp,fw,method,history,months=QComboBox(),QComboBox(),QComboBox(),QLineEdit("6"),QLineEdit("3")
        for p in self.planning.products(): fp.addItem(f"{p.sku} | {p.name}",p.id)
        fw.addItem("همه انبارها",None)
        for w in self.planning.warehouses(): fw.addItem(f"{w.code} | {w.name}",w.id)
        method.addItems(["Weighted Moving Average","Moving Average","Last Period"])
        ff.addRow("کالا",fp); ff.addRow("انبار",fw); ff.addRow("روش Forecast",method); ff.addRow("تعداد دوره تاریخی",history); ff.addRow("دوره آینده",months)
        gen=QPushButton("تولید Forecast"); ff.addRow(gen); fl.addLayout(ff)
        self.planning_forecast_table=QTableWidget(0,6); self.planning_forecast_table.setHorizontalHeaderLabels(["شروع","پایان","Forecast","روش","Confidence","وضعیت"]); self.planning_forecast_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); fl.addWidget(self.planning_forecast_table,1)
        def refresh_forecast():
            try: hp=max(1,int(history.text() or 6)); mp=max(1,int(months.text() or 3))
            except: QMessageBox.warning(self,"برنامه‌ریزی","تعداد دوره‌ها باید عدد باشد."); return
            rows=self.planning.forecast_product(fp.currentData(),fw.currentData(),mp,hp,method.currentText()); self.planning_forecast_table.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x['period_start'].strftime('%Y-%m-%d'),x['period_end'].strftime('%Y-%m-%d'),f"{x['forecast_qty']:,}",x['method'],f"{x['confidence_pct']}%","پیشنهاد"]
                for c,v in enumerate(vals): self.planning_forecast_table.setItem(r,c,QTableWidgetItem(str(v)))
            if can_manage and rows:
                ok,msg=self.planning.save_forecast(fp.currentData(),fw.currentData(),mp,hp,method.currentText(),self.session.get("username","system"));
                if not ok: QMessageBox.warning(self,"Forecast",msg)
        gen.clicked.connect(refresh_forecast); tabs.addTab(forecast_tab,"Forecast")

        history_tab=QWidget(); hl2=QVBoxLayout(history_tab); hf=QFormLayout(); hp,hw,hqty,hstart,hend,href=QComboBox(),QComboBox(),QLineEdit(),QLineEdit(),QLineEdit(),QLineEdit()
        for p in self.planning.products(): hp.addItem(f"{p.sku} | {p.name}",p.id)
        hw.addItem("همه انبارها",None)
        for w in self.planning.warehouses(): hw.addItem(f"{w.code} | {w.name}",w.id)
        for lab,w in [("کالا",hp),("انبار",hw),("تقاضا",hqty),("شروع YYYY-MM-DD",hstart),("پایان YYYY-MM-DD",hend),("مرجع",href)]: hf.addRow(lab,w)
        hs=QPushButton("ثبت سابقه تقاضا"); hf.addRow(hs); hl2.addLayout(hf)
        hs.clicked.connect(lambda: self._planning_record_demand(hp,hw,hqty,hstart,hend,href)); tabs.addTab(history_tab,"Demand History")

        policy_tab=QWidget(); pl=QVBoxLayout(policy_tab); pf=QFormLayout(); pp,pw,lead,service,safety,reorder,minq,multiple=QComboBox(),QComboBox(),QLineEdit("7"),QLineEdit("95"),QLineEdit("0"),QLineEdit("0"),QLineEdit("0"),QLineEdit("1")
        for p in self.planning.products(): pp.addItem(f"{p.sku} | {p.name}",p.id)
        pw.addItem("همه انبارها",None)
        for w in self.planning.warehouses(): pw.addItem(f"{w.code} | {w.name}",w.id)
        for lab,w in [("کالا",pp),("انبار",pw),("Lead Time (روز)",lead),("Service Level %",service),("Safety Stock",safety),("Reorder Point",reorder),("حداقل سفارش",minq),("مضرب سفارش",multiple)]: pf.addRow(lab,w)
        ps=QPushButton("ذخیره سیاست موجودی"); pf.addRow(ps); pl.addLayout(pf)
        ps.clicked.connect(lambda: self._planning_save_policy(pp,pw,lead,service,safety,reorder,minq,multiple)); tabs.addTab(policy_tab,"Safety Stock & Reorder")

        supply_tab=QWidget(); sl=QVBoxLayout(supply_tab); sf=QFormLayout(); sw=QComboBox(); sw.addItem("همه انبارها",None); [sw.addItem(f"{w.code} | {w.name}",w.id) for w in self.planning.warehouses()]; days=QLineEdit("30"); sf.addRow("انبار",sw); sf.addRow("افق برنامه‌ریزی (روز)",days); sb=QPushButton("تولید Supply Plan"); sf.addRow(sb); sl.addLayout(sf)
        self.planning_supply_table=QTableWidget(0,9); self.planning_supply_table.setHorizontalHeaderLabels(["کالا","انبار","Forecast","موجودی","رزرو","Safety","نیاز خالص","خرید","تولید"]); self.planning_supply_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sl.addWidget(self.planning_supply_table,1)
        def refresh_supply():
            try: d=max(1,int(days.text() or 30))
            except: QMessageBox.warning(self,"Supply Plan","افق باید عدد باشد."); return
            rows=self.planning.build_supply_plan(sw.currentData(),d,6,self.session.get("username","system")); self.planning_supply_table.setRowCount(len(rows))
            for r,(p,w,plan,reorder) in enumerate(rows):
                vals=[p.sku,w.code,f"{plan.forecast_qty:,}",f"{plan.on_hand_qty:,}",f"{plan.reserved_qty:,}",f"{plan.safety_stock_qty:,}",f"{plan.net_requirement_qty:,}",f"{plan.suggested_purchase_qty:,}",f"{plan.suggested_production_qty:,}"]
                for c,v in enumerate(vals): self.planning_supply_table.setItem(r,c,QTableWidgetItem(str(v)))
        sb.clicked.connect(refresh_supply); tabs.addTab(supply_tab,"Supply Plan")

    def _planning_record_demand(self,p,w,q,start,end,ref):
        if not self.can("planning.manage"): QMessageBox.warning(self,"دسترسی","مجوز مدیریت برنامه‌ریزی ندارید."); return
        try:
            ps=datetime.strptime(start.text().strip(),"%Y-%m-%d"); pe=datetime.strptime(end.text().strip(),"%Y-%m-%d")
            ok,msg=self.planning.record_demand(p.currentData(),w.currentData(),ps,pe,int(q.text() or 0),"Manual",ref.text().strip(),self.session.get("username","system")); QMessageBox.information(self,"Demand History",msg) if ok else QMessageBox.warning(self,"Demand History",msg)
        except Exception as e: QMessageBox.warning(self,"Demand History",str(e))

    def _planning_save_policy(self,p,w,lead,service,safety,reorder,minq,multiple):
        if not self.can("planning.manage"): QMessageBox.warning(self,"دسترسی","مجوز مدیریت برنامه‌ریزی ندارید."); return
        try:
            from app.db.models import SessionLocal as DBSessionLocal, SafetyStockPolicy
            with DBSessionLocal() as s:
                obj=s.query(SafetyStockPolicy).filter_by(product_id=p.currentData(),warehouse_id=w.currentData()).first()
                if not obj: obj=SafetyStockPolicy(product_id=p.currentData(),warehouse_id=w.currentData()); s.add(obj)
                obj.lead_time_days=max(1,int(lead.text() or 7)); obj.service_level_pct=max(1,min(99,int(service.text() or 95))); obj.safety_stock_qty=max(0,int(safety.text() or 0)); obj.reorder_point_qty=max(0,int(reorder.text() or 0)); obj.min_order_qty=max(0,int(minq.text() or 0)); obj.order_multiple=max(1,int(multiple.text() or 1)); obj.updated_at=datetime.utcnow(); s.commit()
            QMessageBox.information(self,"برنامه‌ریزی","سیاست موجودی ذخیره شد.")
        except Exception as e: QMessageBox.warning(self,"برنامه‌ریزی",str(e))

    def manufacturing_page(self, layout):
        summary = self.manufacturing.dashboard()
        hero = QFrame()
        hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #14213d,stop:.55 #315c9b,stop:1 #00a99d);border-radius:20px;")
        hl = QVBoxLayout(hero); hl.setContentsMargins(24,20,24,20)
        title = QLabel("🏭 تولید، MRP و بهای تمام‌شده")
        title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        hl.addWidget(title)
        kpi = QLabel(f"سفارش‌ها: {summary['orders']}   •   فعال: {summary['active']}   •   تکمیل‌شده: {summary['completed']}   •   تولید: {summary['produced_qty']}/{summary['planned_qty']}   •   پیشرفت: {summary['completion_pct']}%   •   هزینه ثبت‌شده: {summary['production_cost']:,}")
        kpi.setStyleSheet("color:white;font-weight:800;padding-top:8px;")
        hl.addWidget(kpi); layout.addWidget(hero)

        tabs = QTabWidget(); layout.addWidget(tabs, 1)
        can_manage = self.can("manufacturing.manage")

        bom_tab = QWidget(); bl = QVBoxLayout(bom_tab)
        form = QHBoxLayout()
        product = QComboBox(); products = self.manufacturing.products()
        for p in products: product.addItem(f"{p.sku} | {p.name}", p.id)
        version = QLineEdit("1.0"); version.setPlaceholderText("نسخه BOM")
        qty = QLineEdit("1"); qty.setPlaceholderText("مقدار پایه")
        create = QPushButton("ایجاد BOM")
        for w in (product, version, qty, create): form.addWidget(w)
        bl.addLayout(form)
        table = QTableWidget(0, 5); table.setHorizontalHeaderLabels(["ID","محصول","نسخه","مقدار","وضعیت"]); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); bl.addWidget(table,1)
        def refresh_bom():
            rows=self.manufacturing.boms(); table.setRowCount(len(rows))
            for r,(b,p) in enumerate(rows):
                vals=[b.id,p.name,b.version,b.quantity,b.status]
                for c,v in enumerate(vals): table.setItem(r,c,QTableWidgetItem(str(v)))
        def create_bom():
            ok,msg=self.manufacturing.create_bom(product.currentData(),version.text(),qty.text(),actor=self.session['username'])
            QMessageBox.information(self,"BOM",str(msg)); refresh_bom()
        create.setEnabled(can_manage); create.clicked.connect(create_bom); refresh_bom(); tabs.addTab(bom_tab,"BOM")

        wo_tab=QWidget(); wl=QVBoxLayout(wo_tab); f=QHBoxLayout()
        wp=QComboBox();
        for p in products: wp.addItem(f"{p.sku} | {p.name}",p.id)
        wqty=QLineEdit("1"); wqty.setPlaceholderText("تعداد")
        wbom=QComboBox(); wbom.addItem("بدون BOM",None)
        for b,p in self.manufacturing.boms(): wbom.addItem(f"#{b.id} {p.name} v{b.version}",b.id)
        make=QPushButton("ایجاد سفارش تولید"); f.addWidget(wp);f.addWidget(wqty);f.addWidget(wbom);f.addWidget(make);wl.addLayout(f)
        wt=QTableWidget(0,7);wt.setHorizontalHeaderLabels(["سفارش","محصول","برنامه","تولید","وضعیت","شروع","پایان"]);wt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);wl.addWidget(wt,1)
        def refresh_wo():
            rows=self.manufacturing.work_orders();wt.setRowCount(len(rows))
            for r,(o,p) in enumerate(rows):
                vals=[o.order_no,p.name,o.planned_qty,o.produced_qty,o.status,o.actual_start or '-',o.actual_finish or '-']
                for c,v in enumerate(vals):wt.setItem(r,c,QTableWidgetItem(str(v)))
        def make_wo():
            ok,msg=self.manufacturing.create_work_order(wp.currentData(),wqty.text(),wbom.currentData(),self.session['username']);QMessageBox.information(self,"سفارش تولید",str(msg));refresh_wo()
        make.setEnabled(can_manage);make.clicked.connect(make_wo);refresh_wo();tabs.addTab(wo_tab,"Production Orders")

        act_tab=QWidget(); al=QVBoxLayout(act_tab); af=QHBoxLayout()
        order=QComboBox(); orders=self.manufacturing.work_orders()
        for o,p in orders: order.addItem(f"{o.order_no} | {p.name} | {o.status}",o.id)
        wh=QComboBox(); warehouses=self.manufacturing.warehouses()
        for w in warehouses: wh.addItem(f"{w.code} | {w.name}",w.id)
        issue=QPushButton("مصرف مواد BOM"); receive_qty=QLineEdit("1"); receive=QPushButton("ثبت رسید تولید"); cost=QLineEdit("0"); cost_type=QComboBox();cost_type.addItems(["Material","Labor","Machine","Overhead","Other"]);addcost=QPushButton("ثبت هزینه")
        for x in (order,wh,issue,receive_qty,receive,cost_type,cost,addcost):af.addWidget(x)
        al.addLayout(af)
        note=QLabel("مصرف مواد مستقیماً با StockMovement از موجودی انبار کسر می‌شود؛ رسید تولید به موجودی اضافه و هزینه تقریبی تولید محاسبه می‌شود.");note.setWordWrap(True);note.setStyleSheet("background:white;padding:10px;border-radius:10px;");al.addWidget(note);tabs.addTab(act_tab,"Shop Floor / Cost")
        def do_issue():
            ok,msg=self.manufacturing.issue_materials(order.currentData(),wh.currentData(),self.session['username']);QMessageBox.information(self,"مصرف مواد",str(msg))
        def do_receive():
            ok,msg=self.manufacturing.receive_production(order.currentData(),wh.currentData(),receive_qty.text(),self.session['username']);QMessageBox.information(self,"رسید تولید",str(msg))
        def do_cost():
            ok,msg=self.manufacturing.add_production_cost(order.currentData(),cost_type.currentText(),cost.text(),actor=self.session['username']);QMessageBox.information(self,"هزینه تولید",str(msg))
        issue.setEnabled(can_manage);receive.setEnabled(can_manage);addcost.setEnabled(can_manage);issue.clicked.connect(do_issue);receive.clicked.connect(do_receive);addcost.clicked.connect(do_cost)

        mrp_tab=QWidget();ml=QVBoxLayout(mrp_tab);mf=QHBoxLayout();mp=QComboBox()
        for p in products:mp.addItem(f"{p.sku} | {p.name}",p.id)
        md=QLineEdit("10");mw=QComboBox();
        for w in warehouses:mw.addItem(f"{w.code} | {w.name}",w.id)
        calc=QPushButton("محاسبه MRP");mf.addWidget(mp);mf.addWidget(md);mf.addWidget(mw);mf.addWidget(calc);ml.addLayout(mf)
        mr=QTableWidget(0,5);mr.setHorizontalHeaderLabels(["برنامه","جزء","نیاز ناخالص","موجودی","تأمین برنامه‌ریزی‌شده"]);mr.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);ml.addWidget(mr,1);tabs.addTab(mrp_tab,"MRP")
        def do_mrp():
            ok,msg=self.manufacturing.create_mrp_plan(mp.currentData(),md.text(),mw.currentData(),self.session['username']);QMessageBox.information(self,"MRP",str(msg));
        calc.setEnabled(can_manage);calc.clicked.connect(do_mrp)
        adv_tab=QWidget(); av=QVBoxLayout(adv_tab)
        af=QHBoxLayout(); ap=QComboBox()
        for p in products: ap.addItem(f"{p.sku} | {p.name}",p.id)
        aq=QLineEdit("10"); aw=QComboBox();
        for w in warehouses: aw.addItem(f"{w.code} | {w.name}",w.id)
        mrp2=QPushButton("MRP چندسطحی"); af.addWidget(ap); af.addWidget(aq); af.addWidget(aw); af.addWidget(mrp2); av.addLayout(af)
        pt=QTableWidget(0,7); pt.setHorizontalHeaderLabels(["برنامه تامین","محصول","مقدار","کسری","موعد","اولویت","وضعیت"]); pt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); av.addWidget(pt,1)
        rowf=QHBoxLayout(); selected=QComboBox(); convert=QPushButton("تبدیل به Production Order"); schedule=QPushButton("زمان‌بندی سفارش"); snap=QPushButton("ثبت WIP Snapshot"); rowf.addWidget(selected,1); rowf.addWidget(convert); rowf.addWidget(schedule); rowf.addWidget(snap); av.addLayout(rowf)
        wip=QLabel(); wip.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:12px;padding:10px;font-weight:800;"); av.addWidget(wip)
        def refresh_adv():
            rows=self.manufacturing.planned_orders(); pt.setRowCount(len(rows)); selected.clear()
            for r,(po,p) in enumerate(rows):
                vals=[po.order_no,p.name,po.quantity,po.shortage_qty,po.due_date or '-',po.priority,po.status]
                for c,v in enumerate(vals): pt.setItem(r,c,QTableWidgetItem(str(v)))
                selected.addItem(f"{po.order_no} | {p.name} | {po.quantity}",po.id)
            d=self.manufacturing.wip_dashboard(); wip.setText(f"WIP Snapshots: {d['snapshots']}  •  WIP Open: {d['open_wip']:,}  •  Closed Value: {d['completed_value']:,}  •  Total WIP Value: {d['wip_value']:,}")
        def run_mrp2():
            ok,msg=self.manufacturing.multi_level_mrp(ap.currentData(),aq.text(),aw.currentData(),self.session['username']); QMessageBox.information(self,"MRP چندسطحی",str(msg)); refresh_adv()
        def do_convert():
            ok,msg=self.manufacturing.convert_planned_order(selected.currentData(),self.session['username']); QMessageBox.information(self,"Planned Order",str(msg)); refresh_adv()
        def do_schedule():
            orders=self.manufacturing.work_orders();
            if not orders: QMessageBox.information(self,"زمان‌بندی","سفارش تولیدی وجود ندارد."); return
            wo_id=orders[0][0].id
            ok,msg=self.manufacturing.schedule_work_order(wo_id,self.session['username']); QMessageBox.information(self,"ظرفیت تولید",str(msg))
        def do_snap():
            orders=self.manufacturing.work_orders();
            if not orders: QMessageBox.information(self,"WIP","سفارش تولیدی وجود ندارد."); return
            ok,msg=self.manufacturing.create_wip_snapshot(orders[0][0].id,self.session['username']); QMessageBox.information(self,"WIP",str(msg)); refresh_adv()
        mrp2.setEnabled(can_manage); convert.setEnabled(can_manage); schedule.setEnabled(can_manage); snap.setEnabled(can_manage)
        mrp2.clicked.connect(run_mrp2); convert.clicked.connect(do_convert); schedule.clicked.connect(do_schedule); snap.clicked.connect(do_snap); refresh_adv(); tabs.addTab(adv_tab,"Advanced Planning")

        shop_tab=QWidget(); sl=QVBoxLayout(shop_tab)
        sf=QHBoxLayout(); swo=QComboBox(); sops=QComboBox(); operator=QLineEdit(); operator.setPlaceholderText("نام اپراتور")
        for o,p in self.manufacturing.work_orders(): swo.addItem(f"{o.order_no} | {p.name}",o.id)
        def load_ops():
            sops.clear(); oid=swo.currentData()
            if not oid: return
            with DBSessionLocal() as db:
                wo=db.get(ManufacturingWorkOrder,oid)
                if wo:
                    routing=db.query(ManufacturingRouting).filter_by(product_id=wo.product_id,status='Active').order_by(ManufacturingRouting.id.desc()).first()
                    if routing:
                        for op in db.query(ManufacturingRoutingOperation).filter_by(routing_id=routing.id,status='Active').order_by(ManufacturingRoutingOperation.sequence_no).all(): sops.addItem(f"{op.sequence_no} | {op.operation_name}",op.id)
        create_exec=QPushButton("ایجاد اجرای عملیات"); start_exec=QPushButton("شروع"); finish_exec=QPushButton("تکمیل عملیات"); refresh_exec=QPushButton("بازخوانی")
        for x in (swo,sops,operator,create_exec,start_exec,finish_exec,refresh_exec): sf.addWidget(x)
        sl.addLayout(sf)
        et=QTableWidget(0,8); et.setHorizontalHeaderLabels(["ID","سفارش","عملیات","Work Center","اپراتور","وضعیت","خوب","ضایعات"]); et.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sl.addWidget(et,1)
        tf=QHBoxLayout(); tw=QComboBox(); tops=QComboBox(); ttype=QComboBox(); ttype.addItems(["Labor","Machine","Setup"]); minutes=QLineEdit("60"); rate=QLineEdit("0"); addtime=QPushButton("ثبت زمان")
        for o,pd in self.manufacturing.work_orders(): tw.addItem(f"{o.order_no} | {pd.name}",o.id)
        for x in (tw,tops,ttype,minutes,rate,addtime): tf.addWidget(x)
        sl.addLayout(tf)
        df=QHBoxLayout(); dwc=QComboBox(); dmins=QLineEdit("30"); dreason=QComboBox(); dreason.addItems(["Breakdown","Setup","Material Shortage","Quality Hold","Changeover","Other"]); adddown=QPushButton("ثبت توقف")
        with DBSessionLocal() as db:
            for wc in db.query(ManufacturingWorkCenter).filter_by(status='Active').order_by(ManufacturingWorkCenter.code).all(): dwc.addItem(f"{wc.code} | {wc.name}",wc.id)
        for x in (dwc,dmins,dreason,adddown): df.addWidget(x)
        sl.addLayout(df)
        dash=QLabel(); dash.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:12px;padding:10px;font-weight:800;"); sl.addWidget(dash)
        def refresh_exec_data():
            rows=self.manufacturing.execution_rows(); et.setRowCount(len(rows))
            for r,(e,wo,op,wc) in enumerate(rows):
                vals=[e.id,wo.order_no,op.operation_name,wc.code if wc else '-',e.operator_name,e.status,e.good_qty,e.scrap_qty]
                for c,v in enumerate(vals): et.setItem(r,c,QTableWidgetItem(str(v)))
            d=self.manufacturing.shop_floor_dashboard(); dash.setText(f"Executions: {d['executions']} • Running: {d['running']} • Completed: {d['completed']} • Good: {d['good_qty']} • Scrap: {d['scrap_qty']} • Rework: {d['rework_qty']} • Time Cost: {d['time_cost']:,} • Downtime: {d['downtime_minutes']} min • Yield: {d['quality_yield']}%")
        def create_exec_fn():
            ok,msg=self.manufacturing.create_operation_execution(swo.currentData(),sops.currentData(),operator.text(),self.session['username']); QMessageBox.information(self,"Shop Floor",str(msg)); refresh_exec_data()
        def start_fn():
            rows=self.manufacturing.execution_rows();
            if rows: QMessageBox.information(self,"Shop Floor",self.manufacturing.start_operation(rows[0][0].id,self.session['username'])[1]); refresh_exec_data()
        def finish_fn():
            rows=self.manufacturing.execution_rows();
            if rows: QMessageBox.information(self,"Shop Floor",self.manufacturing.finish_operation(rows[0][0].id,rows[0][0].planned_qty,0,0,self.session['username'])[1]); refresh_exec_data()
        def addtime_fn():
            ok,msg=self.manufacturing.add_time_entry(tw.currentData(),tops.currentData(),None,operator.text(),ttype.currentText(),minutes.text(),rate.text(),self.session['username']); QMessageBox.information(self,"زمان تولید",str(msg)); refresh_exec_data()
        def adddown_fn():
            ok,msg=self.manufacturing.add_downtime(dwc.currentData(),dmins.text(),dreason.currentText(),None,self.session['username']); QMessageBox.information(self,"توقف",str(msg)); refresh_exec_data()
        def load_time_ops():
            tops.clear(); oid=tw.currentData()
            if not oid:return
            with DBSessionLocal() as db:
                wo=db.get(ManufacturingWorkOrder,oid)
                if wo:
                    routing=db.query(ManufacturingRouting).filter_by(product_id=wo.product_id,status='Active').order_by(ManufacturingRouting.id.desc()).first()
                    if routing:
                        for op in db.query(ManufacturingRoutingOperation).filter_by(routing_id=routing.id,status='Active').order_by(ManufacturingRoutingOperation.sequence_no).all(): tops.addItem(f"{op.sequence_no} | {op.operation_name}",op.id)
        swo.currentIndexChanged.connect(load_ops); tw.currentIndexChanged.connect(load_time_ops); create_exec.setEnabled(can_manage); start_exec.setEnabled(can_manage); finish_exec.setEnabled(can_manage); addtime.setEnabled(can_manage); adddown.setEnabled(can_manage); refresh_exec.clicked.connect(refresh_exec_data); create_exec.clicked.connect(create_exec_fn); start_exec.clicked.connect(start_fn); finish_exec.clicked.connect(finish_fn); addtime.clicked.connect(addtime_fn); adddown.clicked.connect(adddown_fn); load_ops(); load_time_ops(); refresh_exec_data(); tabs.addTab(shop_tab,"Shop Floor Execution")

        # Phase 87 — Advanced Quality Management
        quality_tab = QWidget(); ql = QVBoxLayout(quality_tab)
        q = QualityService(); qsum = q.dashboard()
        qhero = QFrame(); qhero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0f766e,stop:.55 #14b8a6,stop:1 #2563eb);border-radius:18px;")
        qhl = QVBoxLayout(qhero); qhl.setContentsMargins(22,18,22,18)
        qt = QLabel("🧪 مدیریت کیفیت — بازرسی، نمونه‌برداری، NCR و CAPA")
        qt.setStyleSheet("color:white;font-size:22px;font-weight:900;")
        qhl.addWidget(qt)
        qk = QLabel(f"بازرسی: {qsum['inspections']}  •  در انتظار: {qsum['pending']}  •  قبول: {qsum['passed']}  •  مردود: {qsum['failed']}  •  Yield: {qsum['yield_pct']}%  •  NCR باز: {qsum['open_nc']}  •  قرنطینه: {qsum['quarantine']}  •  CAPA باز: {qsum['open_capa']}")
        qk.setStyleSheet("color:white;font-weight:800;padding-top:7px;"); qhl.addWidget(qk); ql.addWidget(qhero)
        qtabs = QTabWidget(); ql.addWidget(qtabs, 1); qmanage = self.can('quality.manage') or self.can('manufacturing.manage')

        itab = QWidget(); il = QVBoxLayout(itab)
        f = QHBoxLayout(); itype = QComboBox(); itype.addItems(['Incoming','In-Process','Final','Supplier','Customer Return'])
        etype = QComboBox(); etype.addItems(['Product','Material','Production Order','Supplier','Customer Return'])
        eid = QLineEdit(); eid.setPlaceholderText('شناسه مرجع / محصول')
        inspector = QLineEdit(); inspector.setPlaceholderText('بازرس')
        notes = QLineEdit(); notes.setPlaceholderText('یادداشت')
        create_i = QPushButton('ایجاد بازرسی')
        for w in (itype, etype, eid, inspector, notes, create_i): f.addWidget(w)
        il.addLayout(f)
        ir = QHBoxLayout(); inspections = QComboBox(); complete = QPushButton('تکمیل / ثبت نتیجه')
        result = QComboBox(); result.addItems(['Pass','Fail','Pending']); refresh_i = QPushButton('↻ بروزرسانی');
        ir.addWidget(inspections,2); ir.addWidget(result); ir.addWidget(complete); ir.addWidget(refresh_i); il.addLayout(ir)
        itable = QTableWidget(0,6); itable.setHorizontalHeaderLabels(['ID','شماره','نوع','مرجع','نتیجه','بازرس']); itable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); il.addWidget(itable,1)
        def refresh_inspections():
            rows=q.inspections(); itable.setRowCount(len(rows)); inspections.clear()
            for row in rows:
                inspections.addItem(f'#{row.id} | {row.inspection_no} | {row.inspection_type} | {row.result}', row.id)
                vals=[row.id,row.inspection_no,row.inspection_type,row.entity_id,row.result,row.inspector]
                for c,v in enumerate(vals): itable.setItem(itable.rowCount()-len(rows)+rows.index(row),c,QTableWidgetItem(str(v)))
        def create_i_fn():
            ok,msg=q.create_inspection(itype.currentText(),etype.currentText(),eid.text(),inspector.text(),self.session['username'],notes.text()); QMessageBox.information(self,'Quality',str(msg)); refresh_inspections()
        def complete_fn():
            ok,msg=q.complete_inspection(inspections.currentData(),result.currentText(),self.session['username']); QMessageBox.information(self,'Quality',str(msg)); refresh_inspections()
        create_i.setEnabled(qmanage); complete.setEnabled(qmanage); create_i.clicked.connect(create_i_fn); complete.clicked.connect(complete_fn); refresh_i.clicked.connect(refresh_inspections); refresh_inspections(); qtabs.addTab(itab,'Inspection')

        ptab = QWidget(); pl = QVBoxLayout(ptab); pf=QHBoxLayout(); insp=QComboBox(); pname=QLineEdit(); pname.setPlaceholderText('پارامتر'); spec=QLineEdit(); spec.setPlaceholderText('Specification'); measured=QLineEdit(); measured.setPlaceholderText('Measured'); unit=QLineEdit(); unit.setPlaceholderText('Unit'); pres=QComboBox(); pres.addItems(['Pending','Pass','Fail']); addp=QPushButton('ثبت پارامتر');
        for w in (insp,pname,spec,measured,unit,pres,addp): pf.addWidget(w)
        pl.addLayout(pf); samplef=QHBoxLayout(); ssize=QLineEdit('1'); ssize.setPlaceholderText('Sample Size'); acc=QLineEdit('1'); acc.setPlaceholderText('Accepted'); rej=QLineEdit('0'); rej.setPlaceholderText('Rejected'); adds=QPushButton('ثبت نمونه'); samplef.addWidget(ssize); samplef.addWidget(acc); samplef.addWidget(rej); samplef.addWidget(adds); pl.addLayout(samplef)
        def load_insp_combo():
            insp.clear()
            for row in q.inspections(): insp.addItem(f'#{row.id} {row.inspection_no}',row.id)
        def addp_fn(): ok,msg=q.add_parameter(insp.currentData(),pname.text(),spec.text(),measured.text(),unit.text(),pres.currentText()); QMessageBox.information(self,'Quality',str(msg))
        def adds_fn(): ok,msg=q.add_sample(insp.currentData(),ssize.text(),acc.text(),rej.text()); QMessageBox.information(self,'Quality',str(msg))
        addp.setEnabled(qmanage); adds.setEnabled(qmanage); addp.clicked.connect(addp_fn); adds.clicked.connect(adds_fn); load_insp_combo(); qtabs.addTab(ptab,'Parameters & Sampling')

        htab = QWidget(); hl2=QVBoxLayout(htab); hf=QHBoxLayout(); hp=QComboBox(); hw=QComboBox();
        for pdt in q.products(): hp.addItem(f'{pdt.sku} | {pdt.name}',pdt.id)
        for wh in q.warehouses(): hw.addItem(f'{wh.code} | {wh.name}',wh.id)
        hqty=QLineEdit('1'); hqty.setPlaceholderText('Quantity'); hnote=QLineEdit(); hnote.setPlaceholderText('Reference / reason'); hold=QPushButton('قرنطینه');
        for w in (insp,hp,hw,hqty,hnote,hold): pass
        hf.addWidget(insp); hf.addWidget(hp); hf.addWidget(hw); hf.addWidget(hqty); hf.addWidget(hnote); hf.addWidget(hold); hl2.addLayout(hf)
        holdcombo=QComboBox(); disp=QComboBox(); disp.addItems(['Release','Reject','Rework']); applydisp=QPushButton('اعمال تعیین تکلیف'); refresh_h=QPushButton('↻ بروزرسانی'); hr=QHBoxLayout(); hr.addWidget(holdcombo,3); hr.addWidget(disp); hr.addWidget(applydisp); hr.addWidget(refresh_h); hl2.addLayout(hr)
        htable=QTableWidget(0,6); htable.setHorizontalHeaderLabels(['ID','Inspection','Product','Warehouse','Qty','Status']); htable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); hl2.addWidget(htable,1)
        def refresh_holds():
            rows=q.holds(); htable.setRowCount(len(rows)); holdcombo.clear()
            for r,row in enumerate(rows):
                holdcombo.addItem(f'#{row.id} | inspection {row.inspection_id} | qty {row.quantity} | {row.status}',row.id)
                vals=[row.id,row.inspection_id,row.product_id,row.warehouse_id,row.quantity,row.status]
                for c,v in enumerate(vals): htable.setItem(r,c,QTableWidgetItem(str(v)))
        def hold_fn(): ok,msg=q.quarantine(insp.currentData(),hp.currentData(),hw.currentData(),hqty.text(),hnote.text(),self.session['username']); QMessageBox.information(self,'Quality',str(msg)); refresh_holds()
        def disp_fn(): ok,msg=q.dispose_hold(holdcombo.currentData(),disp.currentText(),self.session['username']); QMessageBox.information(self,'Quality',str(msg)); refresh_holds()
        hold.setEnabled(qmanage); applydisp.setEnabled(qmanage); hold.clicked.connect(hold_fn); applydisp.clicked.connect(disp_fn); refresh_h.clicked.connect(refresh_holds); refresh_holds(); qtabs.addTab(htab,'Quarantine & Disposition')

        nctab=QWidget(); nl=QVBoxLayout(nctab); nf=QHBoxLayout(); nci=QComboBox(); ncat=QLineEdit(); ncat.setPlaceholderText('Category'); nsev=QComboBox(); nsev.addItems(['Low','Medium','High','Critical']); root=QLineEdit(); root.setPlaceholderText('Root Cause'); corr=QLineEdit(); corr.setPlaceholderText('Corrective Action'); addnc=QPushButton('ثبت NCR');
        for w in (nci,nsev,ncat,root,corr,addnc): nf.addWidget(w)
        nl.addLayout(nf); capa_owner=QLineEdit(); capa_owner.setPlaceholderText('CAPA Owner'); capa_action=QLineEdit(); capa_action.setPlaceholderText('CAPA Action'); addcapa=QPushButton('ایجاد CAPA'); cr=QHBoxLayout(); cr.addWidget(capa_owner); cr.addWidget(capa_action); cr.addWidget(addcapa); nl.addLayout(cr)
        nct=QTableWidget(0,5); nct.setHorizontalHeaderLabels(['NC No','Inspection','Severity','Category','Status']); nct.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); nl.addWidget(nct,1)
        def load_nc():
            with DBSessionLocal() as db:
                rows=db.query(QualityNonconformance).order_by(QualityNonconformance.id.desc()).limit(200).all()
            nct.setRowCount(len(rows)); nci.clear()
            for r,row in enumerate(rows):
                nci.addItem(f'#{row.id} {row.nc_no}',row.id)
                for c,v in enumerate([row.nc_no,row.inspection_id,row.severity,row.category,row.status]): nct.setItem(r,c,QTableWidgetItem(str(v)))
        def addnc_fn(): ok,msg=q.create_nonconformance(nci.currentData(),nsev.currentText(),ncat.text(),root.text(),corr.text(),self.session['username']); QMessageBox.information(self,'NCR',str(msg)); load_nc()
        def addcapa_fn(): ok,msg=q.create_capa(nci.currentData(),'Corrective',capa_owner.text(),capa_action.text()); QMessageBox.information(self,'CAPA',str(msg))
        addnc.setEnabled(qmanage); addcapa.setEnabled(qmanage); addnc.clicked.connect(addnc_fn); addcapa.clicked.connect(addcapa_fn); load_nc(); qtabs.addTab(nctab,'NCR & CAPA')

        # Phase 88 — Advanced Procurement & Supplier Quality
        sq = SupplierQualityService(); sqtab = QWidget(); sql = QVBoxLayout(sqtab)
        sqsum = sq.dashboard()
        sh = QFrame(); sh.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7c2d12,stop:.55 #ea580c,stop:1 #dc2626);border-radius:16px;")
        shl=QVBoxLayout(sh); st=QLabel("🏢 کیفیت تأمین‌کنندگان و Procurement Control"); st.setStyleSheet("color:white;font-size:21px;font-weight:900;"); shl.addWidget(st)
        sk=QLabel(f"تأمین‌کنندگان: {sqsum['suppliers']} • تأییدشده: {sqsum['approved']} • پرریسک: {sqsum['high_risk']} • میانگین امتیاز: {sqsum['avg_score']} • NCR: {sqsum['ncr']} • CAPA باز: {sqsum['open_capa']}"); sk.setStyleSheet("color:white;font-weight:800;padding-top:6px;"); shl.addWidget(sk); sql.addWidget(sh)
        sf=QHBoxLayout(); ssup=QComboBox(); [ssup.addItem(f"{x.code} | {x.name}",x.id) for x in sq.suppliers()]; sqty=QLineEdit('100'); sqrej=QLineEdit('0'); spo=QLineEdit(); spo.setPlaceholderText('Purchase Order ID (اختیاری)'); sins=QLineEdit(); sins.setPlaceholderText('Inspector'); sinsnotes=QLineEdit(); sinsnotes.setPlaceholderText('Notes'); screate=QPushButton('ثبت Incoming Inspection')
        for w in (ssup,sqty,sqrej,spo,sins,sinsnotes,screate): sf.addWidget(w)
        sql.addLayout(sf)
        nr=QHBoxLayout(); nsev=QComboBox(); nsev.addItems(['Low','Medium','High','Critical']); ncat=QLineEdit('Supplier Quality'); nroot=QLineEdit(); nroot.setPlaceholderText('Root Cause'); nact=QLineEdit(); nact.setPlaceholderText('Corrective Action'); nncr=QPushButton('ثبت Supplier NCR');
        for w in (nsev,ncat,nroot,nact,nncr): nr.addWidget(w)
        sql.addLayout(nr)
        cr=QHBoxLayout(); capa_owner=QLineEdit(); capa_owner.setPlaceholderText('CAPA Owner'); capa_action=QLineEdit(); capa_action.setPlaceholderText('CAPA Action'); capa_days=QLineEdit('14'); capab=QPushButton('ثبت Supplier CAPA'); appr=QPushButton('درخواست Approval'); approve=QPushButton('Approve'); reject=QPushButton('Reject'); refreshsq=QPushButton('↻ بروزرسانی')
        for w in (capa_owner,capa_action,capa_days,capab,appr,approve,reject,refreshsq): cr.addWidget(w)
        sql.addLayout(cr)
        sqtable=QTableWidget(0,10); sqtable.setHorizontalHeaderLabels(['Supplier','Score','Grade','Risk','Pass %','Defect %','Inspections','Failures','NCR','Open CAPA']); sqtable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sql.addWidget(sqtable,1)
        def refresh_sq():
            rows=sq.scorecard(); sqtable.setRowCount(len(rows))
            for r,row in enumerate(rows):
                vals=[row['supplier'],row['score'],row['grade'],row['risk'],row['pass_rate'],row['defect_rate'],row['inspections'],row['failures'],row['ncr'],row['open_capa']]
                for c,v in enumerate(vals): sqtable.setItem(r,c,QTableWidgetItem(str(v)))
        def create_sq_inspection():
            try: poid=int(spo.text()) if spo.text().strip() else None
            except: poid=None
            ok,msg=sq.create_incoming_inspection(ssup.currentData(),sqty.text(),sqrej.text(),poid,sins.text(),self.session['username'],sinsnotes.text()); QMessageBox.information(self,'Supplier Quality',str(msg)); refresh_sq()
        def create_ncr():
            ok,msg=sq.create_supplier_ncr(ssup.currentData(),None,nsev.currentText(),ncat.text(),nroot.text(),nact.text(),self.session['username']); QMessageBox.information(self,'Supplier NCR',str(msg)); refresh_sq()
        def create_capa():
            ok,msg=sq.create_supplier_capa(ssup.currentData(),None,'Corrective',capa_owner.text(),capa_action.text(),capa_days.text(),self.session['username']); QMessageBox.information(self,'Supplier CAPA',str(msg)); refresh_sq()
        def request_approval():
            ok,msg=sq.request_approval(ssup.currentData(),'Quality',self.session['username']); QMessageBox.information(self,'Approval',str(msg)); refresh_sq()
        def decide(status):
            rows=sq.approvals();
            if not rows: QMessageBox.information(self,'Approval','درخواست تأیید موجود نیست.'); return
            ok,msg=sq.decide_approval(rows[0].id,status,self.session['username']); QMessageBox.information(self,'Approval',str(msg)); refresh_sq()
        can_sq=self.can('quality.manage') or self.can('manufacturing.manage') or self.can('procurement.manage')
        for b in (screate,nncr,capab,appr,approve,reject): b.setEnabled(can_sq)
        screate.clicked.connect(create_sq_inspection); nncr.clicked.connect(create_ncr); capab.clicked.connect(create_capa); appr.clicked.connect(request_approval); approve.clicked.connect(lambda:decide('Approved')); reject.clicked.connect(lambda:decide('Rejected')); refreshsq.clicked.connect(refresh_sq); refresh_sq(); qtabs.addTab(sqtab,'Supplier Quality & Procurement')

        info=QLabel("این Phase هسته Manufacturing را به Inventory متصل می‌کند و BOM، Routing، Work Center، Production Order، Material Issue، Production Receipt، Production Cost و MRP را در یک ماژول قرار می‌دهد.");info.setWordWrap(True);info.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:13px;color:#526078;");layout.addWidget(info)

    def erp_module_center_page(self, layout):
        summary = self.erp_modules.summary()
        hero = QFrame()
        hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #211d5f,stop:.55 #6d5dfc,stop:1 #00a99d);border-radius:20px;")
        hl = QVBoxLayout(hero); hl.setContentsMargins(24,22,24,22)
        title = QLabel("مرکز جامع ماژول‌های AshkanERP")
        title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        desc = QLabel("معماری ERP از مالی و حسابداری تا تولید، زنجیره تأمین، منابع انسانی، CRM، خدمات و تحلیل مدیریت در یک نقشه واحد.")
        desc.setWordWrap(True); desc.setStyleSheet("color:#eef2ff;font-size:13px;")
        hl.addWidget(title); hl.addWidget(desc)
        kpi = QLabel(f"مجموع ماژول‌ها: {summary['total']}    •    فعال: {summary['active']}    •    جدید: {summary['new']}    •    در حال توسعه: {summary['developing']}")
        kpi.setStyleSheet("color:white;font-weight:800;padding-top:8px;")
        hl.addWidget(kpi); layout.addWidget(hero)

        filters = QHBoxLayout()
        status = QComboBox(); status.addItems(["همه وضعیت‌ها", "فعال", "جدید", "در حال توسعه"])
        search = QLineEdit(); search.setPlaceholderText("جستجوی ماژول...")
        filters.addWidget(status); filters.addWidget(search, 1); layout.addLayout(filters)

        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["ماژول", "نام فارسی", "وضعیت", "حوزه"])
        table.setAlternatingRowColors(True); table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(table, 1)

        category_map = {}
        for cat, keys in MODULE_CATEGORIES:
            for key in keys: category_map[key] = cat

        def refresh():
            q = search.text().strip().lower(); st = status.currentText()
            rows = []
            for en, fa, module_status, key in ERP_MODULES:
                if st != "همه وضعیت‌ها" and module_status != st: continue
                if q and q not in en.lower() and q not in fa.lower() and q not in key.lower(): continue
                rows.append((en, fa, module_status, category_map.get(key, "سازمانی")))
            table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                for c, value in enumerate(row): table.setItem(r, c, QTableWidgetItem(str(value)))
        status.currentIndexChanged.connect(refresh); search.textChanged.connect(refresh); refresh()

        note = QLabel("راهبرد توسعه: ماژول‌های موجود حفظ شده‌اند و حوزه‌های Manufacturing، Quality، Service، Tax، POS/Omnichannel، Demand Planning، Subscription، Intercompany و Consolidation به هسته ERP اضافه شده‌اند تا توسعه بعدی روی یک معماری واحد انجام شود.")
        note.setWordWrap(True); note.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:13px;color:#526078;")
        layout.addWidget(note)

    def ux_ui_page(self, layout):
        hero = QFrame()
        hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.55 #6d5dfc,stop:1 #00a99d);border-radius:20px;")
        hl = QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title = QLabel("✦ UX / UI و دسترس‌پذیری")
        title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        hl.addWidget(title)
        desc = QLabel("یکپارچه‌سازی تجربه کاربری، خوانایی، تمرکز صفحه‌کلید، RTL/LTR و دسترس‌پذیری در کل AshkanERP")
        desc.setWordWrap(True); desc.setStyleSheet("color:#eaf7ff;font-weight:700;")
        hl.addWidget(desc); layout.addWidget(hero)

        card = QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        form = QFormLayout(card); form.setContentsMargins(20,18,20,18); form.setSpacing(14)
        scale = QComboBox(); scale.addItem("Compact — 12pt", 12); scale.addItem("Standard — 13pt", 13); scale.addItem("Large — 15pt", 15); scale.setCurrentIndex(1)
        contrast = QCheckBox("حالت کنتراست بالاتر")
        form.addRow("اندازه متن", scale); form.addRow("دسترس‌پذیری", contrast)
        apply_btn = QPushButton("اعمال تنظیمات")
        apply_btn.setAccessibleName("اعمال تنظیمات دسترس‌پذیری")
        form.addRow(apply_btn); layout.addWidget(card)

        checklist = QFrame(); checklist.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        cl = QVBoxLayout(checklist); cl.setContentsMargins(20,18,20,18)
        ct = QLabel("استانداردهای فعال")
        ct.setStyleSheet("font-size:17px;font-weight:900;color:#28324b;")
        cl.addWidget(ct)
        for item in [
            "✓ پشتیبانی RTL برای محیط فارسی و LTR برای محیط انگلیسی",
            "✓ Focus واضح برای کنترل‌های تعاملی",
            "✓ Accessible Name برای دکمه‌ها و فیلدهای اصلی",
            "✓ Tooltip برای کنترل‌های قابل تعامل",
            "✓ Table / Tab / Scrollbar styling یکپارچه",
            "✓ عدم تغییر یا حذف داده‌های کسب‌وکار در این Phase",
        ]:
            label = QLabel(item); label.setStyleSheet("color:#526078;padding:5px;"); cl.addWidget(label)
        layout.addWidget(checklist)
        layout.addStretch()

        def apply_settings():
            set_application_font(int(scale.currentData()))
            toggle_high_contrast(contrast.isChecked())
            apply_accessibility(self)
            QMessageBox.information(self, "UX / UI", "تنظیمات تجربه کاربری اعمال شد.")
        apply_btn.clicked.connect(apply_settings)

    def show_page(self, key):
        if key not in self.page_buttons:
            return
        button, index, title = self.page_buttons[key]
        self.pages.setCurrentIndex(index)
        self.page_title.setText(title)
        for k, (b, _, _) in self.page_buttons.items():
            b.setProperty("active", k == key)
            b.style().unpolish(b)
            b.style().polish(b)
            b.update()

    def make_table(self, layout, headers, rows):
        """Populate an existing QTableWidget or create one inside a layout.

        A number of ERP pages keep a table widget and refresh it repeatedly.
        Older code passed that widget directly to this helper, while other
        pages pass a QLayout. Supporting both forms prevents accidental
        QTableWidget.addWidget/addLayout API errors during page construction.
        """
        if isinstance(layout, QTableWidget):
            table = layout
            table.clear()
            table.setColumnCount(len(headers))
            table.setRowCount(len(rows))
            table.setHorizontalHeaderLabels(headers)
        else:
            table = QTableWidget(len(rows), len(headers))
            table.setHorizontalHeaderLabels(headers)
            layout.addWidget(table)

        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                table.setItem(i, j, QTableWidgetItem(str(value)))
        table.resizeColumnsToContents()
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def dashboard(self, layout):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 8, 0)
        bl.setSpacing(18)

        hero = QFrame()
        hero.setStyleSheet(
            "background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #251b85,stop:.48 #5c4cf0,stop:1 #00b8a9);border-radius:22px;"
        )
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(30, 26, 30, 26)
        title = QLabel(f"سلام {self.session['full_name'] or self.session['username']} 👋")
        title.setStyleSheet("color:white;font-size:28px;font-weight:900;")
        hl.addWidget(title)
        role = AuthService().role_title(self.session["id"])
        sub = QLabel(f"{role}  •  {len(self.permissions)} مجوز فعال  •  محیط مدیریت سازمان")
        sub.setStyleSheet("color:#eaf7ff;font-size:14px;")
        hl.addWidget(sub)
        bl.addWidget(hero)

        data = self.service.dashboard()
        metric_defs = [
            ("کاربران", data.get("users", 0), "♙"),
            ("نقش‌ها", data.get("roles", 0), "◆"),
            ("گردش‌کارها", data.get("workflows", 0), "↻"),
            ("در انتظار تأیید", data.get("pending", 0), "⌛"),
            ("اعلان‌های خوانده‌نشده", data.get("notifications", 0), "●"),
            ("اسناد", data.get("documents", 0), "▣"),
            ("گزارش‌ها", data.get("reports", 0), "▤"),
        ]
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        for i, (title_text, value, icon) in enumerate(metric_defs):
            grid.addWidget(MetricCard(title_text, value, icon), i // 4, i % 4)
        bl.addLayout(grid)

        lower = QHBoxLayout()
        chart_card = QFrame()
        chart_card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(18, 16, 18, 16)
        chart_title = QLabel("نمایش وضعیت ماژول‌های مدیریتی")
        chart_title.setStyleSheet("font-size:16px;font-weight:900;color:#28324b;")
        chart_layout.addWidget(chart_title)
        values = [
            data.get("users", 0), data.get("roles", 0), data.get("workflows", 0),
            data.get("documents", 0), data.get("reports", 0)
        ]
        chart_layout.addWidget(MiniBarChart(values, ["Users", "Roles", "WF", "Docs", "Reports"]))
        lower.addWidget(chart_card, 2)

        activity = QFrame()
        activity.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        al = QVBoxLayout(activity)
        al.setContentsMargins(18, 16, 18, 16)
        at = QLabel("وضعیت دسترسی")
        at.setStyleSheet("font-size:16px;font-weight:900;color:#28324b;")
        al.addWidget(at)
        items = [
            ("احراز هویت", "فعال"),
            ("RBAC", "فعال"),
            ("Audit Log", "فعال" if self.can("audit.view") else "محدود"),
            ("پشتیبان‌گیری", "فعال" if self.can("backup.manage") else "محدود"),
            ("Workflow", "فعال" if self.can("workflow.manage") else "محدود"),
        ]
        for label, status in items:
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addStretch()
            s = QLabel(status)
            s.setStyleSheet("color:#14866d;font-weight:800;")
            row.addWidget(s)
            al.addLayout(row)
        al.addStretch()
        lower.addWidget(activity, 1)
        bl.addLayout(lower)

        tip = QLabel("دسترسی هر کاربر بر اساس Role و Permission تعیین می‌شود؛ ماژول‌های غیرمجاز در منوی کناری نمایش داده نمی‌شوند.")
        tip.setStyleSheet("color:#728099;padding:4px;")
        bl.addWidget(tip)
        bl.addStretch()

        scroll.setWidget(body)
        layout.addWidget(scroll)

    def inventory_page(self, layout):
        layout.addWidget(QLabel("مدیریت کالا، انبار، موجودی و گردش کالا"))
        tabs=QTabWidget()
        products_page=QWidget(); pl=QVBoxLayout(products_page)
        product_form=QFormLayout()
        sku,name,barcode,sale,purchase,minimum=[QLineEdit() for _ in range(6)]
        category,unit=QComboBox(),QComboBox()
        for c in self.inventory.categories(): category.addItem(c.name,c.id)
        for x in self.inventory.units(): unit.addItem(x.name,x.id)
        for label,w in [("کد کالا",sku),("نام کالا",name),("گروه",category),("واحد",unit),("بارکد",barcode),("قیمت فروش (ریال)",sale),("قیمت خرید (ریال)",purchase),("حداقل موجودی",minimum)]:
            product_form.addRow(label,w)
        add_product=QPushButton("ثبت کالا"); product_form.addRow(add_product); pl.addLayout(product_form)
        self.inventory_products_table=QVBoxLayout(); pl.addLayout(self.inventory_products_table)
        add_product.clicked.connect(lambda: self._inventory_add_product(sku,name,category,unit,barcode,sale,purchase,minimum))
        self._refresh_inventory_products()
        tabs.addTab(products_page,"کالاها")

        warehouses_page=QWidget(); wl=QVBoxLayout(warehouses_page)
        wf=QFormLayout(); wcode,wname,wloc=QLineEdit(),QLineEdit(),QLineEdit()
        wf.addRow("کد انبار",wcode); wf.addRow("نام انبار",wname); wf.addRow("موقعیت",wloc)
        wsave=QPushButton("ثبت انبار"); wf.addRow(wsave); wl.addLayout(wf)
        wsave.clicked.connect(lambda: self._inventory_add_warehouse(wcode,wname,wloc))
        self.inventory_warehouses_table=QVBoxLayout(); wl.addLayout(self.inventory_warehouses_table)
        self._refresh_inventory_warehouses()
        tabs.addTab(warehouses_page,"انبارها")

        movements_page=QWidget(); ml=QVBoxLayout(movements_page)
        mf=QFormLayout(); product,warehouse,mtype,qty,cost,ref,notes=QComboBox(),QComboBox(),QComboBox(),QLineEdit(),QLineEdit(),QLineEdit(),QLineEdit()
        self._fill_inventory_combos(product,warehouse)
        mtype.addItem("رسید","RECEIPT"); mtype.addItem("حواله","ISSUE"); mtype.addItem("موجودی اول دوره","OPENING"); mtype.addItem("برگشت","RETURN")
        for label,w in [("کالا",product),("انبار",warehouse),("نوع گردش",mtype),("تعداد",qty),("بهای واحد",cost),("مرجع",ref),("توضیحات",notes)]:
            mf.addRow(label,w)
        msave=QPushButton("ثبت گردش"); mf.addRow(msave); ml.addLayout(mf)
        msave.clicked.connect(lambda: self._inventory_move(product,warehouse,mtype,qty,cost,ref,notes))
        tabs.addTab(movements_page,"رسید و حواله")

        transfer_page=QWidget(); tl=QVBoxLayout(transfer_page)
        tf=QFormLayout(); tp,src,dst,tq,tr=QComboBox(),QComboBox(),QComboBox(),QLineEdit(),QLineEdit()
        self._fill_inventory_combos(tp,src); self._fill_warehouse_combo(dst)
        for label,w in [("کالا",tp),("انبار مبدأ",src),("انبار مقصد",dst),("تعداد",tq),("مرجع",tr)]:
            tf.addRow(label,w)
        tsave=QPushButton("انتقال کالا"); tf.addRow(tsave); tl.addLayout(tf)
        tsave.clicked.connect(lambda: self._inventory_transfer(tp,src,dst,tq,tr))
        tabs.addTab(transfer_page,"انتقال بین انبارها")

        stock_page=QWidget(); sl=QVBoxLayout(stock_page)
        refresh=QPushButton("به‌روزرسانی موجودی"); refresh.clicked.connect(self._refresh_inventory_stock)
        sl.addWidget(refresh); self.inventory_stock_table=QVBoxLayout(); sl.addLayout(self.inventory_stock_table)
        self._refresh_inventory_stock()
        tabs.addTab(stock_page,"موجودی لحظه‌ای")

        availability_page=QWidget(); al=QVBoxLayout(availability_page)
        al.addWidget(QLabel("موجودی فیزیکی، رزرو شده و موجودی قابل فروش را در سطح هر انبار بررسی کنید."))
        ar=QPushButton("به‌روزرسانی موجودی قابل فروش"); ar.clicked.connect(self._refresh_inventory_availability)
        al.addWidget(ar); self.inventory_availability_table=QVBoxLayout(); al.addLayout(self.inventory_availability_table)
        self._refresh_inventory_availability()
        tabs.addTab(availability_page,"موجودی قابل فروش")

        reservation_page=QWidget(); rl=QVBoxLayout(reservation_page)
        rf=QFormLayout(); rp,rw,rq,rr,rn=QComboBox(),QComboBox(),QLineEdit(),QLineEdit(),QLineEdit()
        self._fill_inventory_combos(rp,rw)
        for label,w in [("کالا",rp),("انبار",rw),("تعداد رزرو",rq),("مرجع",rr),("توضیحات",rn)]: rf.addRow(label,w)
        rsave=QPushButton("رزرو موجودی"); rf.addRow(rsave); rl.addLayout(rf)
        rsave.clicked.connect(lambda: self._inventory_reserve(rp,rw,rq,rr,rn))
        rrefresh=QPushButton("به‌روزرسانی رزروها"); rrefresh.clicked.connect(self._refresh_inventory_reservations)
        rl.addWidget(rrefresh); self.inventory_reservations_table=QVBoxLayout(); rl.addLayout(self.inventory_reservations_table)
        self._refresh_inventory_reservations()
        tabs.addTab(reservation_page,"رزرو موجودی")

        count_page=QWidget(); cl=QVBoxLayout(count_page)
        cf=QFormLayout(); cw=QComboBox(); self._fill_warehouse_combo(cw); cnotes=QLineEdit()
        cf.addRow("انبار",cw); cf.addRow("یادداشت",cnotes)
        ccreate=QPushButton("ایجاد برگه شمارش"); cf.addRow(ccreate); cl.addLayout(cf)
        self.inventory_count_combo=QComboBox(); cl.addWidget(self.inventory_count_combo)
        ccreate.clicked.connect(lambda: self._inventory_create_count(cw,cnotes))
        copen=QPushButton("نمایش شمارش انتخاب‌شده"); copen.clicked.connect(self._refresh_inventory_count_lines)
        cfinal=QPushButton("نهایی‌سازی و اعمال مغایرت‌ها"); cfinal.clicked.connect(self._inventory_finalize_count)
        cl.addWidget(copen); cl.addWidget(cfinal)
        self.inventory_count_table=QTableWidget(); self.inventory_count_table.setColumnCount(5); self.inventory_count_table.setHorizontalHeaderLabels(["کالا","سیستم","شمارش واقعی","مغایرت","یادداشت"]); self.inventory_count_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); cl.addWidget(self.inventory_count_table)
        tabs.addTab(count_page,"انبارگردانی")

        reorder_page=QWidget(); ol=QVBoxLayout(reorder_page)
        ol.addWidget(QLabel("اقلامی که موجودی قابل فروش آن‌ها از حداقل موجودی کمتر است."))
        ob=QPushButton("به‌روزرسانی پیشنهاد تأمین"); ob.clicked.connect(self._refresh_inventory_reorder)
        ol.addWidget(ob); self.inventory_reorder_table=QVBoxLayout(); ol.addLayout(self.inventory_reorder_table)
        self._refresh_inventory_reorder()
        tabs.addTab(reorder_page,"پیشنهاد تأمین")

        trace_page=QWidget(); trl=QVBoxLayout(trace_page)
        trl.addWidget(QLabel("ردیابی کامل کالا بر اساس Batch/Lot، تاریخ انقضا و Serial Number"))
        trtabs=QTabWidget()
        batch_tab=QWidget(); bl=QVBoxLayout(batch_tab); bf=QFormLayout()
        bp,bw,bno,bqty,bexp,bref,bnotes=QComboBox(),QComboBox(),QLineEdit(),QLineEdit(),QLineEdit(),QLineEdit(),QLineEdit()
        self._fill_inventory_combos(bp,bw)
        for label,w in [("کالا",bp),("انبار",bw),("شماره Batch/Lot",bno),("تعداد",bqty),("انقضا (YYYY-MM-DD)",bexp),("مرجع",bref),("توضیحات",bnotes)]: bf.addRow(label,w)
        bsave=QPushButton("ثبت Batch"); bf.addRow(bsave); bl.addLayout(bf)
        bsave.clicked.connect(lambda: self._inventory_create_batch(bp,bw,bno,bqty,bexp,bref,bnotes))
        brefresh=QPushButton("به‌روزرسانی Batchها"); brefresh.clicked.connect(self._refresh_inventory_batches); bl.addWidget(brefresh)
        self.inventory_batches_table=QVBoxLayout(); bl.addLayout(self.inventory_batches_table); self._refresh_inventory_batches()
        trtabs.addTab(batch_tab,"Batch / Lot")

        serial_tab=QWidget(); sl2=QVBoxLayout(serial_tab); sf=QFormLayout()
        sp,sw,sno,sref,snotes=QComboBox(),QComboBox(),QLineEdit(),QLineEdit(),QLineEdit()
        self._fill_inventory_combos(sp,sw)
        for label,w in [("کالا",sp),("انبار",sw),("شماره Serial",sno),("مرجع",sref),("توضیحات",snotes)]: sf.addRow(label,w)
        ssave=QPushButton("ثبت Serial"); sf.addRow(ssave); sl2.addLayout(sf)
        ssave.clicked.connect(lambda: self._inventory_register_serial(sp,sw,sno,sref,snotes))
        srefresh=QPushButton("به‌روزرسانی Serialها"); srefresh.clicked.connect(self._refresh_inventory_serials); sl2.addWidget(srefresh)
        self.inventory_serials_table=QVBoxLayout(); sl2.addLayout(self.inventory_serials_table); self._refresh_inventory_serials()
        trtabs.addTab(serial_tab,"Serial Number")

        expiry_tab=QWidget(); el=QVBoxLayout(expiry_tab); ef=QFormLayout(); days=QLineEdit("30"); ef.addRow("هشدار انقضا تا چند روز",days); eb=QPushButton("نمایش اقلام نزدیک انقضا"); ef.addRow(eb); el.addLayout(ef)
        self.inventory_expiry_table=QVBoxLayout(); el.addLayout(self.inventory_expiry_table)
        eb.clicked.connect(lambda: self._refresh_inventory_expiry(days)); self._refresh_inventory_expiry(days)
        trtabs.addTab(expiry_tab,"هشدار انقضا")

        trace_history_tab=QWidget(); hl=QVBoxLayout(trace_history_tab); hb=QPushButton("به‌روزرسانی تاریخچه Traceability"); hb.clicked.connect(self._refresh_inventory_trace_history); hl.addWidget(hb); self.inventory_trace_table=QVBoxLayout(); hl.addLayout(self.inventory_trace_table); self._refresh_inventory_trace_history(); trtabs.addTab(trace_history_tab,"تاریخچه ردیابی")
        trl.addWidget(trtabs); tabs.addTab(trace_page,"Traceability")

        costing_page=QWidget(); cst=QVBoxLayout(costing_page)
        cst.addWidget(QLabel("ارزش‌گذاری پیشرفته موجودی و محاسبه بهای تمام‌شده بر اساس گردش‌های واقعی انبار"))
        cf=QFormLayout(); costing_method=QComboBox()
        costing_method.addItems(self.inventory.costing_methods())
        cf.addRow("روش ارزش‌گذاری",costing_method)
        cst_refresh=QPushButton("محاسبه و به‌روزرسانی")
        cf.addRow(cst_refresh); cst.addLayout(cf)
        self.inventory_costing_summary=QLabel("-"); self.inventory_costing_summary.setStyleSheet("font-weight:800;padding:10px;")
        cst.addWidget(self.inventory_costing_summary)
        cst.addWidget(QLabel("ارزش موجودی به تفکیک کالا و انبار"))
        self.inventory_valuation_table=QVBoxLayout(); cst.addLayout(self.inventory_valuation_table)
        cst.addWidget(QLabel("بهای تمام‌شده خروج کالا"))
        self.inventory_cogs_table=QVBoxLayout(); cst.addLayout(self.inventory_cogs_table)
        cst.addWidget(QLabel("حاشیه سود فاکتورهای فروش"))
        self.inventory_margin_table=QVBoxLayout(); cst.addLayout(self.inventory_margin_table)
        cst_refresh.clicked.connect(lambda: self._refresh_inventory_costing(costing_method))
        self._refresh_inventory_costing(costing_method)
        tabs.addTab(costing_page,"هزینه و ارزش‌گذاری")

        financial_page=QWidget(); fl=QVBoxLayout(financial_page)
        fl.addWidget(QLabel("یکپارچه‌سازی بهای تمام‌شده با حسابداری و تحلیل سودآوری موجودی"))
        ff=QFormLayout(); fin_method=QComboBox(); fin_method.addItems(self.inventory.costing_methods())
        ff.addRow("روش محاسبه بهای تمام‌شده",fin_method)
        fin_refresh=QPushButton("محاسبه سودآوری")
        adjust_btn=QPushButton("ثبت تعدیلات بهای تمام‌شده در حسابداری")
        ff.addRow(fin_refresh); ff.addRow(adjust_btn); fl.addLayout(ff)
        self.inventory_profit_summary=QLabel("-"); self.inventory_profit_summary.setStyleSheet("font-weight:800;padding:10px;")
        fl.addWidget(self.inventory_profit_summary)
        fl.addWidget(QLabel("سودآوری به تفکیک فاکتور، مشتری، کالا و انبار"))
        self.inventory_profitability_table=QVBoxLayout(); fl.addLayout(self.inventory_profitability_table)
        fl.addWidget(QLabel("مقایسه بهای ثبت‌شده حسابداری با بهای واقعی ارزش‌گذاری"))
        self.inventory_adjustment_table=QVBoxLayout(); fl.addLayout(self.inventory_adjustment_table)
        fin_refresh.clicked.connect(lambda: self._refresh_inventory_financial(fin_method))
        adjust_btn.clicked.connect(lambda: self._post_inventory_cost_adjustments(fin_method))
        self._refresh_inventory_financial(fin_method)
        tabs.addTab(financial_page,"سودآوری و حسابداری")

        # Phase 89 — Enterprise Warehouse Execution
        wh_page=QWidget(); wl89=QVBoxLayout(wh_page)
        wl89.addWidget(QLabel("مدیریت موقعیت، Putaway، Picking، Packing و تأمین مجدد در سطح Enterprise"))
        kpi=QLabel("-"); kpi.setStyleSheet("font-weight:800;padding:10px;"); wl89.addWidget(kpi)
        wtabs=QTabWidget()

        loc_tab=QWidget(); ll=QVBoxLayout(loc_tab); lf=QFormLayout(); lw,lcode,lname,ltype,lcap=QComboBox(),QLineEdit(),QLineEdit(),QComboBox(),QLineEdit("0")
        self._fill_warehouse_combo(lw); ltype.addItems(["Storage","Receiving","Picking","Packing","Quarantine","Dispatch"]); lf.addRow("انبار",lw); lf.addRow("کد موقعیت",lcode); lf.addRow("نام",lname); lf.addRow("نوع",ltype); lf.addRow("ظرفیت",lcap); lb=QPushButton("ثبت موقعیت"); lf.addRow(lb); ll.addLayout(lf)
        self.inventory_locations_table=QVBoxLayout(); ll.addLayout(self.inventory_locations_table); lb.clicked.connect(lambda:self._inventory_add_location(lw,lcode,lname,ltype,lcap)); self._refresh_inventory_locations(); wtabs.addTab(loc_tab,"Bin / Location")

        task_tab=QWidget(); tl89=QVBoxLayout(task_tab); tf=QFormLayout(); tw,tp,tt,tq,tprio,tref=QComboBox(),QComboBox(),QComboBox(),QLineEdit(),QComboBox(),QLineEdit(); self._fill_warehouse_combo(tw); self._fill_inventory_combos(tp,tw); tt.addItems(["PICK","PUTAWAY","MOVE","COUNT"]); tprio.addItems(["Low","Normal","High","Critical"]);
        for lab,w in [("انبار",tw),("کالا",tp),("نوع وظیفه",tt),("تعداد",tq),("اولویت",tprio),("مرجع",tref)]: tf.addRow(lab,w)
        tb=QPushButton("ایجاد وظیفه انبار"); tf.addRow(tb); tl89.addLayout(tf); tb.clicked.connect(lambda:self._inventory_create_task(tw,tt,tp,tq,tprio,tref)); trb=QPushButton("به‌روزرسانی وظایف"); trb.clicked.connect(self._refresh_inventory_tasks); tl89.addWidget(trb); self.inventory_tasks_table=QVBoxLayout(); tl89.addLayout(self.inventory_tasks_table); self._refresh_inventory_tasks(); wtabs.addTab(task_tab,"Warehouse Tasks")

        pack_tab=QWidget(); pl89=QVBoxLayout(pack_tab); pf=QFormLayout(); pw,pp,pq,ptype,pref=QComboBox(),QComboBox(),QLineEdit(),QComboBox(),QLineEdit(); self._fill_warehouse_combo(pw); self._fill_product_combo(pp); ptype.addItems(["Box","Pallet","Envelope","Crate"]);
        for lab,w in [("انبار",pw),("کالا",pp),("تعداد",pq),("نوع بسته",ptype),("مرجع",pref)]: pf.addRow(lab,w)
        pb=QPushButton("ثبت Packing"); pf.addRow(pb); pl89.addLayout(pf); pb.clicked.connect(lambda:self._inventory_create_pack(pw,pp,pq,ptype,pref)); pl89.addWidget(QLabel("بارکد کالا در بسته به‌صورت خودکار ثبت می‌شود.")); wtabs.addTab(pack_tab,"Packing")

        rep_tab=QWidget(); rl89=QVBoxLayout(rep_tab); rf=QFormLayout(); rw2,rp2,rmin,rmax,rord,rlead=QComboBox(),QComboBox(),QLineEdit(),QLineEdit(),QLineEdit(),QLineEdit("0"); self._fill_warehouse_combo(rw2); self._fill_product_combo(rp2);
        for lab,w in [("انبار",rw2),("کالا",rp2),("حداقل",rmin),("حداکثر",rmax),("مقدار سفارش",rord),("Lead Time (روز)",rlead)]: rf.addRow(lab,w)
        rb=QPushButton("ذخیره قانون تأمین مجدد"); rf.addRow(rb); rl89.addLayout(rf); rb.clicked.connect(lambda:self._inventory_set_replenishment(rp2,rw2,rmin,rmax,rord,rlead)); rr=QPushButton("به‌روزرسانی قوانین"); rr.clicked.connect(self._refresh_inventory_replenishment); rl89.addWidget(rr); self.inventory_replenishment_table=QVBoxLayout(); rl89.addLayout(self.inventory_replenishment_table); self._refresh_inventory_replenishment(); wtabs.addTab(rep_tab,"Replenishment")

        dash_tab=QWidget(); dl89=QVBoxLayout(dash_tab); db=QPushButton("به‌روزرسانی داشبورد انبار"); dl89.addWidget(db); dash=QLabel("-"); dash.setStyleSheet("font-size:16px;font-weight:800;padding:15px;"); dl89.addWidget(dash); db.clicked.connect(lambda:self._refresh_inventory_warehouse_dashboard(dash)); self._refresh_inventory_warehouse_dashboard(dash); wtabs.addTab(dash_tab,"Warehouse Dashboard")
        wl89.addWidget(wtabs); tabs.addTab(wh_page,"🏬 عملیات پیشرفته انبار")

        # Phase 90 — Barcode & Warehouse Automation
        scan_tab=QWidget(); sl=QVBoxLayout(scan_tab)
        sf=QFormLayout(); sw90,saction,sbarcode,sqty,sloc,sref=QComboBox(),QComboBox(),QLineEdit(),QLineEdit("1"),QComboBox(),QLineEdit()
        self._fill_warehouse_combo(sw90); saction.addItems(["LOOKUP","PUTAWAY","PICK","PACK","COUNT"])
        sf.addRow("انبار",sw90); sf.addRow("عملیات",saction); sf.addRow("Barcode / SKU",sbarcode); sf.addRow("تعداد",sqty); sf.addRow("موقعیت",sloc); sf.addRow("مرجع",sref)
        start=QPushButton("شروع جلسه اسکن"); scan=QPushButton("📷 ثبت اسکن"); end=QPushButton("پایان جلسه"); refresh=QPushButton("به‌روزرسانی اسکن‌ها")
        sf.addRow(start,scan); sf.addRow(end,refresh); sl.addLayout(sf)
        self.phase90_scan_session=None
        def refresh_locs():
            sloc.clear(); sloc.addItem("بدون موقعیت",None)
            for loc,_w in self.inventory.warehouse_locations(sw90.currentData()): sloc.addItem(f"{loc.code} — {loc.name}",loc.id)
        sw90.currentIndexChanged.connect(refresh_locs); refresh_locs()
        def start_session():
            if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
            ok,msg=self.inventory.start_scan_session(sw90.currentData(),self.session["username"],"Desktop Scanner")
            if ok:
                self.phase90_scan_session=msg; QMessageBox.information(self,"Scanner",f"جلسه اسکن {msg} شروع شد.")
            else: QMessageBox.warning(self,"Scanner",msg)
        def do_scan():
            if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
            if not self.phase90_scan_session: QMessageBox.warning(self,"Scanner","ابتدا جلسه اسکن را شروع کنید."); return
            ok,msg=self.inventory.record_barcode_scan(self._scan_session_id(self.phase90_scan_session),sbarcode.text(),saction.currentText(),sqty.text(),sloc.currentData(),sref.text(),self.session["username"])
            QMessageBox.information(self,"Barcode" if ok else "خطا",msg)
            if ok: sbarcode.clear(); self._refresh_phase90_scans(scan_table,sw90.currentData())
        def end_session():
            if not self.phase90_scan_session: return
            sid=self._scan_session_id(self.phase90_scan_session); ok,msg=self.inventory.end_scan_session(sid,self.session["username"]); QMessageBox.information(self,"Scanner" if ok else "خطا",msg); self.phase90_scan_session=None
        start.clicked.connect(start_session); scan.clicked.connect(do_scan); end.clicked.connect(end_session)
        scan_table=QVBoxLayout(); sl.addWidget(QLabel("آخرین عملیات Scanner")); sl.addLayout(scan_table); refresh.clicked.connect(lambda:self._refresh_phase90_scans(scan_table,sw90.currentData())); self._refresh_phase90_scans(scan_table,sw90.currentData())
        wtabs.addTab(scan_tab,"📷 Barcode Scanner")

        auto_tab=QWidget(); al90=QVBoxLayout(auto_tab); af=QFormLayout(); aw,astrategy,aproduct,aqty=QComboBox(),QComboBox(),QComboBox(),QLineEdit("1"); self._fill_warehouse_combo(aw); self._fill_product_combo(aproduct); astrategy.addItems(["FEFO","FIFO"]); af.addRow("انبار",aw); af.addRow("کالا",aproduct); af.addRow("تعداد",aqty); af.addRow("روش برداشت",astrategy); al90.addLayout(af)
        plan_btn=QPushButton("📦 ساخت Pick Plan"); wave_btn=QPushButton("🌊 ایجاد Wave Batch از وظایف باز"); al90.addWidget(plan_btn); al90.addWidget(wave_btn); plan_table=QVBoxLayout(); al90.addWidget(QLabel("پیشنهاد برداشت بر اساس FEFO/FIFO")); al90.addLayout(plan_table)
        def make_plan():
            plan,status=self.inventory.fifo_fefo_pick_plan(aproduct.currentData(),aw.currentData(),aqty.text(),astrategy.currentText()); self.make_table(plan_table,["Batch","Lot","Qty","Expiry"],[(x["batch_id"],x["lot_no"],x["quantity"],x["expiry_date"] or "—") for x in plan]); QMessageBox.information(self,"Pick Plan",("برنامه برداشت آماده شد." if status=="OK" else "موجودی Batch برای این مقدار کافی نیست."))
        def make_wave():
            if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
            ok,msg=self.inventory.create_wave_batch(aw.currentData(),astrategy.currentText(),"Normal",self.session["username"]); QMessageBox.information(self,"Wave Batch" if ok else "خطا",msg)
        plan_btn.clicked.connect(make_plan); wave_btn.clicked.connect(make_wave); wtabs.addTab(auto_tab,"⚡ Automation / FEFO-FIFO")

        layout.addWidget(tabs)

    def _fill_product_combo(self, combo):
        combo.clear()
        for p in self.inventory.products(): combo.addItem(f"{p.sku} | {p.name}", p.id)

    def _inventory_add_location(self,w,code,name,typ,cap):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.add_location(w.currentData(),code.text(),name.text(),typ.currentText(),cap.text(),self.session["username"]); QMessageBox.information(self,"موقعیت" if ok else "خطا",msg)
        if ok: self._refresh_inventory_locations()

    def _refresh_inventory_locations(self):
        if not hasattr(self,"inventory_locations_table"): return
        while self.inventory_locations_table.count():
            x=self.inventory_locations_table.takeAt(0);
            if x.widget(): x.widget().deleteLater()
        rows=[(l.code,l.name,w.code,l.location_type,l.capacity_qty) for l,w in self.inventory.warehouse_locations()]
        self.make_table(self.inventory_locations_table,["Bin","نام","انبار","نوع","ظرفیت"],rows)

    def _inventory_create_task(self,w,typ,p,q,prio,ref):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.create_warehouse_task(w.currentData(),typ.currentText(),p.currentData(),q.text(),priority=prio.currentText(),reference=ref.text(),actor=self.session["username"]); QMessageBox.information(self,"وظیفه" if ok else "خطا",msg)
        if ok: self._refresh_inventory_tasks()

    def _refresh_inventory_tasks(self):
        if not hasattr(self,"inventory_tasks_table"): return
        while self.inventory_tasks_table.count():
            x=self.inventory_tasks_table.takeAt(0);
            if x.widget(): x.widget().deleteLater()
        rows=[(t.task_no,t.task_type,p.sku if p else "—",t.quantity,t.priority,t.status,t.reference) for t,p,w in self.inventory.warehouse_tasks()]
        self.make_table(self.inventory_tasks_table,["Task","نوع","SKU","تعداد","اولویت","وضعیت","مرجع"],rows)

    def _inventory_create_pack(self,w,p,q,typ,ref):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.create_pack(w.currentData(),p.currentData(),q.text(),typ.currentText(),ref.text(),self.session["username"]); QMessageBox.information(self,"Packing" if ok else "خطا",msg)

    def _inventory_set_replenishment(self,p,w,mn,mx,ro,lead):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.set_replenishment_rule(p.currentData(),w.currentData(),mn.text(),mx.text(),ro.text(),lead.text()); QMessageBox.information(self,"تأمین مجدد" if ok else "خطا",msg)
        if ok: self._refresh_inventory_replenishment()

    def _refresh_inventory_replenishment(self):
        if not hasattr(self,"inventory_replenishment_table"): return
        while self.inventory_replenishment_table.count():
            x=self.inventory_replenishment_table.takeAt(0);
            if x.widget(): x.widget().deleteLater()
        rows=[(p.sku,p.name,w.code,r.min_qty,r.max_qty,r.reorder_qty,r.lead_time_days) for r,p,w in self.inventory.replenishment_rules()]
        self.make_table(self.inventory_replenishment_table,["SKU","کالا","انبار","حداقل","حداکثر","سفارش","Lead Time"],rows)

    def _scan_session_id(self, session_no):
        for x,_w in self.inventory.scan_sessions():
            if x.session_no==session_no: return x.id
        return None

    def _refresh_phase90_scans(self, layout, warehouse_id=None):
        while layout.count():
            item=layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        rows=[]
        for x,p,loc in self.inventory.recent_barcode_scans(warehouse_id):
            rows.append((x.barcode,p.sku if p else "—",x.action,x.quantity,loc.code if loc else "—",x.status,x.message,x.scanned_at))
        self.make_table(layout,["Barcode","SKU","Action","Qty","Location","Status","Message","Time"],rows)

    def _refresh_inventory_warehouse_dashboard(self,label):
        d=self.inventory.warehouse_dashboard(); a=self.inventory.warehouse_automation_dashboard(); label.setText(f"انبارها: {d['warehouses']}   |   موقعیت‌ها: {d['locations']}   |   وظایف باز: {d['open_tasks']}   |   بسته‌ها: {d['packs']}   |   خطوط موجودی مکانی: {d['stock_lines']}   |   اسکن‌ها: {a['scans']}   |   Waveها: {a['waves']}   |   Pick باز: {a['open_pick_tasks']}")

    def _inventory_create_batch(self,product,warehouse,lot,qty,expiry,ref,notes):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.create_batch(product.currentData(),warehouse.currentData(),lot.text(),qty.text(),expiry.text(),self.session["username"],ref.text(),notes.text())
        QMessageBox.information(self,"Batch" if ok else "خطا",msg)
        if ok: self._refresh_inventory_batches(); self._refresh_inventory_trace_history()

    def _refresh_inventory_batches(self):
        if not hasattr(self,"inventory_batches_table"): return
        while self.inventory_batches_table.count():
            item=self.inventory_batches_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        rows=[]
        for b,p,w in self.inventory.batches(include_empty=True):
            exp=b.expiry_date.strftime("%Y-%m-%d") if b.expiry_date else "—"
            rows.append((b.lot_no,p.sku,p.name,w.code,b.current_quantity,b.received_quantity,exp,b.status,b.reference))
        self.make_table(self.inventory_batches_table,["Batch/Lot","SKU","کالا","انبار","موجودی","دریافتی","انقضا","وضعیت","مرجع"],rows)

    def _inventory_register_serial(self,product,warehouse,serial,ref,notes):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.register_serial(product.currentData(),warehouse.currentData(),serial.text(),self.session["username"],ref.text(),notes.text())
        QMessageBox.information(self,"Serial" if ok else "خطا",msg)
        if ok: self._refresh_inventory_serials(); self._refresh_inventory_trace_history()

    def _refresh_inventory_serials(self):
        if not hasattr(self,"inventory_serials_table"): return
        while self.inventory_serials_table.count():
            item=self.inventory_serials_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        rows=[]
        for s,p,w in self.inventory.serials(): rows.append((s.serial_no,p.sku,p.name,w.code if w else "—",s.status,s.reference))
        self.make_table(self.inventory_serials_table,["Serial","SKU","کالا","انبار","وضعیت","مرجع"],rows)

    def _refresh_inventory_expiry(self,days):
        if not hasattr(self,"inventory_expiry_table"): return
        while self.inventory_expiry_table.count():
            item=self.inventory_expiry_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        try: d=int(days.text())
        except ValueError: d=30
        rows=[]
        for b,p,w in self.inventory.expiring_batches(d):
            exp=b.expiry_date.strftime("%Y-%m-%d") if b.expiry_date else "—"
            rows.append((b.lot_no,p.sku,p.name,w.name,b.current_quantity,exp,b.status))
        self.make_table(self.inventory_expiry_table,["Batch","SKU","کالا","انبار","موجودی","انقضا","وضعیت"],rows)

    def _refresh_inventory_trace_history(self):
        if not hasattr(self,"inventory_trace_table"): return
        while self.inventory_trace_table.count():
            item=self.inventory_trace_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        rows=[]
        for t,p,w in self.inventory.trace_history(): rows.append((t.id,p.sku,p.name,w.code if w else "—",t.movement_type,t.quantity,t.reference,t.created_at.strftime("%Y-%m-%d %H:%M")))
        self.make_table(self.inventory_trace_table,["ID","SKU","کالا","انبار","عملیات","تعداد","مرجع","زمان"],rows)

    def _fill_inventory_combos(self, product, warehouse):
        product.clear(); warehouse.clear()
        for p in self.inventory.products(): product.addItem(f"{p.sku} — {p.name}",p.id)
        for w in self.inventory.warehouses(): warehouse.addItem(f"{w.code} — {w.name}",w.id)

    def _fill_warehouse_combo(self, combo):
        combo.clear()
        for w in self.inventory.warehouses(): combo.addItem(f"{w.code} — {w.name}",w.id)

    def _inventory_add_product(self,sku,name,category,unit,barcode,sale,purchase,minimum):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت کالا ندارید."); return
        ok,msg=self.inventory.add_product(sku.text(),name.text(),category.currentData(),unit.currentData(),barcode.text(),sale.text() or 0,purchase.text() or 0,minimum.text() or 0)
        QMessageBox.information(self,"انبار" if ok else "خطا",msg)
        if ok: self._refresh_inventory_products()

    def _inventory_add_warehouse(self,code,name,loc):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.add_warehouse(code.text(),name.text(),loc.text())
        QMessageBox.information(self,"انبار" if ok else "خطا",msg)
        if ok: self._refresh_inventory_warehouses()

    def _inventory_move(self,product,warehouse,mtype,qty,cost,ref,notes):
        permission="inventory.adjust" if mtype.currentData()=="OPENING" else "inventory.manage"
        if not self.can(permission): QMessageBox.warning(self,"عدم دسترسی","مجوز ثبت گردش را ندارید."); return
        ok,msg=self.inventory.move(product.currentData(),warehouse.currentData(),mtype.currentData(),qty.text(),cost.text() or 0,ref.text(),notes.text(),self.session["username"])
        QMessageBox.information(self,"گردش انبار" if ok else "خطا",msg)
        if ok: self._refresh_inventory_stock()

    def _inventory_transfer(self,product,src,dst,qty,ref):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز انتقال انبار ندارید."); return
        ok,msg=self.inventory.transfer(product.currentData(),src.currentData(),dst.currentData(),qty.text(),self.session["username"],ref.text())
        QMessageBox.information(self,"انتقال" if ok else "خطا",msg)
        if ok: self._refresh_inventory_stock()

    def _refresh_inventory_products(self):
        while self.inventory_products_table.count():
            item=self.inventory_products_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.make_table(self.inventory_products_table,["کد","نام","بارکد","قیمت فروش","قیمت خرید","حداقل موجودی"],
            [(p.sku,p.name,p.barcode,p.sale_price,p.purchase_price,p.min_stock) for p in self.inventory.products()])

    def _refresh_inventory_warehouses(self):
        while self.inventory_warehouses_table.count():
            item=self.inventory_warehouses_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.make_table(self.inventory_warehouses_table,["کد","نام","موقعیت"],
            [(w.code,w.name,w.location) for w in self.inventory.warehouses()])

    def _refresh_inventory_stock(self):
        while self.inventory_stock_table.count():
            item=self.inventory_stock_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.make_table(self.inventory_stock_table,["کد کالا","کالا","انبار","موجودی","حداقل","وضعیت"],
            [(p.sku,p.name,w.name,q,p.min_stock,status) for p,w,q,status in self.inventory.stock_rows()])


    def _refresh_inventory_availability(self):
        while self.inventory_availability_table.count():
            item=self.inventory_availability_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.make_table(self.inventory_availability_table,["کد کالا","کالا","انبار","فیزیکی","رزرو شده","قابل فروش","کسری تا حداقل"],
            [(p.sku,p.name,w.name,on,res,avail,short) for p,w,on,res,avail,short in self.inventory.availability_rows()])

    def _inventory_reserve(self,product,warehouse,qty,ref,notes):
        if not self.can("inventory.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت انبار ندارید."); return
        ok,msg=self.inventory.create_reservation(product.currentData(),warehouse.currentData(),qty.text(),self.session["username"],ref.text(),notes.text())
        QMessageBox.information(self,"رزرو" if ok else "خطا",msg)
        if ok: self._refresh_inventory_availability(); self._refresh_inventory_reservations()

    def _refresh_inventory_reservations(self):
        while self.inventory_reservations_table.count():
            item=self.inventory_reservations_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        rows=[]
        for r in self.inventory.reservations():
            rows.append((r.reservation_no,r.product_id,r.warehouse_id,r.quantity,r.status,r.reference))
        self.make_table(self.inventory_reservations_table,["شماره رزرو","کالا ID","انبار ID","تعداد","وضعیت","مرجع"],rows)

    def _inventory_create_count(self,warehouse,notes):
        if not self.can("inventory.adjust"): QMessageBox.warning(self,"عدم دسترسی","مجوز انبارگردانی ندارید."); return
        ok,msg=self.inventory.create_stock_count(warehouse.currentData(),self.session["username"],notes.text())
        QMessageBox.information(self,"انبارگردانی" if ok else "خطا",msg)
        if ok:
            self.inventory_count_combo.addItem(msg,msg)
            self.inventory_count_combo.setCurrentIndex(self.inventory_count_combo.count()-1)
            self._refresh_inventory_count_lines()

    def _refresh_inventory_count_lines(self):
        count_id=self.inventory_count_combo.currentData()
        self.inventory_count_table.setRowCount(0)
        if not count_id: return
        for line,p in self.inventory.count_lines(count_id):
            row=self.inventory_count_table.rowCount(); self.inventory_count_table.insertRow(row)
            vals=[p.sku,line.system_quantity,line.counted_quantity,line.variance,line.notes]
            for col,val in enumerate(vals):
                item=QTableWidgetItem(str(val)); self.inventory_count_table.setItem(row,col,item)
            self.inventory_count_table.item(row,2).setFlags(self.inventory_count_table.item(row,2).flags() | Qt.ItemIsEditable)

    def _inventory_finalize_count(self):
        if not self.can("inventory.adjust"): QMessageBox.warning(self,"عدم دسترسی","مجوز نهایی‌سازی انبارگردانی ندارید."); return
        count_id=self.inventory_count_combo.currentData()
        if not count_id: return
        lines=self.inventory.count_lines(count_id)
        for row,(line,p) in enumerate(lines):
            item=self.inventory_count_table.item(row,2)
            if item:
                ok,_=self.inventory.update_count_line(line.id,item.text(),self.inventory_count_table.item(row,4).text() if self.inventory_count_table.item(row,4) else "")
                if not ok: QMessageBox.warning(self,"خطا","یکی از مقادیر شمارش معتبر نیست."); return
        ok,msg=self.inventory.finalize_stock_count(count_id,self.session["username"])
        QMessageBox.information(self,"انبارگردانی" if ok else "خطا",msg)
        if ok: self._refresh_inventory_stock(); self._refresh_inventory_availability()

    def _refresh_inventory_reorder(self):
        while self.inventory_reorder_table.count():
            item=self.inventory_reorder_table.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.make_table(self.inventory_reorder_table,["کد کالا","کالا","انبار","قابل فروش","حداقل","پیشنهاد تأمین"],
            [(p.sku,p.name,w.name,avail,p.min_stock,short) for p,w,avail,short in self.inventory.reorder_rows()])

    def _refresh_inventory_financial(self, method_combo):
        method = method_combo.currentText() or "FIFO"
        snap = self.inventory_financial.profitability_summary(method)
        self.inventory_profit_summary.setText(
            f"روش: {method}   |   درآمد خالص: {snap['revenue']:,} ریال   |   بهای تمام‌شده: {snap['cogs']:,} ریال   |   سود ناخالص: {snap['margin']:,} ریال   |   حاشیه سود: {snap['margin_pct']}%"
        )
        for box_name in ("inventory_profitability_table", "inventory_adjustment_table"):
            box=getattr(self,box_name)
            while box.count():
                item=box.takeAt(0)
                if item.widget(): item.widget().deleteLater()
        rows=self.inventory_financial.profitability(method)
        self.make_table(self.inventory_profitability_table,
            ["فاکتور","مشتری","کالا","انبار","تعداد","درآمد خالص","بهای تمام‌شده","سود ناخالص","حاشیه %"],
            [(x["document"].document_no, x["partner"].name if x["partner"] else "—", x["product"].name if x["product"] else "—",
              x["warehouse"].name if x["warehouse"] else "—", x["quantity"], x["revenue"], x["cogs"], x["margin"], x["margin_pct"]) for x in rows])
        adjustments=self.inventory_financial.costing_adjustments(method)
        self.make_table(self.inventory_adjustment_table,
            ["فاکتور","بهای ثبت‌شده","بهای واقعی","اختلاف","وضعیت"],
            [(doc.document_no,posted,real,delta,"نیازمند تعدیل" if delta else "تطبیق") for doc,posted,real,delta in adjustments])

    def _post_inventory_cost_adjustments(self, method_combo):
        if not self.can("finance.manage"):
            QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت حسابداری برای ثبت تعدیلات را ندارید."); return
        method=method_combo.currentText() or "FIFO"
        answer=QMessageBox.question(self,"ثبت تعدیلات",
            f"تعدیلات بهای تمام‌شده بر اساس روش {method} در حساب‌های 5100 و 1200 ثبت می‌شود. ادامه می‌دهید؟")
        if answer != QMessageBox.StandardButton.Yes: return
        ok,msg=self.inventory_financial.post_costing_adjustments(method,self.session["username"])
        QMessageBox.information(self,"تعدیلات حسابداری" if ok else "خطا",msg)
        if ok: self._refresh_inventory_financial(method_combo); self.refresh_finance()

    def _refresh_inventory_costing(self, method_combo):
        method = method_combo.currentText() or "FIFO"
        snap = self.inventory.costing_snapshot(method)
        self.inventory_costing_summary.setText(
            f"روش: {snap['method']}   |   تعداد موجودی: {snap['inventory_units']:,}   |   ارزش موجودی: {snap['inventory_value']:,} ریال   |   بهای تمام‌شده خروج: {snap['cogs']:,} ریال   |   بهای تمام‌شده فروش: {snap['sales_cogs']:,} ریال"
        )
        for name in ("inventory_valuation_table", "inventory_cogs_table", "inventory_margin_table"):
            box = getattr(self, name)
            while box.count():
                item=box.takeAt(0)
                if item.widget(): item.widget().deleteLater()

        valuation=self.inventory.inventory_valuation(method)
        self.make_table(self.inventory_valuation_table, ["کد کالا","کالا","انبار","موجودی","بهای واحد","ارزش موجودی"],
            [(p.sku,p.name,w.name,qty,unit,value) for p,w,qty,unit,value in valuation if qty or value])

        cogs=self.inventory.cogs_report(method)
        self.make_table(self.inventory_cogs_table, ["مرجع","کد کالا","کالا","انبار","تعداد","بهای واحد واقعی","بهای تمام‌شده"],
            [(x["movement"].reference,x["product"].sku,x["product"].name,x["warehouse"].name,x["quantity"],x["unit_cost"],x["cost"]) for x in cogs])

        margins=self.inventory.gross_margin_report(method)
        self.make_table(self.inventory_margin_table, ["فاکتور فروش","درآمد","بهای تمام‌شده","سود ناخالص","حاشیه سود %"],
            [(doc.document_no,revenue,cogs,margin,round((margin/revenue)*100,2) if revenue else 0) for doc,revenue,cogs,margin in margins])

    def partners_page(self, layout):
        layout.addWidget(QLabel("مدیریت یکپارچه مشتریان و تأمین‌کنندگان"))
        form=QFormLayout()
        kind=QComboBox(); kind.addItem("مشتری","Customer"); kind.addItem("تأمین‌کننده","Supplier"); kind.addItem("هر دو","Both")
        code,name,phone,email,national,address,limit=[QLineEdit() for _ in range(7)]
        for label,w in [("نوع",kind),("کد",code),("نام",name),("تلفن",phone),("ایمیل",email),("شناسه ملی",national),("نشانی",address),("سقف اعتبار",limit)]:
            form.addRow(label,w)
        save=QPushButton("ثبت شخص تجاری"); form.addRow(save); layout.addLayout(form)
        table=QVBoxLayout(); layout.addLayout(table)
        def refresh():
            while table.count():
                item=table.takeAt(0)
                if item.widget(): item.widget().deleteLater()
            self.make_table(table,["کد","نوع","نام","تلفن","ایمیل","سقف اعتبار"],
                [(p.code,p.partner_type,p.name,p.phone,p.email,p.credit_limit) for p in self.commerce.partners()])
        def add():
            ok,msg=self.commerce.add_partner(kind.currentData(),code.text(),name.text(),phone.text(),email.text(),national.text(),address.text(),limit.text() or 0)
            QMessageBox.information(self,"اشخاص تجاری" if ok else "خطا",msg)
            if ok: refresh()
        save.clicked.connect(add); refresh()

    def _commercial_document_form(self, layout, doc_type, partner_kind):
        form=QFormLayout()
        partner=QComboBox()
        for p in self.commerce.partners(partner_kind): partner.addItem(f"{p.code} — {p.name}",p.id)
        product=QComboBox(); warehouse=QComboBox()
        for item in self.inventory.products(): product.addItem(f"{item.sku} — {item.name}",item.id)
        for item in self.inventory.warehouses(): warehouse.addItem(f"{item.code} — {item.name}",item.id)
        description,qty,price,discount,tax,notes=[QLineEdit() for _ in range(6)]
        qty.setText("1"); discount.setText("0"); tax.setText("0")
        for label,w in [("طرف حساب",partner),("کالای انبار",product),("انبار",warehouse),("شرح کالا/خدمت",description),("تعداد",qty),("قیمت واحد (ریال)",price),("تخفیف",discount),("مالیات",tax),("یادداشت",notes)]:
            form.addRow(label,w)
        save=QPushButton("ثبت سند"); form.addRow(save); layout.addLayout(form)
        def submit():
            manage_code="sales.manage" if doc_type=="SalesInvoice" else "purchase.manage"
            if not self.can(manage_code):
                QMessageBox.warning(self,"عدم دسترسی","مجوز ایجاد سند را ندارید."); return
            ok,msg=self.commerce.create_document(doc_type,partner.currentData(),description.text(),qty.text(),price.text(),discount.text(),tax.text(),self.session["username"],notes.text(),product.currentData(),warehouse.currentData())
            QMessageBox.information(self,"عملیات تجاری" if ok else "خطا",msg)
            if ok:
                target = self.sales_table_layout if doc_type == "SalesInvoice" else self.purchase_table_layout
                self.refresh_commerce_table(target)
        save.clicked.connect(submit)

    def refresh_commerce_table(self, target_layout):
        while target_layout.count():
            item=target_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        rows=self.commerce.documents()
        self.make_table(target_layout,["شماره","نوع","طرف حساب","تاریخ","مبلغ","پرداخت‌شده","مانده","وضعیت"],
            [(d.document_no,d.document_type,p,d.document_date,d.total,d.paid_amount,remaining,d.status) for d,p,remaining in rows])

    def _payment_form(self, layout, doc_type):
        form=QFormLayout(); invoice=QComboBox()
        for d,p,remaining in self.commerce.documents(doc_type):
            if remaining>0: invoice.addItem(f"{d.document_no} — {p} — مانده {remaining:,}",d.id)
        amount,method,reference=QLineEdit(),QComboBox(),QLineEdit()
        method.addItems(["Cash","Bank Transfer","Card","Cheque"])
        form.addRow("فاکتور",invoice); form.addRow("مبلغ",amount); form.addRow("روش",method); form.addRow("شناسه پیگیری",reference)
        btn=QPushButton("ثبت دریافت/پرداخت"); form.addRow(btn); layout.addLayout(form)
        def submit():
            if not self.can("sales.manage" if doc_type=="SalesInvoice" else "purchase.manage"):
                QMessageBox.warning(self,"عدم دسترسی","مجوز ثبت عملیات مالی را ندارید."); return
            ok,msg=self.commerce.record_payment(invoice.currentData(),amount.text(),method.currentText(),reference.text(),self.session["username"])
            QMessageBox.information(self,"تسویه" if ok else "خطا",msg)
            if ok:
                target = self.sales_table_layout if doc_type == "SalesInvoice" else self.purchase_table_layout
                self.refresh_commerce_table(target)
        btn.clicked.connect(submit)

    def sales_page(self, layout):
        summary=self.commerce.summary()
        layout.addWidget(QLabel(f"فروش کل: {summary['sales']:,} ریال     |     مطالبات: {summary['receivable']:,} ریال"))

        # Sales pipeline: Quote -> Order -> Invoice -> Payment
        pipeline = QFrame()
        pipeline.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        pf = QFormLayout(pipeline)
        pf.setContentsMargins(18,18,18,18)
        quote_combo=QComboBox()
        for d,p,remaining in self.commerce.documents("SalesQuote"):
            if d.status not in ("Converted","Cancelled"):
                quote_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال", d.id)
        quote_btn=QPushButton("تبدیل پیشنهاد به سفارش")
        order_combo=QComboBox()
        for d,p,line in self.commerce.sales_orders(["Confirmed"]):
            line_text=f" — {line.description}" if line else ""
            order_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال{line_text}", d.id)
        invoice_btn=QPushButton("تبدیل سفارش به فاکتور")
        pf.addRow("پیشنهادهای قابل تبدیل", quote_combo)
        pf.addRow(quote_btn)
        pf.addRow("سفارش‌های آماده فاکتور", order_combo)
        pf.addRow(invoice_btn)
        layout.addWidget(QLabel("چرخه فروش: پیشنهاد قیمت → سفارش فروش → فاکتور → دریافت وجه"))
        layout.addWidget(pipeline)

        returns_box = QFrame()
        returns_box.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        rf = QFormLayout(returns_box)
        rf.setContentsMargins(18,18,18,18)
        invoice_combo=QComboBox()
        for d,p,remaining in self.commerce.documents("SalesInvoice"):
            if d.status != "Cancelled":
                invoice_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال", d.id)
        return_qty=QLineEdit(); return_qty.setPlaceholderText("تعداد برگشتی")
        return_reason=QLineEdit(); return_reason.setPlaceholderText("علت برگشت")
        return_btn=QPushButton("ثبت برگشت فروش")
        cancel_btn=QPushButton("لغو کامل فاکتور")
        return_btn.setEnabled(self.can("sales.manage"))
        cancel_btn.setEnabled(self.can("sales.manage"))
        rf.addRow("فاکتور",invoice_combo)
        rf.addRow("تعداد برگشتی",return_qty)
        rf.addRow("علت",return_reason)
        actions=QHBoxLayout(); actions.addWidget(return_btn); actions.addWidget(cancel_btn)
        rf.addRow(actions)
        layout.addWidget(QLabel("اصلاح فروش: برگشت کالا یا لغو فاکتور"))
        layout.addWidget(returns_box)

        def reload_return_invoices():
            invoice_combo.clear()
            for d,p,remaining in self.commerce.documents("SalesInvoice"):
                if d.status != "Cancelled":
                    invoice_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال", d.id)

        def do_return():
            if invoice_combo.currentData() is None:
                return QMessageBox.warning(self,"برگشت فروش","فاکتور قابل برگشت وجود ندارد.")
            try:
                qty=int(return_qty.text().strip())
            except ValueError:
                return QMessageBox.warning(self,"برگشت فروش","تعداد برگشتی باید عدد صحیح باشد.")
            ok,msg=self.commerce.create_sales_return(
                invoice_combo.currentData(), qty, self.session["username"], return_reason.text()
            )
            (QMessageBox.information if ok else QMessageBox.warning)(self,"برگشت فروش",msg)
            if ok:
                return_qty.clear(); return_reason.clear()
                reload_return_invoices(); self.refresh_commerce_table(self.sales_table_layout)

        def do_cancel():
            if invoice_combo.currentData() is None:
                return QMessageBox.warning(self,"لغو فاکتور","فاکتور انتخاب نشده است.")
            ok,msg=self.commerce.cancel_sales_invoice(
                invoice_combo.currentData(), self.session["username"], return_reason.text()
            )
            (QMessageBox.information if ok else QMessageBox.warning)(self,"لغو فاکتور",msg)
            if ok:
                return_reason.clear(); reload_return_invoices(); self.refresh_commerce_table(self.sales_table_layout)

        return_btn.clicked.connect(do_return)
        cancel_btn.clicked.connect(do_cancel)

        credit_box = QFrame()
        credit_box.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        cf = QFormLayout(credit_box)
        cf.setContentsMargins(18,18,18,18)
        credit_invoice_combo = QComboBox()
        for d,p,remaining in self.commerce.documents("SalesInvoice"):
            if int(d.paid_amount or 0) > 0 and d.status != "Cancelled":
                credit_invoice_combo.addItem(f"{d.document_no} — {p} — دریافتی {d.paid_amount:,} ریال", d.id)
        credit_amount = QLineEdit(); credit_amount.setPlaceholderText("مبلغ بستانکاری (ریال)")
        credit_reason = QLineEdit(); credit_reason.setPlaceholderText("علت/شرح بستانکاری")
        credit_btn = QPushButton("ثبت یادداشت بستانکاری")
        credit_btn.setEnabled(self.can("sales.manage"))
        cf.addRow("فاکتور دارای دریافت", credit_invoice_combo)
        cf.addRow("مبلغ", credit_amount)
        cf.addRow("شرح", credit_reason)
        cf.addRow(credit_btn)

        refund_note_combo = QComboBox()
        refund_amount = QLineEdit(); refund_amount.setPlaceholderText("مبلغ برگشت وجه (ریال)")
        refund_method = QComboBox(); refund_method.addItems(["Cash", "Bank", "Card", "Transfer"])
        refund_reference = QLineEdit(); refund_reference.setPlaceholderText("شماره پیگیری/مرجع")
        refund_btn = QPushButton("ثبت برگشت وجه")
        refund_btn.setEnabled(self.can("sales.manage"))
        cf.addRow("یادداشت بستانکاری", refund_note_combo)
        cf.addRow("مبلغ برگشت", refund_amount)
        cf.addRow("روش برگشت", refund_method)
        cf.addRow("مرجع", refund_reference)
        cf.addRow(refund_btn)
        layout.addWidget(QLabel("بستانکاری و برگشت وجه: مخصوص فاکتورهای دارای دریافت"))
        layout.addWidget(credit_box)

        def reload_credit_invoices():
            credit_invoice_combo.clear()
            for d,p,remaining in self.commerce.documents("SalesInvoice"):
                if int(d.paid_amount or 0) > 0 and d.status != "Cancelled":
                    credit_invoice_combo.addItem(f"{d.document_no} — {p} — دریافتی {d.paid_amount:,} ریال", d.id)

        def reload_credit_notes():
            refund_note_combo.clear()
            for note, partner, refunded, remaining in self.commerce.list_sales_credit_notes():
                if remaining > 0:
                    refund_note_combo.addItem(
                        f"{note.document_no} — {partner} — قابل برگشت {remaining:,} ریال", note.id
                    )

        def do_credit_note():
            if credit_invoice_combo.currentData() is None:
                return QMessageBox.warning(self, "بستانکاری", "فاکتور دارای دریافت انتخاب نشده است.")
            try:
                amount = int(credit_amount.text().replace(",", "").strip())
            except ValueError:
                return QMessageBox.warning(self, "بستانکاری", "مبلغ باید عدد صحیح باشد.")
            if not self.can("sales.manage"):
                return QMessageBox.warning(self, "عدم دسترسی", "مجوز مدیریت فروش را ندارید.")
            ok,msg = self.commerce.create_sales_credit_note(
                credit_invoice_combo.currentData(), amount,
                self.session["username"], credit_reason.text()
            )
            (QMessageBox.information if ok else QMessageBox.warning)(self, "یادداشت بستانکاری", msg)
            if ok:
                credit_amount.clear(); credit_reason.clear()
                reload_credit_invoices(); reload_credit_notes()
                self.refresh_commerce_table(self.sales_table_layout)

        def do_refund():
            if refund_note_combo.currentData() is None:
                return QMessageBox.warning(self, "برگشت وجه", "یادداشت بستانکاری دارای مانده انتخاب نشده است.")
            try:
                amount = int(refund_amount.text().replace(",", "").strip())
            except ValueError:
                return QMessageBox.warning(self, "برگشت وجه", "مبلغ باید عدد صحیح باشد.")
            if not self.can("sales.manage"):
                return QMessageBox.warning(self, "عدم دسترسی", "مجوز مدیریت فروش را ندارید.")
            ok,msg = self.commerce.refund_sales_credit_note(
                refund_note_combo.currentData(), amount, refund_method.currentText(),
                refund_reference.text(), self.session["username"]
            )
            (QMessageBox.information if ok else QMessageBox.warning)(self, "برگشت وجه", msg)
            if ok:
                refund_amount.clear(); refund_reference.clear(); reload_credit_notes()
                self.refresh_commerce_table(self.sales_table_layout)

        credit_btn.clicked.connect(do_credit_note)
        refund_btn.clicked.connect(do_refund)
        reload_credit_notes()


        # Phase 54 — Customer Statement & Receivables Aging
        aging_box = QFrame()
        aging_box.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        af = QVBoxLayout(aging_box)
        af.setContentsMargins(18,18,18,18)
        aging_top = QHBoxLayout()
        aging_partner = QComboBox()
        aging_partner.addItem("همه مشتریان", None)
        for bp in self.commerce.partners("Customer"):
            aging_partner.addItem(f"{bp.code} — {bp.name}", bp.id)
        aging_refresh = QPushButton("به‌روزرسانی")
        aging_refresh.setEnabled(self.can("sales.view") or self.can("sales.manage"))
        aging_top.addWidget(QLabel("مشتری"))
        aging_top.addWidget(aging_partner, 1)
        aging_top.addWidget(aging_refresh)
        af.addLayout(aging_top)

        aging_summary = QLabel()
        aging_summary.setStyleSheet("font-weight:800;color:#35415d;padding:8px;")
        af.addWidget(aging_summary)
        aging_table = QTableWidget(0, 7)
        aging_table.setHorizontalHeaderLabels([
            "فاکتور","مشتری","تاریخ","سررسید","مانده","روز تأخیر","بازه"
        ])
        aging_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        aging_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        aging_table.setMaximumHeight(300)
        af.addWidget(aging_table)

        statement_label = QLabel("گردش حساب مشتری")
        statement_label.setStyleSheet("font-weight:900;color:#28324b;font-size:15px;")
        af.addWidget(statement_label)
        statement_table = QTableWidget(0, 6)
        statement_table.setHorizontalHeaderLabels([
            "تاریخ","نوع","شرح","بدهکار","بستانکار","مانده"
        ])
        statement_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        statement_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        statement_table.setMaximumHeight(330)
        af.addWidget(statement_table)

        def refresh_customer_finance():
            data = self.commerce.receivables_aging(aging_partner.currentData())
            b = data["buckets"]
            aging_summary.setText(
                f"مطالبات باز: {data['total_open']:,} ریال  |  "
                f"جاری: {b['current']:,}  |  ۱–۳۰: {b['1_30']:,}  |  "
                f"۳۱–۶۰: {b['31_60']:,}  |  ۶۱–۹۰: {b['61_90']:,}  |  "
                f"+۹۰: {b['over_90']:,}  |  اعتبار مشتری: {data['credit_balance']:,}  |  "
                f"مانده خالص: {data['net_balance']:,}"
            )
            aging_table.setRowCount(0)
            for row in data["rows"]:
                i=aging_table.rowCount(); aging_table.insertRow(i)
                bucket_names={"current":"جاری","1_30":"۱–۳۰ روز","31_60":"۳۱–۶۰ روز","61_90":"۶۱–۹۰ روز","over_90":"بیش از ۹۰ روز"}
                values=[
                    row["document_no"], row["partner"],
                    row["document_date"].strftime("%Y-%m-%d") if row["document_date"] else "-",
                    row["due_date"].strftime("%Y-%m-%d") if row["due_date"] else "-",
                    f'{row["outstanding"]:,}', str(row["overdue_days"]), bucket_names[row["bucket"]]
                ]
                for c,v in enumerate(values): aging_table.setItem(i,c,QTableWidgetItem(str(v)))

            statement_table.setRowCount(0)
            pid=aging_partner.currentData()
            if pid:
                statement=self.commerce.customer_statement(pid)
                if statement:
                    statement_label.setText(
                        f"گردش حساب: {statement['partner'].name} — مانده نهایی {statement['balance']:,} ریال"
                    )
                    type_names={"invoice":"فاکتور","receipt":"دریافت","credit_note":"بستانکاری","refund":"برگشت وجه"}
                    for row in statement["rows"]:
                        i=statement_table.rowCount(); statement_table.insertRow(i)
                        values=[
                            row["date"].strftime("%Y-%m-%d %H:%M") if row["date"] else "-",
                            type_names.get(row["type"],row["type"]),
                            row["description"], f'{row["debit"]:,}', f'{row["credit"]:,}', f'{row["balance"]:,}'
                        ]
                        for c,v in enumerate(values): statement_table.setItem(i,c,QTableWidgetItem(str(v)))
                else:
                    statement_label.setText("گردش حساب مشتری")
            else:
                statement_label.setText("گردش حساب مشتری — برای نمایش، یک مشتری را انتخاب کنید.")

        aging_refresh.clicked.connect(refresh_customer_finance)
        aging_partner.currentIndexChanged.connect(lambda _: refresh_customer_finance())
        layout.addWidget(QLabel("مطالبات و صورت‌حساب مشتری — Phase 54"))
        layout.addWidget(aging_box)

        self._commercial_document_form(layout,"SalesInvoice","Customer")
        self._payment_form(layout,"SalesInvoice")
        self.sales_table_layout=QVBoxLayout(); layout.addLayout(self.sales_table_layout)
        self.current_commerce_table=self.sales_table_layout
        self.refresh_commerce_table(self.sales_table_layout)

        def reload_pipeline():
            quote_combo.clear()
            for d,p,remaining in self.commerce.documents("SalesQuote"):
                if d.status not in ("Converted","Cancelled"):
                    quote_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال", d.id)
            order_combo.clear()
            for d,p,line in self.commerce.sales_orders(["Confirmed"]):
                line_text=f" — {line.description}" if line else ""
                order_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال{line_text}", d.id)

        def quote_to_order():
            if not self.can("sales.manage"):
                return QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت فروش را ندارید.")
            if quote_combo.currentData() is None:
                return QMessageBox.warning(self,"فروش","پیشنهاد قابل تبدیل وجود ندارد.")
            ok,msg=self.commerce.create_sales_order_from_quote(
                quote_combo.currentData(), self.session["username"]
            )
            (QMessageBox.information if ok else QMessageBox.warning)(self,"تبدیل پیشنهاد",msg)
            if ok:
                reload_pipeline(); self.refresh_commerce_table(self.sales_table_layout)

        def order_to_invoice():
            if not self.can("sales.manage"):
                return QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت فروش را ندارید.")
            if order_combo.currentData() is None:
                return QMessageBox.warning(self,"فروش","سفارش آماده فاکتور وجود ندارد.")
            ok,msg=self.commerce.convert_sales_order_to_invoice(
                order_combo.currentData(), self.session["username"]
            )
            (QMessageBox.information if ok else QMessageBox.warning)(self,"تبدیل سفارش",msg)
            if ok:
                reload_pipeline(); self.refresh_commerce_table(self.sales_table_layout)

        quote_btn.clicked.connect(quote_to_order)
        invoice_btn.clicked.connect(order_to_invoice)

    def _purchase_adjustments(self, layout):
        card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        form=QFormLayout(card); form.setContentsMargins(18,18,18,18)
        invoice=QComboBox()
        for d,p,remaining in self.commerce.documents("PurchaseInvoice"):
            if d.status!="Cancelled": invoice.addItem(f"{d.document_no} — {p} — {d.total:,} ریال",d.id)
        qty,reason=QLineEdit("1"),QLineEdit(); amount=QLineEdit(); method=QComboBox(); reference=QLineEdit()
        method.addItems(["Cash","Bank Transfer","Card","Cheque"])
        form.addRow("فاکتور خرید",invoice); form.addRow("تعداد برگشتی",qty); form.addRow("علت برگشت",reason)
        ret_btn=QPushButton("ثبت برگشت خرید")
        cancel_btn=QPushButton("لغو فاکتور بدون پرداخت")
        form.addRow(ret_btn); form.addRow(cancel_btn)
        form.addRow(QLabel("— بدهکارنامه تأمین‌کننده برای فاکتورهای پرداخت‌شده —"))
        form.addRow("مبلغ بدهکارنامه",amount); form.addRow("علت",QLineEdit())
        debit_reason=form.itemAt(form.rowCount()-1, QFormLayout.FieldRole).widget()
        debit_btn=QPushButton("صدور بدهکارنامه تأمین‌کننده")
        form.addRow(debit_btn)
        notes=QComboBox()
        for n,partner,refunded,remaining in self.commerce.list_supplier_debit_notes():
            if remaining>0: notes.addItem(f"{n.document_no} — {partner} — مانده {remaining:,} ریال",n.id)
        form.addRow("بدهکارنامه باز",notes); form.addRow("مبلغ دریافت از تأمین‌کننده",QLineEdit())
        refund_amount=form.itemAt(form.rowCount()-1, QFormLayout.FieldRole).widget()
        form.addRow("روش دریافت",method); form.addRow("شناسه پیگیری",reference)
        refund_btn=QPushButton("ثبت دریافت وجه از تأمین‌کننده")
        form.addRow(refund_btn); layout.addWidget(card)
        def guard():
            if not self.can("purchase.manage"):
                QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت خرید را ندارید."); return False
            return True
        def ret():
            if not guard(): return
            ok,msg=self.commerce.create_purchase_return(invoice.currentData(),qty.text(),self.session["username"],reason.text())
            (QMessageBox.information if ok else QMessageBox.warning)(self,"برگشت خرید" if ok else "خطا",msg)
            if ok: self.refresh_commerce_table(self.purchase_table_layout)
        def cancel():
            if not guard(): return
            ok,msg=self.commerce.cancel_purchase_invoice(invoice.currentData(),self.session["username"],reason.text())
            (QMessageBox.information if ok else QMessageBox.warning)(self,"لغو خرید" if ok else "خطا",msg)
            if ok: self.refresh_commerce_table(self.purchase_table_layout)
        def debit():
            if not guard(): return
            ok,msg=self.commerce.create_supplier_debit_note(invoice.currentData(),amount.text(),self.session["username"],debit_reason.text())
            (QMessageBox.information if ok else QMessageBox.warning)(self,"بدهکارنامه" if ok else "خطا",msg)
            if ok: self.refresh_commerce_table(self.purchase_table_layout)
        def refund():
            if not guard(): return
            ok,msg=self.commerce.refund_supplier_debit_note(notes.currentData(),refund_amount.text(),method.currentText(),reference.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"دریافت از تأمین‌کننده" if ok else "خطا",msg)
            if ok: self.refresh_commerce_table(self.purchase_table_layout)
        ret_btn.clicked.connect(ret); cancel_btn.clicked.connect(cancel); debit_btn.clicked.connect(debit); refund_btn.clicked.connect(refund)

    def _supplier_statement_section(self, layout):
        card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        outer=QVBoxLayout(card); outer.setContentsMargins(18,18,18,18)
        outer.addWidget(QLabel("Phase 56 — صورت‌حساب تأمین‌کننده و Aging پرداختنی‌ها"))
        selector=QComboBox()
        suppliers=self.commerce.partners("Supplier")
        for p in suppliers: selector.addItem(f"{p.code} — {p.name}",p.id)
        outer.addWidget(selector)
        summary=QLabel("تأمین‌کننده‌ای انتخاب نشده است")
        outer.addWidget(summary)
        aging_table=QTableWidget(0,7)
        aging_table.setHorizontalHeaderLabels(["فاکتور","تأمین‌کننده","تاریخ","سررسید","مانده","روز تأخیر","بازه"])
        aging_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        outer.addWidget(aging_table)
        statement_table=QTableWidget(0,7)
        statement_table.setHorizontalHeaderLabels(["تاریخ","نوع","شرح","بدهکار","بستانکار","مانده","مرجع"])
        statement_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        outer.addWidget(statement_table)
        layout.addWidget(card)

        def refresh():
            pid=selector.currentData()
            if pid is None:
                summary.setText("تأمین‌کننده‌ای برای نمایش وجود ندارد.")
                aging_table.setRowCount(0); statement_table.setRowCount(0); return
            aging=self.commerce.payables_aging(pid)
            b=aging["buckets"]
            summary.setText(
                f"مانده پرداختنی: {aging['total_open']:,} ریال  |  جاری: {b['current']:,}  |  1-30: {b['1_30']:,}  |  31-60: {b['31_60']:,}  |  61-90: {b['61_90']:,}  |  بالای 90: {b['over_90']:,}  |  اعتبار تأمین‌کننده: {aging['supplier_credit']:,}  |  خالص: {aging['net_balance']:,} ریال"
            )
            aging_table.setRowCount(len(aging["rows"]))
            bucket_names={"current":"جاری","1_30":"1-30 روز","31_60":"31-60 روز","61_90":"61-90 روز","over_90":"بالای 90 روز"}
            for r,row in enumerate(aging["rows"]):
                vals=[row["document_no"],row["partner"],str(row["document_date"].date() if hasattr(row["document_date"],"date") else row["document_date"]),str(row["due_date"].date() if hasattr(row["due_date"],"date") else row["due_date"]),f"{row['outstanding']:,}",str(row["overdue_days"]),bucket_names.get(row["bucket"],row["bucket"])]
                for c,v in enumerate(vals): aging_table.setItem(r,c,QTableWidgetItem(v))
            statement=self.commerce.supplier_statement(pid)
            rows=statement["rows"] if statement else []
            statement_table.setRowCount(len(rows))
            for r,row in enumerate(rows):
                dt=row["date"]
                vals=[str(dt.date() if hasattr(dt,"date") else dt),row["type"],row["description"],f"{row['debit']:,}",f"{row['credit']:,}",f"{row['balance']:,}",str(row["reference_id"])]
                for c,v in enumerate(vals): statement_table.setItem(r,c,QTableWidgetItem(v))

        selector.currentIndexChanged.connect(refresh)
        refresh()

    def _procurement_section(self, layout):
        card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        outer=QVBoxLayout(card); outer.setContentsMargins(18,18,18,18)
        outer.addWidget(QLabel("Phase 57 — تأمین پیشرفته: RFQ، مقایسه پیشنهاد، سفارش و دریافت کالا"))
        form=QFormLayout()
        product=QComboBox(); warehouse=QComboBox()
        for item in self.inventory.products(): product.addItem(f"{item.sku} — {item.name}",item.id)
        for item in self.inventory.warehouses(): warehouse.addItem(f"{item.code} — {item.name}",item.id)
        desc=QLineEdit(); qty=QLineEdit("1"); target=QLineEdit("0"); notes=QLineEdit()
        for label,w in [("کالا",product),("انبار",warehouse),("شرح",desc),("تعداد",qty),("قیمت هدف",target),("یادداشت",notes)]: form.addRow(label,w)
        rfq_btn=QPushButton("ثبت RFQ"); form.addRow(rfq_btn); outer.addLayout(form)
        rfq_combo=QComboBox(); outer.addWidget(QLabel("RFQ باز")); outer.addWidget(rfq_combo)
        qform=QFormLayout(); supplier=QComboBox()
        for p in self.commerce.partners("Supplier"): supplier.addItem(f"{p.code} — {p.name}",p.id)
        qprice=QLineEdit(); qqty=QLineEdit(); days=QLineEdit("0"); qnotes=QLineEdit()
        for label,w in [("تأمین‌کننده",supplier),("قیمت واحد",qprice),("تعداد پیشنهادی",qqty),("روز تحویل",days),("یادداشت",qnotes)]: qform.addRow(label,w)
        quote_btn=QPushButton("ثبت پیشنهاد تأمین‌کننده"); qform.addRow(quote_btn); outer.addLayout(qform)
        compare_btn=QPushButton("مقایسه پیشنهادها"); po_btn=QPushButton("تبدیل بهترین پیشنهاد به سفارش خرید")
        outer.addWidget(compare_btn); outer.addWidget(po_btn)
        receipt_combo=QComboBox(); receipt_qty=QLineEdit("1"); receipt_btn=QPushButton("ثبت دریافت کالا")
        outer.addWidget(QLabel("سفارش خرید برای دریافت")); outer.addWidget(receipt_combo); outer.addWidget(receipt_qty); outer.addWidget(receipt_btn)
        match_combo=QComboBox(); match_btn=QPushButton("کنترل 3-Way Match فاکتور خرید")
        outer.addWidget(QLabel("فاکتور خرید برای تطبیق با سفارش/دریافت")); outer.addWidget(match_combo); outer.addWidget(match_btn)
        result=QLabel("آماده"); outer.addWidget(result); layout.addWidget(card)
        def guard():
            if not self.can("purchase.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت خرید را ندارید."); return False
            return True
        def reload():
            rfq_combo.clear()
            for d,line in self.commerce.list_purchase_rfqs(["Open"]): rfq_combo.addItem(f"{d.document_no} — {line.description if line else '-'} — {d.total:,} ریال",d.id)
            receipt_combo.clear()
            for d,p,remaining in self.commerce.documents("PurchaseOrder"):
                if d.status not in ("Cancelled",): receipt_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال",d.id)
            match_combo.clear()
            for d,p,remaining in self.commerce.documents("PurchaseInvoice"):
                if d.status!="Cancelled": match_combo.addItem(f"{d.document_no} — {p} — {d.total:,} ریال",d.id)
        def rfq():
            if not guard(): return
            ok,msg=self.commerce.create_purchase_rfq(product.currentData(),warehouse.currentData(),desc.text(),qty.text(),target.text(),notes.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"RFQ" if ok else "خطا",msg); reload()
        def quote():
            if not guard(): return
            ok,msg=self.commerce.add_supplier_quote(rfq_combo.currentData(),supplier.currentData(),qprice.text(),qqty.text() or None,days.text(),qnotes.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"پیشنهاد" if ok else "خطا",msg); reload()
        def compare():
            rows=self.commerce.supplier_quote_comparison(rfq_combo.currentData())
            if not rows: return QMessageBox.information(self,"مقایسه","پیشنهادی برای این RFQ ثبت نشده است.")
            best=rows[0]; text="\n".join([f"{r['supplier'].name}: {r['total']:,} ریال | تحویل {r['delivery_days']} روز" for r in rows])
            result.setText(f"بهترین پیشنهاد: {best['supplier'].name} — {best['total']:,} ریال\n{text}")
        def po():
            if not guard(): return
            rows=self.commerce.supplier_quote_comparison(rfq_combo.currentData())
            if not rows: return QMessageBox.warning(self,"سفارش","پیشنهادی وجود ندارد.")
            ok,msg=self.commerce.convert_supplier_quote_to_po(rows[0]["quote"].id,self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"سفارش خرید" if ok else "خطا",msg); reload()
        def receipt():
            if not guard(): return
            ok,msg=self.commerce.create_purchase_receipt(receipt_combo.currentData(),receipt_qty.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"دریافت" if ok else "خطا",msg); reload()
        def match():
            m=self.commerce.procurement_match(match_combo.currentData())
            if not m: return QMessageBox.warning(self,"3-Way Match","فاکتور معتبر پیدا نشد.")
            if not m["po"]: return result.setText("این فاکتور به سفارش خرید متصل نیست؛ برای تطبیق کامل، فاکتور باید با po_id ثبت شود.")
            result.setText(f"سفارش: {m['po'].document_no} | مقدار سفارش: {m['po_qty']} | دریافت: {m['received_qty']} | فاکتور: {m['invoice_qty']} | قیمت سفارش: {m['po_price']:,} | قیمت فاکتور: {m['invoice_price']:,} | نتیجه: {'مطابق' if m['overall'] else 'مغایرت'}")
        rfq_btn.clicked.connect(rfq); quote_btn.clicked.connect(quote); compare_btn.clicked.connect(compare); po_btn.clicked.connect(po); receipt_btn.clicked.connect(receipt); match_btn.clicked.connect(match); reload()

    def _procurement_analytics_section(self, layout):
        card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        outer=QVBoxLayout(card); outer.setContentsMargins(18,18,18,18)
        title=QLabel("Phase 58 — تحلیل عملکرد تأمین‌کنندگان")
        title.setStyleSheet("font-weight:900;color:#28324b;font-size:16px;")
        outer.addWidget(title)
        summary=QLabel("در حال آماده‌سازی شاخص‌ها…"); summary.setStyleSheet("font-weight:800;color:#35415d;padding:8px;")
        outer.addWidget(summary)
        table=QTableWidget(0,10)
        table.setHorizontalHeaderLabels(["رتبه","تأمین‌کننده","سفارش","فاکتور","ارزش خرید","تحویل به‌موقع","مغایرت قیمت","نرخ برگشت","3-Way Match","امتیاز"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setMaximumHeight(360)
        outer.addWidget(table)
        weights=QLabel("امتیاز ترکیبی: تحویل به‌موقع ۳۰٪ | قیمت ۲۵٪ | کیفیت/برگشت ۲۵٪ | تطبیق ۲۰٪")
        weights.setStyleSheet("color:#69738c;padding-top:6px;")
        outer.addWidget(weights)
        refresh=QPushButton("به‌روزرسانی تحلیل تأمین")
        outer.addWidget(refresh)
        layout.addWidget(card)

        def reload():
            data=self.commerce.supplier_performance_scorecard()
            t=data["totals"]
            summary.setText(
                f"تأمین‌کنندگان: {t['suppliers']} | سفارش‌ها: {t['purchase_orders']} | فاکتورها: {t['purchase_invoices']} | "
                f"ارزش سفارش‌ها: {t['purchase_value']:,} ریال | تحویل به‌موقع: {t['on_time_rate']:.1f}% | "
                f"برگشت: {t['return_rate']:.1f}% | 3-Way Match: {t['match_rate']:.1f}% | میانگین مغایرت قیمت: {t['avg_price_variance']:.2f}%"
            )
            table.setRowCount(len(data["rows"]))
            for r,row in enumerate(data["rows"]):
                vals=[
                    str(row["rank"]), f"{row['code']} — {row['supplier']}", str(row["purchase_orders"]), str(row["purchase_invoices"]),
                    f"{row['purchase_value']:,}",
                    "—" if row["on_time_rate"] is None else f"{row['on_time_rate']:.1f}%",
                    f"{row['price_variance']:.2f}%", f"{row['return_rate']:.1f}%",
                    "—" if row["match_rate"] is None else f"{row['match_rate']:.1f}%", f"{row['score']:.1f}/100",
                ]
                for c,v in enumerate(vals): table.setItem(r,c,QTableWidgetItem(v))

        refresh.clicked.connect(reload)
        reload()

    def tax_page(self, layout):
        """Phase 97 — Advanced Tax & VAT Management."""
        layout.addWidget(QLabel("Phase 97 — مدیریت مالیات و VAT، Tax Code، معافیت‌ها و اظهارنامه"))
        dash=QGridLayout(); box=QFrame(); box.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;"); box.setLayout(dash)
        cards=[QLabel("-") for _ in range(4)]
        for i,w in enumerate(cards): w.setStyleSheet("font-size:15px;font-weight:900;padding:12px;color:#28324b;"); dash.addWidget(w,0,i)
        layout.addWidget(box); tabs=QTabWidget(); layout.addWidget(tabs,1)

        codes_tab=QWidget(); cl=QVBoxLayout(codes_tab); form=QFormLayout(); code=QLineEdit(); name=QLineEdit(); rate=QLineEdit("9"); typ=QComboBox(); typ.addItems(["VAT","SalesTax","Withholding","Other"]); rec=QLineEdit("100"); add=QPushButton("ایجاد Tax Code")
        for lab,w in [("Code",code),("نام",name),("نرخ (%)",rate),("نوع",typ),("قابل استرداد (%)",rec)]: form.addRow(lab,w)
        form.addRow(add); cl.addLayout(form); ct=QTableWidget(0,6); ct.setHorizontalHeaderLabels(["Code","نام","نوع","نرخ","Recoverable","فعال"]); ct.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); cl.addWidget(ct,1)
        def refresh_codes():
            rows=self.tax.codes(); ct.setRowCount(0)
            for x in rows:
                r=ct.rowCount(); ct.insertRow(r)
                vals=[x.code,x.name,x.tax_type,f"{x.rate}%",f"{x.recoverable_pct}%","بله" if x.active else "خیر"]
                for c,v in enumerate(vals): ct.setItem(r,c,QTableWidgetItem(str(v)))
        def add_code():
            if not self.can("tax.manage"): return QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالیات را ندارید.")
            ok,msg=self.tax.create_code(code.text(),name.text(),rate.text(),typ.currentText(),rec.text(),self.session["username"]); (QMessageBox.information if ok else QMessageBox.warning)(self,"Tax Code",msg); refresh_codes()
        add.clicked.connect(add_code); refresh_codes(); tabs.addTab(codes_tab,"Tax Codes")

        ex_tab=QWidget(); el=QVBoxLayout(ex_tab); ef=QFormLayout(); partner=QComboBox(); partner.addItem("همه مشتریان",None)
        for p in self.commerce.partners("Customer"): partner.addItem(f"{p.code} — {p.name}",p.id)
        excode=QComboBox(); excode.addItem("همه Tax Codeها",None); [excode.addItem(f"{x.code} — {x.name}",x.id) for x in self.tax.codes(True)]
        eno=QLineEdit(); epct=QLineEdit("100"); edays=QLineEdit("365"); reason=QLineEdit(); eb=QPushButton("ثبت معافیت")
        for lab,w in [("مشتری",partner),("Tax Code",excode),("شماره معافیت",eno),("درصد معافیت",epct),("مدت اعتبار (روز)",edays),("دلیل",reason)]: ef.addRow(lab,w)
        ef.addRow(eb); el.addLayout(ef); et=QTableWidget(0,7); et.setHorizontalHeaderLabels(["شماره","مشتری","Tax Code","معافیت","از","تا","وضعیت"]); et.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); el.addWidget(et,1)
        def refresh_ex():
            et.setRowCount(0)
            for x,p,c in self.tax.exemptions():
                r=et.rowCount(); et.insertRow(r); vals=[x.exemption_no,p.name if p else "همه",c.code if c else "همه",f"{x.exemption_pct}%",x.valid_from.strftime("%Y-%m-%d"),x.valid_to.strftime("%Y-%m-%d") if x.valid_to else "بدون انقضا",x.status]
                for j,v in enumerate(vals): et.setItem(r,j,QTableWidgetItem(str(v)))
        def add_ex():
            if not self.can("tax.manage"): return QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالیات را ندارید.")
            ok,msg=self.tax.create_exemption(partner.currentData(),excode.currentData(),eno.text(),epct.text(),edays.text(),reason.text(),self.session["username"]); (QMessageBox.information if ok else QMessageBox.warning)(self,"معافیت",msg); refresh_ex()
        eb.clicked.connect(add_ex); refresh_ex(); tabs.addTab(ex_tab,"معافیت‌ها")

        inv_tab=QWidget(); il=QVBoxLayout(inv_tab); invf=QFormLayout(); invoice=QComboBox(); taxcode=QComboBox(); [taxcode.addItem(f"{x.code} — {x.name} ({x.rate}%)",x.id) for x in self.tax.codes(True)]; apply=QPushButton("محاسبه و ثبت مالیات فاکتور")
        invf.addRow("فاکتور فروش/خرید",invoice); invf.addRow("Tax Code",taxcode); invf.addRow(apply); il.addLayout(invf); result=QLabel("-"); il.addWidget(result)
        def refresh_invoices():
            invoice.clear()
            with DBSessionLocal() as s:
                docs=s.query(CommercialDocument).filter(CommercialDocument.document_type.in_(["SalesInvoice","PurchaseInvoice"]),CommercialDocument.status!="Cancelled").order_by(CommercialDocument.id.desc()).limit(300).all()
                for d in docs:
                    p=s.get(BusinessPartner,d.partner_id); invoice.addItem(f"{d.document_no} — {p.name if p else '-'} — {d.total:,} ریال",d.id)
        def apply_tax():
            if not self.can("tax.manage"): return QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالیات را ندارید.")
            with DBSessionLocal() as s: d=s.get(CommercialDocument,invoice.currentData()) if invoice.currentData() else None
            if not d:return
            if d.document_type=="SalesInvoice": ok,msg=self.tax.apply_invoice_tax(d.id,taxcode.currentData(),self.session["username"])
            else: ok,msg=self.tax.sync_purchase_tax(d.id,taxcode.currentData(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"Tax",msg); refresh_invoices()
        apply.clicked.connect(apply_tax); refresh_invoices(); tabs.addTab(inv_tab,"محاسبه مالیات")

        ret_tab=QWidget(); rl=QVBoxLayout(ret_tab); rf=QFormLayout(); start=QLineEdit((datetime.utcnow()-timedelta(days=30)).strftime("%Y-%m-%d")); end=QLineEdit(datetime.utcnow().strftime("%Y-%m-%d")); adj=QLineEdit("0"); notes=QLineEdit(); rb=QPushButton("محاسبه VAT و ایجاد اظهارنامه"); summary=QLabel("-")
        for lab,w in [("از تاریخ (YYYY-MM-DD)",start),("تا تاریخ (YYYY-MM-DD)",end),("Adjustments",adj),("یادداشت",notes)]: rf.addRow(lab,w)
        rf.addRow(rb); rl.addLayout(rf); rl.addWidget(summary); rt=QTableWidget(0,7); rt.setHorizontalHeaderLabels(["Return No","شروع","پایان","Output VAT","Input VAT","Net","Status"]); rt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); rl.addWidget(rt,1)
        def parse(v): return datetime.strptime(v.strip(),"%Y-%m-%d")
        def refresh_returns():
            rt.setRowCount(0)
            for x in self.tax.returns():
                r=rt.rowCount(); rt.insertRow(r); vals=[x.return_no,x.period_start.strftime("%Y-%m-%d"),x.period_end.strftime("%Y-%m-%d"),f"{x.output_tax:,}",f"{x.input_tax:,}",f"{x.net_tax:,}",x.status]
                for j,v in enumerate(vals): rt.setItem(r,j,QTableWidgetItem(str(v)))
        def make_return():
            try:
                a=parse(start.text()); b=parse(end.text())+timedelta(days=1)-timedelta(seconds=1); d=self.tax.vat_summary(a,b); summary.setText(f"تراکنش: {d['transactions']} | Output VAT: {d['output']:,} | Input VAT: {d['input']:,} | Net VAT: {d['net']:,} ریال")
                ok,msg=self.tax.create_return(a,b,int(adj.text() or 0),self.session["username"],notes.text()); (QMessageBox.information if ok else QMessageBox.warning)(self,"اظهارنامه",msg); refresh_returns()
            except Exception as e: QMessageBox.warning(self,"خطا","تاریخ یا مبلغ نامعتبر است: "+str(e))
        rb.clicked.connect(make_return); refresh_returns(); tabs.addTab(ret_tab,"اظهارنامه VAT")
        def refresh_dash():
            d=self.tax.dashboard(); cards[0].setText(f"Tax Codes\n{d['codes']}"); cards[1].setText(f"Transactions\n{d['transactions']}"); cards[2].setText(f"Open Tax\n{d['open']}"); cards[3].setText(f"Returns\n{d['returns']}")
        refresh_dash()

    def accounts_receivable_page(self, layout):
        """Phase 96 — Advanced Accounts Receivable & Customer Billing Automation."""
        layout.addWidget(QLabel("Phase 96 — دریافتنی مشتریان، کنترل اعتبار، صورتحساب و اتوماسیون وصول"))
        dash_box = QFrame(); dash_box.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        dash = QGridLayout(dash_box); dash.setContentsMargins(18,18,18,18)
        metrics = [QLabel("-") for _ in range(5)]
        for i,w in enumerate(metrics):
            w.setStyleSheet("font-size:15px;font-weight:800;color:#26335b;padding:8px;")
            dash.addWidget(w,0,i)
        layout.addWidget(dash_box)

        tabs = QTabWidget(); layout.addWidget(tabs,1)

        credit_tab = QWidget(); cl = QVBoxLayout(credit_tab)
        cf = QFormLayout(); customer = QComboBox()
        for c in self.ar_automation.customers(): customer.addItem(f"{c.code} — {c.name}", c.id)
        limit = QLineEdit(); days = QLineEdit("30"); risk = QComboBox(); risk.addItems(["Low","Normal","High","Critical"])
        hold = QCheckBox("Credit Hold")
        notes = QLineEdit(); save_credit = QPushButton("ذخیره پروفایل اعتباری")
        cf.addRow("مشتری",customer); cf.addRow("سقف اعتبار (ریال)",limit); cf.addRow("مهلت پرداخت (روز)",days)
        cf.addRow("سطح ریسک",risk); cf.addRow("وضعیت",hold); cf.addRow("یادداشت",notes); cf.addRow(save_credit)
        cl.addLayout(cf)
        credit_status = QLabel("-"); credit_status.setStyleSheet("background:#f4f7fb;padding:12px;border-radius:12px;font-weight:700;")
        cl.addWidget(credit_status)
        eval_amount = QLineEdit(); eval_amount.setPlaceholderText("مبلغ سفارش برای کنترل اعتبار")
        eval_btn = QPushButton("ارزیابی اعتبار سفارش")
        eval_row=QHBoxLayout(); eval_row.addWidget(eval_amount); eval_row.addWidget(eval_btn); cl.addLayout(eval_row)

        def refresh_credit():
            cid=customer.currentData()
            if cid is None: return
            st=self.ar_automation.credit_status(cid)
            if not st: return
            limit.setText(str(st["credit_limit"])); risk.setCurrentText(st["risk"]); hold.setChecked(st["credit_hold"])
            credit_status.setText(f"وضعیت: {st['status']}  |  Exposure: {st['exposure']:,}  |  سقف: {st['credit_limit']:,}  |  اعتبار باقی‌مانده: {st['available']:,}  |  معوق: {st['overdue']:,} ریال")
        def save_credit_profile():
            if not (self.can("finance.manage") or self.can("sales.manage")):
                return QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت اعتبار مشتری را ندارید.")
            ok,msg=self.ar_automation.update_credit_profile(customer.currentData(),limit.text(),days.text(),risk.currentText(),hold.isChecked(),notes.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"اعتبار مشتری" if ok else "خطا",msg)
            if ok: refresh_credit(); refresh_all()
        def evaluate():
            ok,msg=self.ar_automation.evaluate_credit(customer.currentData(),eval_amount.text())
            (QMessageBox.information if ok else QMessageBox.warning)(self,"کنترل اعتبار" if ok else "Credit Hold / Limit",msg)
        customer.currentIndexChanged.connect(refresh_credit); save_credit.clicked.connect(save_credit_profile); eval_btn.clicked.connect(evaluate)
        refresh_credit(); tabs.addTab(credit_tab,"کنترل اعتبار")

        overdue_tab=QWidget(); ol=QVBoxLayout(overdue_tab)
        overdue_table=QVBoxLayout(); ol.addLayout(overdue_table)
        selected_invoice=QComboBox(); priority=QComboBox(); priority.addItems(["Low","Normal","High","Critical"]); assignee=QLineEdit(); case_notes=QLineEdit()
        create_case=QPushButton("ایجاد پرونده وصول برای فاکتور انتخابی")
        ol.addWidget(selected_invoice); form=QFormLayout(); form.addRow("اولویت",priority); form.addRow("مسئول وصول",assignee); form.addRow("یادداشت",case_notes); form.addRow(create_case); ol.addLayout(form)
        refresh_overdue=QPushButton("به‌روزرسانی معوقات"); ol.addWidget(refresh_overdue)
        def refresh_overdue_view():
            while overdue_table.count():
                it=overdue_table.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            selected_invoice.clear()
            rows=self.ar_automation.overdue_invoices()
            for d,p,rem,days_late in rows:
                selected_invoice.addItem(f"{d.document_no} — {p.name} — مانده {rem:,} — {days_late} روز تأخیر",d.id)
            self.make_table(overdue_table,["فاکتور","مشتری","مانده","روز تأخیر","سررسید"],[(d.document_no,p.name,f"{rem:,}",days_late,str((d.due_date or d.document_date).date())) for d,p,rem,days_late in rows])
        def create_case_action():
            if not selected_invoice.currentData(): return QMessageBox.warning(self,"وصول","فاکتور معوقی انتخاب نشده است.")
            ok,msg=self.ar_automation.create_collection_case(selected_invoice.currentData(),priority.currentText(),assignee.text(),self.session["username"],case_notes.text())
            (QMessageBox.information if ok else QMessageBox.warning)(self,"پرونده وصول" if ok else "خطا",msg)
            if ok: refresh_overdue_view(); refresh_cases()
        create_case.clicked.connect(create_case_action); refresh_overdue.clicked.connect(refresh_overdue_view); refresh_overdue_view(); tabs.addTab(overdue_tab,"فاکتورهای معوق")

        cases_tab=QWidget(); csl=QVBoxLayout(cases_tab)
        case_id=QComboBox(); activity_type=QComboBox(); activity_type.addItems(["Call","Email","Meeting","SMS","Promise","Escalation"])
        outcome=QLineEdit(); next_action=QLineEdit(); next_action.setPlaceholderText("YYYY-MM-DD"); activity_notes=QLineEdit(); add_activity=QPushButton("ثبت فعالیت")
        promise_date=QLineEdit(); promise_date.setPlaceholderText("YYYY-MM-DD"); promise_amount=QLineEdit(); promise_notes=QLineEdit(); promise_btn=QPushButton("ثبت وعده پرداخت")
        form2=QFormLayout(); form2.addRow("پرونده",case_id); form2.addRow("نوع فعالیت",activity_type); form2.addRow("نتیجه",outcome); form2.addRow("اقدام بعدی",next_action); form2.addRow("یادداشت",activity_notes); form2.addRow(add_activity)
        form2.addRow("تاریخ وعده",promise_date); form2.addRow("مبلغ وعده",promise_amount); form2.addRow("یادداشت وعده",promise_notes); form2.addRow(promise_btn); csl.addLayout(form2)
        cases_table=QVBoxLayout(); csl.addLayout(cases_table); refresh_cases_btn=QPushButton("به‌روزرسانی پرونده‌های وصول"); csl.addWidget(refresh_cases_btn)
        def refresh_cases():
            rows=self.ar_automation.collection_cases(open_only=False); case_id.clear()
            for c,p,d in rows: case_id.addItem(f"{c.case_no} — {p.name} — {c.status} — {c.priority}",c.id)
            while cases_table.count():
                it=cases_table.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(cases_table,["پرونده","مشتری","فاکتور","وضعیت","اولویت","مسئول","وعده"],[(c.case_no,p.name,d.document_no if d else "—",c.status,c.priority,c.assigned_to or "—",str(c.promised_date.date()) if c.promised_date else "—") for c,p,d in rows])
        def add_case_activity():
            if not case_id.currentData(): return
            ok,msg=self.ar_automation.add_activity(case_id.currentData(),activity_type.currentText(),outcome.text(),next_action.text(),activity_notes.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"فعالیت وصول" if ok else "خطا",msg)
            if ok: outcome.clear(); next_action.clear(); activity_notes.clear(); refresh_cases()
        def add_promise():
            if not case_id.currentData(): return
            ok,msg=self.ar_automation.set_promise(case_id.currentData(),promise_date.text(),promise_amount.text(),self.session["username"],promise_notes.text())
            (QMessageBox.information if ok else QMessageBox.warning)(self,"وعده پرداخت" if ok else "خطا",msg)
            if ok: refresh_cases()
        add_activity.clicked.connect(add_case_activity); promise_btn.clicked.connect(add_promise); refresh_cases_btn.clicked.connect(refresh_cases); refresh_cases()
        tabs.addTab(cases_tab,"مدیریت وصول")

        payment_tab=QWidget(); pl=QFormLayout(payment_tab); pinv=QComboBox(); pamount=QLineEdit(); pmethod=QComboBox(); pmethod.addItems(["Cash","Bank Transfer","Card","Cheque"]); pref=QLineEdit(); pay_btn=QPushButton("ثبت دریافت مشتری")
        pl.addRow("فاکتور فروش",pinv); pl.addRow("مبلغ دریافت",pamount); pl.addRow("روش",pmethod); pl.addRow("شناسه پیگیری",pref); pl.addRow(pay_btn)
        def refresh_pay_invoices():
            pinv.clear()
            for d,p,rem in self.commerce.documents("SalesInvoice"):
                if rem>0: pinv.addItem(f"{d.document_no} — {p} — مانده {rem:,} ریال",d.id)
        def receive():
            if not (self.can("finance.manage") or self.can("sales.manage")):
                return QMessageBox.warning(self,"عدم دسترسی","مجوز ثبت دریافت را ندارید.")
            ok,msg=self.ar_automation.record_payment(pinv.currentData(),pamount.text(),pmethod.currentText(),pref.text(),self.session["username"])
            (QMessageBox.information if ok else QMessageBox.warning)(self,"دریافت مشتری" if ok else "خطا",msg)
            if ok: pamount.clear(); pref.clear(); refresh_pay_invoices(); refresh_all(); refresh_credit()
        pay_btn.clicked.connect(receive); refresh_pay_invoices(); tabs.addTab(payment_tab,"ثبت دریافت")

        def refresh_all():
            d=self.ar_automation.dashboard()
            vals=[f"فاکتور فروش: {d['invoices']}",f"مطالبات باز: {d['open']:,} ریال",f"معوقات: {d['overdue']:,} ریال",f"پرونده‌های وصول: {d['cases']}",f"ریسک بالا: {d['high_risk']}"]
            for w,v in zip(metrics,vals): w.setText(v)
        refresh_all()

    def purchases_page(self, layout):
        summary=self.commerce.summary()
        layout.addWidget(QLabel(f"خرید کل: {summary['purchases']:,} ریال     |     بدهی تأمین‌کنندگان: {summary['payable']:,} ریال"))
        self._procurement_section(layout)
        self._procurement_analytics_section(layout)
        self._commercial_document_form(layout,"PurchaseInvoice","Supplier")
        self._payment_form(layout,"PurchaseInvoice")
        self.purchase_table_layout=QVBoxLayout(); layout.addLayout(self.purchase_table_layout)
        self._purchase_adjustments(layout)
        self._supplier_statement_section(layout)
        self._ap_automation_section(layout)
        self.current_commerce_table=self.purchase_table_layout
        self.refresh_commerce_table(self.purchase_table_layout)

    def _ap_automation_section(self, layout):
        box=QGroupBox("Phase 95 — حساب‌های پرداختنی و اتوماسیون فاکتور تأمین‌کننده")
        bl=QVBoxLayout(box)
        dash=QLabel("-"); bl.addWidget(dash)
        form=QFormLayout(); inv=QComboBox(); po=QComboBox(); receipt=QComboBox(); invno=QLineEdit(); note=QLineEdit()
        for d,p,rem in self.commerce.documents("PurchaseInvoice"):
            if rem>0: inv.addItem(f"{d.document_no} — {p} — مانده {rem:,}",d.id)
        po.addItem("بدون PO",None)
        for d,p,rem in self.commerce.documents("PurchaseOrder"): po.addItem(f"{d.document_no} — {p}",d.id)
        receipt.addItem("بدون رسید",None)
        for d,p,rem in self.commerce.documents("PurchaseReceipt"): receipt.addItem(f"{d.document_no} — {p}",d.id)
        form.addRow("فاکتور خرید",inv); form.addRow("Purchase Order",po); form.addRow("Goods Receipt",receipt); form.addRow("شماره فاکتور تأمین‌کننده",invno); form.addRow("یادداشت",note)
        create=QPushButton("ایجاد کنترل 2/3-Way Match"); form.addRow(create); bl.addLayout(form)
        approve_id=QLineEdit(); approve=QPushButton("تأیید فاکتور"); reject=QPushButton("رد فاکتور"); refresh=QPushButton("به‌روزرسانی")
        row=QHBoxLayout(); row.addWidget(QLabel("شناسه کنترل")); row.addWidget(approve_id); row.addWidget(approve); row.addWidget(reject); row.addWidget(refresh); bl.addLayout(row)
        table_box=QVBoxLayout(); bl.addLayout(table_box); layout.addWidget(box)
        def refresh_all():
            d=self.ap_automation.dashboard(); dash.setText(f"کل کنترل: {d['total']} | Match: {d['matched']} | مغایرت: {d['exceptions']} | تأییدشده: {d['approved']} | در انتظار: {d['pending']} | مانده پرداختنی: {d['open_amount']:,} ریال")
            while table_box.count():
                it=table_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.ap_automation.controls(); self.make_table(table_box,["ID","فاکتور","تأمین‌کننده","Match","Approval","Qty Var","Price Var","Tax Var"],[(c.id,d.document_no,p.name,c.match_status,c.approval_status,c.quantity_variance,c.price_variance,c.tax_variance) for c,d,p in rows])
        def create_control():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.ap_automation.create_control(inv.currentData(),po.currentData(),receipt.currentData(),invno.text(),self.session["username"],note.text()); QMessageBox.information(self,"AP" if ok else "خطا",msg); refresh_all()
        def approve_control(decision):
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            try: cid=int(approve_id.text())
            except ValueError: QMessageBox.warning(self,"خطا","شناسه کنترل معتبر نیست."); return
            ok,msg=(self.ap_automation.approve(cid,self.session["username"]) if decision=="approve" else self.ap_automation.reject(cid,self.session["username"],"رد توسط کاربر")); QMessageBox.information(self,"AP" if ok else "خطا",msg); refresh_all()
        create.clicked.connect(create_control); approve.clicked.connect(lambda: approve_control("approve")); reject.clicked.connect(lambda: approve_control("reject")); refresh.clicked.connect(refresh_all); refresh_all()

    def international_trade_page(self, layout):
        layout.addWidget(QLabel("Phase 69 — تجارت خارجی، واردات/صادرات و Landed Cost"))
        tabs=QTabWidget(); layout.addWidget(tabs)

        shipments_tab=QWidget(); sl=QVBoxLayout(shipments_tab)
        form=QFormLayout(); direction=QComboBox(); direction.addItems(["Import","Export"])
        partner=QComboBox(); [partner.addItem(f"{p.code} — {p.name}",p.id) for p in self.international_trade.partners()]
        currency=QComboBox(); [currency.addItem(c.code,c.code) for c in self.fx.currencies(True)]
        incoterm=QComboBox(); incoterm.addItems(["EXW","FCA","FOB","CFR","CIF","DAP","DDP"])
        transport=QComboBox(); transport.addItems(["Sea","Air","Road","Rail","Courier"])
        origin=QLineEdit(); destination=QLineEdit(); pol=QLineEdit(); pod=QLineEdit(); hs=QLineEdit()
        ship_date=QLineEdit(datetime.utcnow().strftime("%Y-%m-%d")); arrival=QLineEdit((datetime.utcnow()+timedelta(days=30)).strftime("%Y-%m-%d")); notes=QLineEdit()
        doc=QComboBox(); doc.addItem("بدون سند تجاری",None)
        for d in self.international_trade.documents(["PurchaseOrder","PurchaseInvoice","SalesInvoice"]): doc.addItem(d.document_no,d.id)
        for label,w in [("جهت",direction),("طرف حساب",partner),("ارز",currency),("Incoterm",incoterm),("حمل",transport),("کشور مبدأ",origin),("کشور مقصد",destination),("بندر بارگیری",pol),("بندر تخلیه",pod),("HS Code",hs),("تاریخ حمل",ship_date),("تاریخ ورود",arrival),("سند مرتبط",doc),("یادداشت",notes)]: form.addRow(label,w)
        create=QPushButton("ثبت محموله"); form.addRow(create); sl.addLayout(form)
        refresh=QPushButton("به‌روزرسانی محموله‌ها"); sl.addWidget(refresh)
        box=QVBoxLayout(); sl.addLayout(box)
        selected=QComboBox(); sl.addWidget(QLabel("محموله فعال برای ثبت قلم/هزینه")); sl.addWidget(selected)
        def refresh_shipments():
            while box.count():
                it=box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.international_trade.shipments()
            self.make_table(box,["شماره","جهت","طرف حساب","ارز","Incoterm","مبدأ","مقصد","حمل","ورود","وضعیت"],[(x.trade_no,x.direction,p.name,x.currency,x.incoterm,x.origin_country,x.destination_country,x.transport_mode,x.expected_arrival_date,x.status) for x,p in rows])
            selected.clear()
            for x,p in rows: selected.addItem(f"{x.trade_no} — {p.name} — {x.status}",x.id)
        def create_shipment():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.create_shipment(direction.currentText(),partner.currentData(),currency.currentData(),incoterm.currentText(),origin.text(),destination.text(),pol.text(),pod.text(),transport.currentText(),ship_date.text(),arrival.text(),hs.text(),doc.currentData(),notes.text(),self.session["username"])
            QMessageBox.information(self,"محموله" if ok else "خطا",msg)
            if ok: refresh_shipments()
        create.clicked.connect(create_shipment); refresh.clicked.connect(refresh_shipments); refresh_shipments(); tabs.addTab(shipments_tab,"محموله‌ها")

        detail_tab=QWidget(); dl=QVBoxLayout(detail_tab); df=QFormLayout(); product=QComboBox(); [product.addItem(f"{p.sku} — {p.name}",p.id) for p in self.international_trade.products()]; qty=QLineEdit("1"); price=QLineEdit(); item_currency=QComboBox(); [item_currency.addItem(c.code,c.code) for c in self.fx.currencies(True)]; item_hs=QLineEdit(); item_origin=QLineEdit(); add_item=QPushButton("ثبت قلم")
        for label,w in [("محموله",selected),("کالا",product),("تعداد",qty),("قیمت واحد",price),("ارز",item_currency),("HS Code",item_hs),("کشور سازنده",item_origin)]: df.addRow(label,w)
        df.addRow(add_item); dl.addLayout(df)
        costf=QFormLayout(); ctype=QComboBox(); ctype.addItems(["Freight","Insurance","Customs","Port","Brokerage","Inspection","Other"]); camount=QLineEdit(); ccurrency=QComboBox(); [ccurrency.addItem(c.code,c.code) for c in self.fx.currencies(True)]; crate=QLineEdit("1"); vendor=QLineEdit(); cref=QLineEdit(); add_cost=QPushButton("ثبت هزینه")
        for label,w in [("نوع هزینه",ctype),("مبلغ",camount),("ارز",ccurrency),("نرخ تبدیل",crate),("تأمین‌کننده",vendor),("مرجع",cref)]: costf.addRow(label,w)
        costf.addRow(add_cost); dl.addLayout(costf)
        landed=QLabel("-"); dl.addWidget(landed); detail_box=QVBoxLayout(); dl.addLayout(detail_box)
        def refresh_detail():
            sid=selected.currentData()
            while detail_box.count():
                it=detail_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            if not sid: landed.setText("محموله‌ای انتخاب نشده است."); return
            data=self.international_trade.landed_cost(sid); landed.setText(f"ارزش کالا: {data['goods_value']:,} {data['currency']} | هزینه‌های جانبی: {data['additional_costs']:,} | Landed Cost: {data['landed_cost']:,} {data['currency']}")
            items=self.international_trade.items(sid); self.make_table(detail_box,["SKU","کالا","تعداد","قیمت واحد","جمع","ارز","HS Code","مبدأ"],[(p.sku,p.name,x.quantity,f"{x.unit_price:,}",f"{x.line_total:,}",x.currency,x.hs_code,x.country_of_origin) for x,p in items])
            costs=self.international_trade.costs(sid); self.make_table(detail_box,["نوع هزینه","مبلغ","ارز","نرخ","مبلغ پایه","فروشنده","مرجع"],[(x.cost_type,f"{x.amount:,}",x.currency,x.exchange_rate,f"{x.base_amount:,}",x.vendor,x.reference) for x in costs])
        def add_trade_item():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.add_item(selected.currentData(),product.currentData(),qty.text(),price.text(),item_currency.currentData(),item_hs.text(),item_origin.text(),self.session["username"]); QMessageBox.information(self,"قلم" if ok else "خطا",msg); refresh_detail()
        def add_trade_cost():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.add_cost(selected.currentData(),ctype.currentText(),camount.text(),ccurrency.currentData(),crate.text(),vendor.text(),cref.text(),self.session["username"]); QMessageBox.information(self,"هزینه" if ok else "خطا",msg); refresh_detail()
        add_item.clicked.connect(add_trade_item); add_cost.clicked.connect(add_trade_cost); selected.currentIndexChanged.connect(lambda _: refresh_detail()); refresh_detail(); tabs.addTab(detail_tab,"اقلام و هزینه‌ها")

        customs_tab=QWidget(); cl=QVBoxLayout(customs_tab)
        cform=QFormLayout(); decl=QComboBox(); declaration_no=QLineEdit(); office=QLineEdit(); regime=QComboBox(); regime.addItems(["Import","Export","Transit","Temporary Import"]); declared=QLineEdit(); decl_currency=QComboBox(); [decl_currency.addItem(c.code,c.code) for c in self.fx.currencies(True)]; decl_hs=QLineEdit(); add_decl=QPushButton("ثبت اظهارنامه")
        for label,w in [("محموله",selected),("شماره اظهارنامه",declaration_no),("گمرک",office),("رویه",regime),("ارزش اظهار",declared),("ارز",decl_currency),("HS Code",decl_hs)]: cform.addRow(label,w)
        cform.addRow(add_decl); cl.addLayout(cform)
        chargef=QFormLayout(); charge_decl=QComboBox(); charge_type=QComboBox(); charge_type.addItems(["Duty","Import VAT","Tariff","Port Fee","Inspection Fee","Other"]); charge_amount=QLineEdit(); charge_cur=QComboBox(); [charge_cur.addItem(c.code,c.code) for c in self.fx.currencies(True)]; charge_rate=QLineEdit("1"); charge_ref=QLineEdit(); add_charge=QPushButton("ثبت عوارض/هزینه")
        for label,w in [("اظهارنامه",charge_decl),("نوع",charge_type),("مبلغ",charge_amount),("ارز",charge_cur),("نرخ",charge_rate),("مرجع",charge_ref)]: chargef.addRow(label,w)
        chargef.addRow(add_charge); cl.addLayout(chargef)
        docf=QFormLayout(); doc_type=QComboBox(); doc_type.addItems(["Customs Declaration","Release Order","Inspection Certificate","Certificate of Origin","Import License","Other"]); doc_no=QLineEdit(); doc_date=QLineEdit(); doc_status=QComboBox(); doc_status.addItems(["Pending","Received","Verified","Rejected"]); add_doc=QPushButton("ثبت سند ترخیص")
        for label,w in [("نوع سند",doc_type),("شماره",doc_no),("تاریخ",doc_date),("وضعیت",doc_status)]: docf.addRow(label,w)
        docf.addRow(add_doc); cl.addLayout(docf)
        alloc_method=QComboBox(); alloc_method.addItems(["Value","Quantity","Weight"]); allocate=QPushButton("تخصیص Landed Cost"); alloc_box=QVBoxLayout(); cl.addWidget(allocate); cl.addWidget(alloc_method); cl.addLayout(alloc_box)
        def refresh_customs():
            charge_decl.clear(); decl.clear()
            for d,sh in self.international_trade.customs_declarations():
                text=f"{d.declaration_no} — {sh.trade_no} — {d.status}"; decl.addItem(text,d.id); charge_decl.addItem(text,d.id)
            while alloc_box.count():
                it=alloc_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            sid=selected.currentData()
            if not sid: return
            ds=self.international_trade.customs_declarations(sid)
            self.make_table(alloc_box,["اظهارنامه","وضعیت","ارزش","ارز","نوع هزینه","هزینه پایه"],[(d.declaration_no,d.status,f"{d.declared_value:,}",d.currency,"—","") for d,_ in ds])
            allocs=self.international_trade.landed_allocations(sid)
            if allocs: self.make_table(alloc_box,["SKU","کالا","روش","تخصیص","هزینه کل","بهای واحد"],[(p.sku,p.name,a.allocation_method,f"{a.allocated_amount:,}",f"{a.total_item_cost:,}",f"{a.unit_landed_cost:,}") for a,i,p in allocs])
        def add_customs():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.create_customs_declaration(selected.currentData(),declaration_no.text(),office.text(),regime.currentText(),declared.text(),decl_currency.currentData(),decl_hs.text(),self.session["username"]); QMessageBox.information(self,"اظهارنامه" if ok else "خطا",msg); refresh_customs()
        def add_customs_charge():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.add_customs_charge(charge_decl.currentData(),charge_type.currentText(),charge_amount.text(),charge_cur.currentData(),charge_rate.text(),charge_ref.text(),self.session["username"]); QMessageBox.information(self,"هزینه" if ok else "خطا",msg); refresh_customs()
        def add_clearance():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.add_clearance_document(selected.currentData(),doc_type.currentText(),doc_no.text(),doc_date.text(),doc_status.currentText(),'',self.session["username"]); QMessageBox.information(self,"سند" if ok else "خطا",msg); refresh_customs()
        def do_allocate():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.allocate_landed_cost(selected.currentData(),alloc_method.currentText(),self.session["username"]); QMessageBox.information(self,"Landed Cost" if ok else "خطا",msg); refresh_customs()
        add_decl.clicked.connect(add_customs); add_charge.clicked.connect(add_customs_charge); add_doc.clicked.connect(add_clearance); allocate.clicked.connect(do_allocate); selected.currentIndexChanged.connect(lambda _: refresh_customs()); refresh_customs(); tabs.addTab(customs_tab,"گمرک و Landed Cost")

        status_tab=QWidget(); sf=QFormLayout(status_tab); status=QComboBox(); status.addItems(["Planned","In Transit","Arrived","Customs","Cleared","Completed","Cancelled"]); change=QPushButton("به‌روزرسانی وضعیت"); sf.addRow("محموله",selected); sf.addRow("وضعیت",status); sf.addRow(change); summary=QLabel("-"); sf.addRow("خلاصه",summary)
        def update_status():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت تجارت خارجی ندارید."); return
            ok,msg=self.international_trade.set_status(selected.currentData(),status.currentText(),self.session["username"]); QMessageBox.information(self,"وضعیت" if ok else "خطا",msg); refresh_shipments(); refresh_detail(); refresh_summary()
        def refresh_summary():
            d=self.international_trade.dashboard(); summary.setText(f"کل محموله: {d['shipments']} | واردات: {d['imports']} | صادرات: {d['exports']} | فعال: {d['active']} | مجموع Landed Cost: {d['landed_cost']:,}")
        change.clicked.connect(update_status); refresh_summary(); tabs.addTab(status_tab,"وضعیت و داشبورد")

    def receivable_payable_page(self, layout):
        layout.addWidget(QLabel("Phase 63 — مدیریت پیشرفته دریافتنی‌ها، پرداختنی‌ها، تعهدات و پیش‌بینی نقدینگی"))
        tabs=QTabWidget(); layout.addWidget(tabs)

        dash=QWidget(); dl=QVBoxLayout(dash)
        refresh=QPushButton("به‌روزرسانی داشبورد"); dl.addWidget(refresh)
        summary=QLabel("-"); summary.setStyleSheet("font-weight:900;padding:12px;"); dl.addWidget(summary)
        dl.addWidget(QLabel("Exposure مشتریان نسبت به سقف اعتبار")); exposure=QVBoxLayout(); dl.addLayout(exposure)
        refresh.clicked.connect(lambda: refresh_dashboard()); tabs.addTab(dash,"داشبورد")

        aging_tab=QWidget(); al=QVBoxLayout(aging_tab)
        kind=QComboBox(); kind.addItems(["دریافتنی مشتریان","پرداختنی تأمین‌کنندگان"]); al.addWidget(kind)
        aging_summary=QLabel("-"); al.addWidget(aging_summary); aging_box=QVBoxLayout(); al.addLayout(aging_box)
        def refresh_aging():
            k="receivable" if kind.currentIndex()==0 else "payable"; data=self.receivable_payable.aging(k); b=data["buckets"]
            aging_summary.setText(f"مانده باز: {data['total_open']:,} ریال | جاری: {b['current']:,} | 1-30: {b['1_30']:,} | 31-60: {b['31_60']:,} | 61-90: {b['61_90']:,} | بالای 90: {b['over_90']:,}")
            while aging_box.count():
                it=aging_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(aging_box,["فاکتور","طرف حساب","تاریخ","سررسید","مانده","روز تأخیر","بازه"],[(x["document_no"],x["partner"],x["document_date"],x["due_date"],f"{x['outstanding']:,}",x["overdue_days"],x["bucket"]) for x in data["rows"]])
        kind.currentIndexChanged.connect(refresh_aging); refresh_aging(); tabs.addTab(aging_tab,"Aging پیشرفته")

        schedule_tab=QWidget(); sl=QVBoxLayout(schedule_tab)
        form=QFormLayout(); doc=QComboBox(); [doc.addItem(f"{d.document_no} — {p}", d.id) for d,p,_ in self.commerce.documents("SalesInvoice") if _ > 0]
        installments=QLineEdit("3"); first_due=QLineEdit(datetime.utcnow().strftime("%Y-%m-%d")); interval=QLineEdit("30"); notes=QLineEdit()
        for label,w in [("فاکتور فروش",doc),("تعداد اقساط",installments),("اولین سررسید",first_due),("فاصله روز",interval),("یادداشت",notes)]: form.addRow(label,w)
        create=QPushButton("ایجاد برنامه اقساط"); form.addRow(create); sl.addLayout(form)
        schedule_box=QVBoxLayout(); sl.addLayout(schedule_box)
        def refresh_schedule():
            while schedule_box.count():
                it=schedule_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.receivable_payable.schedules("receivable")
            self.make_table(schedule_box,["قسط","فاکتور","مشتری","سررسید","مبلغ","پرداخت‌شده","وضعیت"],[(x.installment_no,d.document_no,p.name,x.due_date,f"{x.amount:,}",f"{x.paid_amount:,}",x.status) for x,d,p in rows])
        def create_schedule():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.receivable_payable.create_schedule(doc.currentData(),installments.text(),first_due.text(),interval.text(),self.session["username"],notes.text()); QMessageBox.information(self,"برنامه اقساط" if ok else "خطا",msg)
            if ok: refresh_schedule()
        create.clicked.connect(create_schedule); refresh_schedule(); tabs.addTab(schedule_tab,"اقساط و سررسیدها")

        promise_tab=QWidget(); pl=QVBoxLayout(promise_tab); pf=QFormLayout(); pdoc=QComboBox(); [pdoc.addItem(f"{d.document_no} — {p}", d.id) for d,p,_ in self.commerce.documents("SalesInvoice") if _ > 0]; pdate=QLineEdit((datetime.utcnow()+timedelta(days=7)).strftime("%Y-%m-%d")); pamount=QLineEdit(); pnotes=QLineEdit()
        for label,w in [("فاکتور",pdoc),("تاریخ وعده",pdate),("مبلغ",pamount),("یادداشت",pnotes)]: pf.addRow(label,w)
        pbtn=QPushButton("ثبت وعده پرداخت"); pf.addRow(pbtn); pl.addLayout(pf); promise_box=QVBoxLayout(); pl.addLayout(promise_box)
        def refresh_promises():
            while promise_box.count():
                it=promise_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.receivable_payable.promises("receivable")
            self.make_table(promise_box,["فاکتور","مشتری","تاریخ وعده","مبلغ","وضعیت","یادداشت"],[(d.document_no,p.name,x.promised_date,f"{x.amount:,}",x.status,x.notes) for x,d,p in rows])
        def create_promise():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.receivable_payable.create_promise(pdoc.currentData(),pdate.text(),pamount.text(),self.session["username"],pnotes.text()); QMessageBox.information(self,"وعده پرداخت" if ok else "خطا",msg)
            if ok: refresh_promises()
        pbtn.clicked.connect(create_promise); refresh_promises(); tabs.addTab(promise_tab,"وعده پرداخت")

        cash_tab=QWidget(); cl=QVBoxLayout(cash_tab); days=QLineEdit("30"); cb=QPushButton("محاسبه پیش‌بینی نقدینگی"); cf=QFormLayout(); cf.addRow("افق پیش‌بینی (روز)",days); cf.addRow(cb); cl.addLayout(cf); cash_summary=QLabel("-"); cl.addWidget(cash_summary); cash_box=QVBoxLayout(); cl.addLayout(cash_box)
        def refresh_cash():
            data=self.receivable_payable.cash_forecast(int(days.text() or 30)); cash_summary.setText(f"دریافت پیش‌بینی‌شده: {sum(x['amount'] for x in data['incoming']):,} ریال | پرداخت پیش‌بینی‌شده: {sum(x['amount'] for x in data['outgoing']):,} ریال | خالص: {data['net']:,} ریال")
            while cash_box.count():
                it=cash_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=[("دریافت",x["date"],x["document"],x["partner"],x["amount"]) for x in data["incoming"]]+[("پرداخت",x["date"],x["document"],x["partner"],-x["amount"]) for x in data["outgoing"]]
            self.make_table(cash_box,["نوع","تاریخ","مرجع","طرف حساب","مبلغ"],rows)
        cb.clicked.connect(refresh_cash); refresh_cash(); tabs.addTab(cash_tab,"پیش‌بینی نقدینگی")

        def refresh_dashboard():
            snap=self.receivable_payable.portfolio(); summary.setText(f"دریافتنی باز: {snap['receivable']['open']:,} | معوق: {snap['receivable']['overdue']:,} | پرداختنی باز: {snap['payable']['open']:,} | معوق: {snap['payable']['overdue']:,}")
            while exposure.count():
                it=exposure.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(exposure,["طرف حساب","Exposure","سقف اعتبار","اعتبار باقی‌مانده"],[(p.name,f"{e:,}",f"{l:,}",f"{r:,}") for p,e,l,r in snap['credit_exposure']])
        refresh_dashboard()

    def treasury_page(self, layout):
        layout.addWidget(QLabel("Phase 65 — خزانه‌داری پیشرفته، تطبیق خودکار و اتوماسیون بانکی"))
        tabs=QTabWidget(); layout.addWidget(tabs)

        dash=QWidget(); dl=QVBoxLayout(dash); refresh=QPushButton("به‌روزرسانی وضعیت نقدینگی"); dl.addWidget(refresh); summary=QLabel("-"); summary.setStyleSheet("font-weight:900;padding:12px;"); dl.addWidget(summary); box=QVBoxLayout(); dl.addLayout(box)
        def refresh_dash():
            data=self.treasury.cash_position(); summary.setText(f"کل نقدینگی: {data['total']:,} ریال | صندوق: {data['cash']:,} | بانک: {data['bank']:,}")
            while box.count():
                it=box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(box,["کد","حساب","نوع","بانک","شماره حساب","موجودی"],[(a.code,a.name,a.account_type,a.bank_name,a.account_number,f"{b:,}") for a,b in data['accounts']])
        refresh.clicked.connect(refresh_dash); refresh_dash(); tabs.addTab(dash,"وضعیت نقدینگی")

        acct=QWidget(); af=QFormLayout(acct); code=QLineEdit(); name=QLineEdit(); typ=QComboBox(); typ.addItems(["Cash","Bank"]); bank=QLineEdit(); num=QLineEdit(); iban=QLineEdit(); opening=QLineEdit("0"); add=QPushButton("ثبت حساب خزانه")
        for lab,w in [("کد",code),("نام",name),("نوع",typ),("نام بانک",bank),("شماره حساب",num),("شبا",iban),("موجودی افتتاحیه",opening)]: af.addRow(lab,w)
        af.addRow(add); acct_box=QVBoxLayout(); af.addRow(acct_box)
        def refresh_accounts():
            while acct_box.count():
                it=acct_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(acct_box,["کد","حساب","نوع","بانک","IBAN"],[(a.code,a.name,a.account_type,a.bank_name,a.iban) for a in self.treasury.accounts()])
        def add_account():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_account(code.text(),name.text(),typ.currentText(),bank.text(),num.text(),iban.text(),opening_balance=opening.text(),actor=self.session['username']); QMessageBox.information(self,"خزانه" if ok else "خطا",msg)
            if ok: refresh_accounts(); refresh_dash()
        add.clicked.connect(add_account); refresh_accounts(); tabs.addTab(acct,"حساب‌های بانکی و صندوق")

        tx=QWidget(); tf=QFormLayout(tx); ta=QComboBox(); [ta.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]; tt=QComboBox(); tt.addItems(["Deposit","Withdrawal","Adjustment"]); tam=QLineEdit(); tref=QLineEdit(); tdesc=QLineEdit(); tadd=QPushButton("ثبت تراکنش");
        for lab,w in [("حساب",ta),("نوع",tt),("مبلغ",tam),("مرجع",tref),("شرح",tdesc)]: tf.addRow(lab,w)
        tf.addRow(tadd); tbox=QVBoxLayout(); tf.addRow(tbox)
        def refresh_tx():
            while tbox.count():
                it=tbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(tbox,["تاریخ","حساب","نوع","مبلغ","مرجع","شرح","تطبیق"],[(t.transaction_date,a.name,t.transaction_type,f"{t.amount:,}",t.reference,t.description,"بله" if t.reconciled else "خیر") for t,a in self.treasury.transactions(limit=300)])
        def add_tx():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_transaction(ta.currentData(),tt.currentText(),tam.text(),tref.text(),tdesc.text(),self.session['username']); QMessageBox.information(self,"تراکنش" if ok else "خطا",msg)
            if ok: refresh_tx(); refresh_dash()
        tadd.clicked.connect(add_tx); refresh_tx(); tabs.addTab(tx,"تراکنش‌ها")

        transfer=QWidget(); trf=QFormLayout(transfer); src=QComboBox(); dst=QComboBox(); [src.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]; [dst.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]; trm=QLineEdit(); trref=QLineEdit(); tradd=QPushButton("انتقال بین حساب‌ها")
        for lab,w in [("مبدأ",src),("مقصد",dst),("مبلغ",trm),("مرجع",trref)]: trf.addRow(lab,w)
        trf.addRow(tradd); tradd.clicked.connect(lambda: self._treasury_transfer(src,dst,trm,trref,refresh_dash,refresh_tx)); tabs.addTab(transfer,"انتقال بین حساب‌ها")

        checks=QWidget(); cf=QFormLayout(checks); cn=QLineEdit(); ct=QComboBox(); ct.addItems(["Received","Issued"]); cp=QLineEdit(); cam=QLineEdit(); ci=QLineEdit(datetime.utcnow().strftime("%Y-%m-%d")); cd=QLineEdit((datetime.utcnow()+timedelta(days=30)).strftime("%Y-%m-%d")); cb=QLineEdit(); ca=QComboBox(); [ca.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]; cr=QLineEdit(); cadd=QPushButton("ثبت چک")
        for lab,w in [("شماره چک",cn),("نوع",ct),("طرف حساب",cp),("مبلغ",cam),("تاریخ صدور",ci),("سررسید",cd),("بانک",cb),("حساب",ca),("مرجع",cr)]: cf.addRow(lab,w)
        cf.addRow(cadd); cbox=QVBoxLayout(); cf.addRow(cbox)
        def refresh_checks():
            while cbox.count():
                it=cbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(cbox,["شماره","نوع","طرف حساب","مبلغ","سررسید","بانک","وضعیت"],[(c.check_no,c.check_type,c.party_name,f"{c.amount:,}",c.due_date,c.bank_name,c.status) for c,a in self.treasury.checks()])
        def add_check():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_check(cn.text(),ct.currentText(),cp.text(),cam.text(),ci.text(),cd.text(),cb.text(),ca.currentData(),cr.text(),actor=self.session['username']); QMessageBox.information(self,"چک" if ok else "خطا",msg)
            if ok: refresh_checks()
        cadd.clicked.connect(add_check); refresh_checks(); tabs.addTab(checks,"چک‌ها")

        recon=QWidget(); rf=QFormLayout(recon); ra=QComboBox(); [ra.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]; rd=QLineEdit(datetime.utcnow().strftime("%Y-%m-%d")); ram=QLineEdit(); rr=QLineEdit(); rid=QLineEdit(); rdesc=QLineEdit(); radd=QPushButton("ثبت گردش بانک")
        for lab,w in [("حساب",ra),("تاریخ",rd),("مبلغ (دریافت + / پرداخت -)",ram),("مرجع",rr),("شناسه خارجی",rid),("شرح",rdesc)]: rf.addRow(lab,w)
        rf.addRow(radd); rbox=QVBoxLayout(); rf.addRow(rbox)
        def refresh_recon():
            while rbox.count():
                it=rbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(rbox,["تاریخ","حساب","مبلغ","مرجع","شرح","تطبیق"],[(x.statement_date,a.name,f"{x.amount:,}",x.reference,x.description,"بله" if x.reconciled else "خیر") for x,a in self.treasury.statement_lines()])
        def add_statement():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.add_statement_line(ra.currentData(),rd.text(),ram.text(),rr.text(),rdesc.text(),rid.text(),self.session['username']); QMessageBox.information(self,"مغایرت بانکی" if ok else "خطا",msg)
            if ok: refresh_recon()
        radd.clicked.connect(add_statement); refresh_recon(); tabs.addTab(recon,"مغایرت بانکی")

        automation=QWidget(); al=QVBoxLayout(automation)
        al.addWidget(QLabel("Phase 65 — تطبیق خودکار گردش بانکی و Ruleهای پرداخت"))
        ar=QFormLayout(); an=QLineEdit(); ak=QLineEdit(); ad=QComboBox(); ad.addItems(["Any","In","Out"]); amin=QLineEdit("0"); amax=QLineEdit("0"); at=QComboBox(); at.addItems(["Deposit","Withdrawal"]); ades=QLineEdit(); aadd=QPushButton("ثبت Rule تطبیق")
        for lab,w in [("نام Rule",an),("کلمه کلیدی",ak),("جهت",ad),("حداقل مبلغ",amin),("حداکثر مبلغ (0=بدون محدودیت)",amax),("نوع تراکنش",at),("شرح تراکنش",ades)]: ar.addRow(lab,w)
        ar.addRow(aadd); al.addLayout(ar); rulebox=QVBoxLayout(); al.addLayout(rulebox)
        def refresh_rules():
            while rulebox.count():
                it=rulebox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(rulebox,["نام","کلیدواژه","جهت","حداقل","حداکثر","نوع","فعال"],[(r.name,r.keyword,r.direction,f"{r.min_amount:,}",f"{r.max_amount:,}" if r.max_amount else "—",r.target_transaction_type,"بله" if r.is_active else "خیر") for r in self.treasury.match_rules()])
        def add_rule():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_match_rule(an.text(),ak.text(),ad.currentText(),amin.text(),amax.text(),at.currentText(),ades.text(),self.session['username']); QMessageBox.information(self,"Rule" if ok else "خطا",msg)
            if ok: refresh_rules()
        aadd.clicked.connect(add_rule); refresh_rules()
        action_row=QHBoxLayout(); auto_btn=QPushButton("اجرای تطبیق خودکار"); create_btn=QPushButton("تطبیق خودکار + ایجاد تراکنش"); import_btn=QPushButton("ورود CSV صورت‌حساب"); action_row.addWidget(auto_btn); action_row.addWidget(create_btn); action_row.addWidget(import_btn); al.addLayout(action_row)
        matchbox=QVBoxLayout(); al.addLayout(matchbox)
        def refresh_matches():
            while matchbox.count():
                it=matchbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.treasury.suggest_matches(limit=300)
            self.make_table(matchbox,["تاریخ","حساب","مبلغ","مرجع","تطبیق تراکنش","Rule پیشنهادی","وضعیت"],[(st.statement_date,a.name,f"{st.amount:,}",st.reference,tx.reference if tx else "—",rule.name if rule else "—",st.match_status) for st,a,tx,rule in rows])
        def run_auto(create=False):
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            m,sug=self.treasury.auto_match(actor=self.session['username'],create_transactions=create); QMessageBox.information(self,"تطبیق بانکی",f"تطبیق قطعی: {m} | پیشنهاد Rule: {sug}"); refresh_matches(); refresh_dash(); refresh_tx()
        def import_csv():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            account,ok=QInputDialog.getItem(self,"حساب بانکی","حساب مقصد:",[f"{a.code} — {a.name}" for a in self.treasury.accounts(True)],0,False)
            if not ok: return
            accounts=self.treasury.accounts(True); idx=[f"{a.code} — {a.name}" for a in accounts].index(account)
            path,_=QFileDialog.getOpenFileName(self,"انتخاب CSV","","CSV (*.csv)")
            if not path: return
            c,sk,errs=self.treasury.import_statement_csv(accounts[idx].id,path,self.session['username']); QMessageBox.information(self,"ورود صورت‌حساب",f"ثبت: {c} | تکراری: {sk} | خطا: {len(errs)}"); refresh_matches()
        auto_btn.clicked.connect(lambda: run_auto(False)); create_btn.clicked.connect(lambda: run_auto(True)); import_btn.clicked.connect(import_csv); refresh_matches(); tabs.addTab(automation,"تطبیق خودکار و Ruleها")

        due=QWidget(); dl2=QVBoxLayout(due); days=QLineEdit("7"); btn=QPushButton("نمایش چک‌های سررسید نزدیک"); dbox=QVBoxLayout(); dl2.addWidget(QLabel("روزهای آینده")); dl2.addWidget(days); dl2.addWidget(btn); dl2.addLayout(dbox)
        def refresh_due():
            try: n=int(days.text() or 7)
            except ValueError: n=7
            while dbox.count():
                it=dbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(dbox,["شماره","نوع","طرف","مبلغ","سررسید","وضعیت"],[(c.check_no,c.check_type,c.party_name,f"{c.amount:,}",c.due_date,c.status) for c,a in self.treasury.due_checks(n)])
        btn.clicked.connect(refresh_due); refresh_due(); tabs.addTab(due,"سررسید چک‌ها")

        # Phase 99 — Advanced Treasury & Cash Management
        adv=QWidget(); av=QVBoxLayout(adv)
        av.addWidget(QLabel("Phase 99 — کنترل نقدینگی، پیش‌بینی جریان نقد و سناریوهای خزانه"))
        af=QFormLayout(); horizon=QLineEdit("30"); scenario=QComboBox(); scenario.addItems(["Base","Conservative","Optimistic"]); calc=QPushButton("محاسبه پیش‌بینی"); save=QPushButton("ذخیره Snapshot")
        af.addRow("افق پیش‌بینی (روز)",horizon); af.addRow("سناریو",scenario); af.addRow(calc); af.addRow(save); av.addLayout(af)
        adv_summary=QLabel("-"); adv_summary.setStyleSheet("font-weight:900;padding:12px;background:#eef0ff;border-radius:12px;"); av.addWidget(adv_summary)
        forecast_box=QVBoxLayout(); av.addLayout(forecast_box)
        def refresh_adv():
            try: days=max(1,int(horizon.text() or 30))
            except ValueError: days=30
            data=self.treasury.treasury_control_dashboard(days,scenario.currentText())
            f=data['forecast']; adv_summary.setText(f"موجودی آغازین: {f['opening_cash']:,} | ورود: {f['expected_inflow']:,} | خروج: {f['expected_outflow']:,} | خالص: {f['net']:,} | موجودی پایان: {f['closing_cash']:,} | حداقل پیش‌بینی: {f['minimum_projected_cash']:,} | ریسک: {f['risk_level']}")
            while forecast_box.count():
                it=forecast_box.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=[("ورود",x['date'],x['reference'],x['category'],f"{x['amount']:,}") for x in f['incoming']]+[("خروج",x['date'],x['reference'],x['category'],f"-{x['amount']:,}") for x in f['outgoing']]
            self.make_table(forecast_box,["نوع","تاریخ","مرجع","دسته","مبلغ"],rows)
            if data['alerts']:
                self.make_table(forecast_box,["حساب","کد","موجودی","حداقل","شدت"],[(a['account'],a['code'],f"{a['balance']:,}",f"{a['limit']:,}",a['severity']) for a in data['alerts']])
        calc.clicked.connect(refresh_adv)
        def save_snapshot():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.save_forecast_snapshot(horizon.text(),scenario.currentText(),self.session['username']); QMessageBox.information(self,"Snapshot" if ok else "خطا",msg); refresh_adv()
        save.clicked.connect(save_snapshot); refresh_adv(); tabs.addTab(adv,"کنترل نقدینگی و Forecast")

        commit=QWidget(); cml=QVBoxLayout(commit); cmf=QFormLayout(); ctype=QComboBox(); ctype.addItems(["Inflow","Outflow"]); camount=QLineEdit(); cdate=QLineEdit((datetime.utcnow()+timedelta(days=7)).strftime("%Y-%m-%d")); cref=QLineEdit(); ccat=QLineEdit("Other"); cnotes=QLineEdit(); caccount=QComboBox(); [caccount.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]
        for lab,w in [("نوع",ctype),("مبلغ",camount),("سررسید",cdate),("مرجع",cref),("دسته",ccat),("حساب خزانه",caccount),("یادداشت",cnotes)]: cmf.addRow(lab,w)
        cadd=QPushButton("ثبت تعهد نقدی"); cmf.addRow(cadd); cml.addLayout(cmf); cbox2=QVBoxLayout(); cml.addLayout(cbox2)
        def refresh_commitments():
            while cbox2.count():
                it=cbox2.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.treasury.cash_commitments(horizon_days=365)
            self.make_table(cbox2,["نوع","تاریخ","مبلغ","مرجع","دسته","حساب","وضعیت"],[(x.commitment_type,x.due_date,f"{x.amount:,}",x.reference,x.category,a.name if a else "—",x.status) for x,a in rows])
        def add_commitment():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_cash_commitment(ctype.currentText(),camount.text(),cdate.text(),cref.text(),ccat.text(),caccount.currentData(),cnotes.text(),self.session['username']); QMessageBox.information(self,"تعهد نقدی" if ok else "خطا",msg)
            if ok: refresh_commitments(); refresh_adv()
        cadd.clicked.connect(add_commitment); refresh_commitments(); tabs.addTab(commit,"تعهدات نقدی")

        limits=QWidget(); ll=QVBoxLayout(limits); lform=QFormLayout(); lacc=QComboBox(); [lacc.addItem(f"{a.code} — {a.name}",a.id) for a in self.treasury.accounts(True)]; ltype=QComboBox(); ltype.addItems(["MinimumBalance","DailyOutflow"]); lamt=QLineEdit(); lnotes=QLineEdit(); ladd=QPushButton("ثبت حد کنترل")
        for lab,w in [("حساب",lacc),("نوع حد",ltype),("مبلغ",lamt),("یادداشت",lnotes)]: lform.addRow(lab,w)
        lform.addRow(ladd); ll.addLayout(lform); lbox=QVBoxLayout(); ll.addLayout(lbox)
        def refresh_limits():
            while lbox.count():
                it=lbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.treasury.cash_limits(True); self.make_table(lbox,["حساب","نوع حد","مبلغ","ارز","فعال","یادداشت"],[(a.name,x.limit_type,f"{x.amount:,}",x.currency,"بله" if x.is_active else "خیر",x.notes) for x,a in rows])
        def add_limit():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_cash_limit(lacc.currentData(),ltype.currentText(),lamt.text(),notes=lnotes.text(),actor=self.session['username']); QMessageBox.information(self,"حد خزانه" if ok else "خطا",msg)
            if ok: refresh_limits(); refresh_adv()
        ladd.clicked.connect(add_limit); refresh_limits(); tabs.addTab(limits,"حدود و کنترل نقدینگی")

        payments=QWidget(); pl=QVBoxLayout(payments)
        pl.addWidget(QLabel("Phase 66 — درگاه پرداخت، پرداخت آنلاین و مدیریت تسویه"))
        summary=QLabel(); pl.addWidget(summary)
        pf=QFormLayout(); pg=QComboBox(); [pg.addItem(f"{g.name} — {g.provider}",g.id) for g in self.treasury.payment_gateways(True)]; amount=QLineEdit(); order=QLineEdit(); invoice=QLineEdit(); customer=QLineEdit(); create_pay=QPushButton("ایجاد درخواست پرداخت")
        for lab,w in [("درگاه",pg),("مبلغ",amount),("شماره سفارش",order),("شماره فاکتور",invoice),("مشتری",customer)]: pf.addRow(lab,w)
        pf.addRow(create_pay); pl.addLayout(pf)
        gateway_box=QFormLayout(); gn=QLineEdit(); gp=QLineEdit("Generic"); gf=QLineEdit("0"); gfixed=QLineEdit("0"); gdays=QLineEdit("1"); gcallback=QLineEdit(); gadd=QPushButton("ثبت درگاه")
        for lab,w in [("نام درگاه",gn),("Provider",gp),("کارمزد درصدی",gf),("کارمزد ثابت",gfixed),("روز تسویه",gdays),("Callback URL",gcallback)]: gateway_box.addRow(lab,w)
        gateway_box.addRow(gadd); pl.addLayout(gateway_box)
        actions=QHBoxLayout(); verify=QPushButton("تأیید پرداخت انتخاب‌شده"); settle=QPushButton("تسویه پرداخت انتخاب‌شده"); refresh=QPushButton("بروزرسانی"); actions.addWidget(verify); actions.addWidget(settle); actions.addWidget(refresh); pl.addLayout(actions)
        pbox=QVBoxLayout(); pl.addLayout(pbox)
        selected_payment={'id':None}
        def refresh_payments():
            d=self.treasury.payment_summary(); summary.setText(f"درخواست‌های ایجادشده: {d['created']:,} | پرداخت‌شده: {d['paid']:,} | کارمزد: {d['fees']:,} | تسویه‌شده: {d['settled']:,} | در انتظار: {d['pending']:,} ریال")
            while pbox.count():
                it=pbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.treasury.payment_transactions(limit=300)
            table=self.make_table(pbox,["ID","درگاه","مبلغ","سفارش","فاکتور","Authority","وضعیت","کارمزد","خالص"],[(p.id,g.name,f"{p.amount:,}",p.order_reference,p.invoice_reference,p.authority,p.status,f"{p.fee_amount:,}",f"{p.settlement_amount:,}") for p,g in rows])
            table.itemSelectionChanged.connect(lambda: selected_payment.update(id=(table.item(table.currentRow(),0).text() if table.currentRow()>=0 else None)))
        def add_gateway():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_payment_gateway(gn.text(),gp.text(),fee_percent=gf.text(),fee_fixed=gfixed.text(),settlement_days=gdays.text(),callback_url=gcallback.text(),actor=self.session['username']); QMessageBox.information(self,"درگاه" if ok else "خطا",msg)
            if ok:
                pg.clear(); [pg.addItem(f"{g.name} — {g.provider}",g.id) for g in self.treasury.payment_gateways(True)]; refresh_payments()
        def make_payment():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.treasury.create_payment_request(pg.currentData(),amount.text(),order.text(),invoice.text(),customer.text(),actor=self.session['username']); QMessageBox.information(self,"پرداخت" if ok else "خطا",msg); refresh_payments()
        def verify_selected():
            if not selected_payment['id']: QMessageBox.warning(self,"پرداخت","ابتدا یک پرداخت را انتخاب کنید."); return
            ext,ok=QInputDialog.getText(self,"تأیید پرداخت","شناسه تراکنش درگاه:")
            if not ok: return
            ok2,msg=self.treasury.verify_payment(int(selected_payment['id']),ext,actor=self.session['username']); QMessageBox.information(self,"تأیید پرداخت" if ok2 else "خطا",msg); refresh_payments()
        def settle_selected():
            if not selected_payment['id']: QMessageBox.warning(self,"تسویه","ابتدا یک پرداخت را انتخاب کنید."); return
            accounts=self.treasury.accounts(True); choices=[f"{a.code} — {a.name}" for a in accounts]
            if not choices: QMessageBox.warning(self,"تسویه","حساب خزانه فعالی وجود ندارد."); return
            choice,ok=QInputDialog.getItem(self,"حساب تسویه","حساب مقصد:",choices,0,False)
            if not ok: return
            idx=choices.index(choice); ref,ok=QInputDialog.getText(self,"مرجع تسویه","مرجع تسویه:")
            if not ok: return
            ok2,msg=self.treasury.create_settlement(int(selected_payment['id']),accounts[idx].id,ref,actor=self.session['username']); QMessageBox.information(self,"تسویه" if ok2 else "خطا",msg); refresh_payments(); refresh_dash(); refresh_tx()
        # Phase 67 — Provider adapters, secure webhooks and idempotent verification
        security_box=QGroupBox("امنیت درگاه و Webhook")
        sf=QFormLayout(security_box); secret=QLineEdit(); secret.setEchoMode(QLineEdit.Password); mode=QComboBox(); mode.addItems(["Adapter","Webhook","Hybrid"]); retries=QLineEdit("3"); save_sec=QPushButton("ذخیره تنظیمات امنیتی")
        sf.addRow("Webhook Secret",secret); sf.addRow("Verification Mode",mode); sf.addRow("حداکثر Retry",retries); sf.addRow(save_sec); pl.addWidget(security_box)
        webhook_box=QFrame(); wf=QFormLayout(webhook_box); wevent=QLineEdit(); wsignature=QLineEdit(); wpayload=QTextEdit(); wpayload.setPlaceholderText('{"authority":"...","status":"paid","external_transaction_id":"..."}'); process_webhook=QPushButton("پردازش Webhook")
        wf.addRow("Event ID",wevent); wf.addRow("Signature",wsignature); wf.addRow("Payload",wpayload); wf.addRow(process_webhook); pl.addWidget(webhook_box)
        gateway_health=QLabel(); pl.addWidget(gateway_health)
        webhook_table=QVBoxLayout(); pl.addLayout(webhook_table)
        def refresh_gateway_security():
            if pg.currentData():
                rows=self.treasury.payment_gateways(True); selected=next((g for g in rows if g.id==pg.currentData()),None)
                if selected:
                    secret.clear(); mode.setCurrentText(selected.verification_mode or "Adapter"); retries.setText(str(selected.max_retry_attempts or 3))
            h=self.payment_gateway.health_summary(); gateway_health.setText(f"Gatewayهای فعال: {h['active_gateways']} | Webhookها: {h['webhooks']} | Webhook ردشده: {h['rejected_webhooks']} | Verification ناموفق: {h['failed_verifications']}")
            while webhook_table.count():
                it=webhook_table.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            rows=self.payment_gateway.webhook_events(limit=100)
            self.make_table(webhook_table,["Event ID","درگاه","نوع","مرجع","Signature","وضعیت","پیام"],[(e.event_id,g.name,e.event_type,e.payment_reference,"OK" if e.signature_valid else "Invalid",e.processing_status,e.processing_message) for e,g in rows])
        def save_security():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.payment_gateway.configure_security(pg.currentData(),secret.text(),mode.currentText(),retries.text(),self.session["username"]); QMessageBox.information(self,"امنیت درگاه" if ok else "خطا",msg); refresh_gateway_security()
        def process_incoming_webhook():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            try: payload=wpayload.toPlainText().strip(); __import__("json").loads(payload)
            except Exception as exc: QMessageBox.warning(self,"Webhook",f"Payload JSON نامعتبر است: {exc}"); return
            ok,msg=self.payment_gateway.receive_webhook(pg.currentData(),wevent.text(),payload,wsignature.text(),self.session["username"]); QMessageBox.information(self,"Webhook" if ok else "خطا",msg); refresh_payments(); refresh_gateway_security()
        save_sec.clicked.connect(save_security); process_webhook.clicked.connect(process_incoming_webhook); pg.currentIndexChanged.connect(lambda _: refresh_gateway_security()); refresh_gateway_security()
        tabs.addTab(payments,"درگاه و پرداخت آنلاین")

        # Phase 68 — Multi-Currency, FX & International Finance
        fx_page=QWidget(); fxl=QVBoxLayout(fx_page)
        fxl.addWidget(QLabel("Phase 68 — ارزهای چندگانه، نرخ ارز و تسعیر مالی"))
        fx_summary=QLabel(); fxl.addWidget(fx_summary)
        fx_tabs=QTabWidget(); fxl.addWidget(fx_tabs)

        currencies_tab=QWidget(); cf=QFormLayout(currencies_tab); ccode=QLineEdit(); cname=QLineEdit(); csym=QLineEdit(); cbase=QCheckBox("ارز پایه"); cadd=QPushButton("ثبت ارز")
        for lab,w in [("کد ارز",ccode),("نام ارز",cname),("نماد",csym)]: cf.addRow(lab,w)
        cf.addRow(cbase); cf.addRow(cadd); cbox=QVBoxLayout(); cf.addRow(cbox)
        def refresh_currencies():
            while cbox.count():
                it=cbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(cbox,["کد","نام","نماد","پایه","فعال"],[(c.code,c.name,c.symbol,"بله" if c.is_base else "خیر","بله" if c.is_active else "خیر") for c in self.fx.currencies()])
        def add_currency():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.fx.add_currency(ccode.text(),cname.text(),csym.text(),cbase.isChecked(),self.session["username"]); QMessageBox.information(self,"ارز" if ok else "خطا",msg)
            if ok: refresh_currencies()
        cadd.clicked.connect(add_currency); refresh_currencies(); fx_tabs.addTab(currencies_tab,"ارزها")

        rates_tab=QWidget(); rf=QFormLayout(rates_tab); rq=QComboBox(); [rq.addItem(f"{c.code} — {c.name}",c.code) for c in self.fx.currencies(True) if c.code!="IRR"]; rr=QLineEdit(); rscale=QLineEdit("1"); rdate=QLineEdit(datetime.utcnow().strftime("%Y-%m-%d")); rsource=QLineEdit("Manual"); rnotes=QLineEdit(); radd=QPushButton("ثبت نرخ")
        for lab,w in [("ارز",rq),("نرخ به ارز پایه",rr),("مقیاس",rscale),("تاریخ",rdate),("منبع",rsource),("یادداشت",rnotes)]: rf.addRow(lab,w)
        rf.addRow(radd); rbox=QVBoxLayout(); rf.addRow(rbox)
        def refresh_rates():
            while rbox.count():
                it=rbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(rbox,["تاریخ","مبنأ","مقصد","نرخ","مقیاس","منبع"],[(r.effective_date,r.base_currency,r.quote_currency,f"{r.rate:,}",r.rate_scale,r.source) for r in self.fx.rates(limit=200)])
        def add_rate():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            ok,msg=self.fx.add_rate(rq.currentData(),rr.text(),rdate.text(),rsource.text(),rnotes.text(),self.session["username"],scale=rscale.text()); QMessageBox.information(self,"نرخ ارز" if ok else "خطا",msg)
            if ok: refresh_rates()
        radd.clicked.connect(add_rate); refresh_rates(); fx_tabs.addTab(rates_tab,"نرخ ارز")

        valuation_tab=QWidget(); vl=QVBoxLayout(valuation_tab); vrefresh=QPushButton("به‌روزرسانی ارزش ارزی خزانه"); vrevalue=QPushButton("محاسبه تسعیر") ; vl.addWidget(vrefresh); vl.addWidget(vrevalue); vbox=QVBoxLayout(); vl.addLayout(vbox)
        def refresh_valuation():
            rows,total=self.fx.treasury_valuation(); summary=self.fx.summary(); fx_summary.setText(f"ارزش کل خزانه به ارز پایه: {total:,} | حساب‌ها: {summary['accounts']} | بدون نرخ: {summary['missing_rates']} | سود/زیان تسعیر ثبت‌شده: {summary['revaluation_gain_loss']:,}")
            while vbox.count():
                it=vbox.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(vbox,["کد","حساب","ارز","موجودی ارزی","نرخ","مقیاس","ارزش پایه","وضعیت"],[(a.code,a.name,a.currency,f"{bal:,}",f"{rate:,}" if rate else "—",scale,f"{base:,}" if base is not None else "—",status) for a,bal,rate,scale,base,status in rows])
        def revalue():
            if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
            count=self.fx.revalue_treasury(actor=self.session["username"]); QMessageBox.information(self,"تسعیر",f"تسعیر {count} حساب ثبت شد."); refresh_valuation()
        vrefresh.clicked.connect(refresh_valuation); vrevalue.clicked.connect(revalue); refresh_valuation(); fx_tabs.addTab(valuation_tab,"ارزش‌گذاری و تسعیر")

        conv_tab=QWidget(); cf2=QFormLayout(conv_tab); ca=QLineEdit(); cfrom=QComboBox(); cto=QComboBox(); [cfrom.addItem(c.code,c.code) for c in self.fx.currencies(True)]; [cto.addItem(c.code,c.code) for c in self.fx.currencies(True)]; camt=QLineEdit(); ccalc=QPushButton("محاسبه تبدیل"); cres=QLabel("-")
        for lab,w in [("مبلغ",camt),("از ارز",cfrom),("به ارز",cto)]: cf2.addRow(lab,w)
        cf2.addRow(ccalc); cf2.addRow("نتیجه",cres)
        def calc_conversion():
            result=self.fx.convert(camt.text(),cfrom.currentData(),cto.currentData())
            if result[0]: cres.setText(f"{result[1]:,} {cto.currentData()} | نرخ {result[2]:,}/{result[3]}")
            else: cres.setText(result[1])
        ccalc.clicked.connect(calc_conversion); fx_tabs.addTab(conv_tab,"مبدل ارز")
        tabs.addTab(fx_page,"ارز و تسعیر")

    def _treasury_transfer(self, src, dst, amount, ref, refresh_dash, refresh_tx):
        if not self.can("finance.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مالی ندارید."); return
        ok,msg=self.treasury.transfer(src.currentData(),dst.currentData(),amount.text(),ref.text(),actor=self.session['username']); QMessageBox.information(self,"انتقال" if ok else "خطا",msg)
        if ok: refresh_dash(); refresh_tx()

    def finance_page(self, layout):
        layout.addWidget(QLabel("هسته مالی AshkanERP — کدینگ حساب‌ها، اسناد دوطرفه و مانده حساب"))
        account_card = QFrame()
        account_card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        af = QFormLayout(account_card)
        af.setContentsMargins(18, 18, 18, 18)
        code, name, typ = QLineEdit(), QLineEdit(), QComboBox()
        typ.addItems(["Asset", "Liability", "Equity", "Revenue", "Expense"])
        add_account = QPushButton("افزودن حساب")
        af.addRow("کد حساب", code); af.addRow("نام حساب", name); af.addRow("نوع حساب", typ); af.addRow(add_account)
        layout.addWidget(account_card)

        entry_card = QFrame()
        entry_card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        ef = QFormLayout(entry_card)
        ef.setContentsMargins(18, 18, 18, 18)
        debit, credit, amount, description = QComboBox(), QComboBox(), QLineEdit(), QLineEdit()
        self._populate_finance_accounts(debit); self._populate_finance_accounts(credit)
        amount.setPlaceholderText("مبلغ به ریال (عدد صحیح)")
        ef.addRow("حساب بدهکار", debit); ef.addRow("حساب بستانکار", credit)
        ef.addRow("مبلغ", amount); ef.addRow("شرح سند", description)
        post = QPushButton("ثبت سند حسابداری"); ef.addRow(post)
        layout.addWidget(entry_card)
        self.finance_tables = QVBoxLayout(); layout.addLayout(self.finance_tables)

        def refresh():
            self.refresh_finance()
            self._populate_finance_accounts(debit); self._populate_finance_accounts(credit)

        def save_account():
            if not self.can("finance.manage"):
                QMessageBox.warning(self, "عدم دسترسی", "مجوز ایجاد حساب مالی را ندارید.")
                return
            ok, msg = self.finance.add_account(code.text(), name.text(), typ.currentText())
            QMessageBox.information(self, "حسابداری" if ok else "خطا", msg)
            if ok: refresh()
        def post_entry():
            if not self.can("finance.manage"):
                QMessageBox.warning(self, "عدم دسترسی", "مجوز ثبت سند مالی را ندارید."); return
            ok, msg = self.finance.create_two_line_entry(debit.currentData(), credit.currentData(),
                                                          amount.text(), description.text(), self.session["username"])
            QMessageBox.information(self, "حسابداری" if ok else "خطا", msg)
            if ok: refresh()
        add_account.clicked.connect(save_account)
        post.clicked.connect(post_entry)
        refresh()

    def financial_reports_page(self, layout):
        service = FinancialReportsService()
        layout.addWidget(QLabel("گزارش‌های مالی بر اساس اسناد ثبت‌شده — مبالغ به ریال"))
        filters = QFrame(); filters.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;")
        form = QFormLayout(filters)
        start, end = QLineEdit(), QLineEdit()
        start.setPlaceholderText("YYYY-MM-DD (اختیاری)"); end.setPlaceholderText("YYYY-MM-DD (اختیاری)")
        form.addRow("از تاریخ", start); form.addRow("تا تاریخ / تاریخ ترازنامه", end)
        layout.addWidget(filters)
        tabs = QTabWidget(); layout.addWidget(tabs)
        trial_page, income_page, balance_page, ledger_page = QWidget(), QWidget(), QWidget(), QWidget()
        for page in (trial_page, income_page, balance_page, ledger_page):
            page.setLayout(QVBoxLayout()); tabs.addTab(page, "")
        tabs.setTabText(0, "تراز آزمایشی"); tabs.setTabText(1, "سود و زیان")
        tabs.setTabText(2, "ترازنامه"); tabs.setTabText(3, "دفتر معین")
        ledger_code = QComboBox()
        for account in self.finance.accounts(active_only=True):
            ledger_code.addItem(f"{account.code} — {account.name}", account.code)
        ledger_page.layout().addWidget(ledger_code)
        outputs = {"trial": None, "income": None, "balance": None, "ledger": None}
        def valid_dates():
            a, b = start.text().strip(), end.text().strip()
            try:
                if a: __import__("datetime").date.fromisoformat(a)
                if b: __import__("datetime").date.fromisoformat(b)
                if a and b and a > b: raise ValueError()
                return a or None, b or None
            except ValueError:
                QMessageBox.warning(self, "تاریخ نامعتبر", "تاریخ را با قالب YYYY-MM-DD وارد کنید و بازه را بررسی کنید.")
                return False, False
        def clear_page(page):
            while page.layout().count():
                item=page.layout().takeAt(0)
                if item.widget(): item.widget().deleteLater()
        def refresh_reports():
            a,b=valid_dates()
            if a is False: return
            for page in (trial_page,income_page,balance_page,ledger_page): clear_page(page)
            trial=service.trial_balance(a,b); outputs["trial"]=[("کد", "حساب", "نوع", "گردش بدهکار", "گردش بستانکار", "مانده بدهکار", "مانده بستانکار")]+trial
            self.make_table(trial_page.layout(), list(outputs["trial"][0]), outputs["trial"][1:])
            td,tc=service.journal_totals(a,b)
            trial_page.layout().addWidget(QLabel(f"جمع بدهکار: {td:,} ریال    |    جمع بستانکار: {tc:,} ریال    |    اختلاف: {td-tc:,}"))
            inc=service.income_statement(a,b); outputs["income"]=[("شرح", "مبلغ (ریال)"), ("درآمد",inc["revenue"]),("هزینه",inc["expenses"]),("سود / زیان خالص",inc["net_profit"]) ]
            self.make_table(income_page.layout(), ["شرح","مبلغ (ریال)"], outputs["income"][1:])
            bs=service.balance_sheet(b); outputs["balance"]=[("عنوان","مبلغ (ریال)"),("دارایی‌ها",bs["assets"]),("بدهی‌ها",bs["liabilities"]),("حقوق مالکانه",bs["equity"]),("سود / زیان دوره جاری",bs["current_profit"]),("جمع بدهی و حقوق مالکانه",bs["liabilities_equity"]),("اختلاف تراز",bs["difference"]) ]
            self.make_table(balance_page.layout(), ["عنوان","مبلغ (ریال)"], outputs["balance"][1:])
            account, lines=service.ledger(ledger_code.currentData(),a,b)
            if account:
                self.make_table(ledger_page.layout(), ["تاریخ","شماره سند","شرح","بدهکار","بستانکار","مانده"], lines)
                outputs["ledger"]=[("تاریخ","شماره سند","شرح","بدهکار","بستانکار","مانده")]+lines
        def export_report():
            key={0:"trial",1:"income",2:"balance",3:"ledger"}[tabs.currentIndex()]
            rows=outputs.get(key)
            if not rows:
                QMessageBox.information(self,"خروجی گزارش","ابتدا گزارش را به‌روزرسانی کنید."); return
            path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش",f"ashkanerp_{key}.csv","CSV (*.csv)")
            if not path: return
            import csv
            try:
                with open(path,"w",newline="",encoding="utf-8-sig") as f:
                    writer=csv.writer(f); writer.writerows(rows)
                QMessageBox.information(self,"خروجی گزارش",f"گزارش ذخیره شد:\n{path}")
            except OSError as exc:
                QMessageBox.critical(self,"خطای ذخیره",str(exc))
        actions=QHBoxLayout(); refresh=QPushButton("به‌روزرسانی گزارش‌ها"); export=QPushButton("خروجی CSV")
        refresh.clicked.connect(refresh_reports); export.clicked.connect(export_report)
        actions.addWidget(refresh); actions.addWidget(export); layout.addLayout(actions)
        refresh_reports()


    def general_ledger_page(self, layout):
        service=self.general_ledger
        layout.addWidget(QLabel("Phase 98 — دفترکل پیشرفته، کنترل Posting، مغایرت‌گیری و کنترل اختتامیه"))
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        dash=QWidget(); dl=QVBoxLayout(dash); cards=QGridLayout(); dl.addLayout(cards)
        labels=[QLabel("—") for _ in range(4)]
        for i,x in enumerate(labels): x.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;padding:18px;font-size:16px;font-weight:800;"); cards.addWidget(x,0,i)
        period=QComboBox(); dl.addWidget(period)
        checklist=QVBoxLayout(); dl.addLayout(checklist)
        def refresh_dash():
            period.clear()
            periods=FiscalPeriodService().list_periods()
            for p in periods: period.addItem(f"{p.name} | {p.start_date:%Y-%m-%d} تا {p.end_date:%Y-%m-%d} | {p.status}",p.id)
            rows=service.trial_balance(); td=sum(r[3] for r in rows); tc=sum(r[4] for r in rows); labels[0].setText(f"حساب‌ها\n{len(rows)}"); labels[1].setText(f"بدهکار\n{td:,}"); labels[2].setText(f"بستانکار\n{tc:,}"); labels[3].setText(f"اختلاف\n{td-tc:,}")
            while checklist.count():
                it=checklist.takeAt(0); w=it.widget(); w.deleteLater() if w else None
            if period.currentData():
                c=service.closing_checklist(period.currentData()); msg=f"Posted: {c.get('posted',0)} | Draft: {c.get('draft',0)} | اسناد نامتوازن: {len(c.get('unbalanced',[]))} | سند اختتامیه: {'دارد' if c.get('closing_entry') else 'ندارد'}"
                checklist.addWidget(QLabel(("✓ آماده کنترل اختتامیه" if c.get('ok') else "⚠ نیازمند بررسی")+" — "+msg))
        period.currentIndexChanged.connect(lambda _: refresh_dash()); refresh_dash(); tabs.addTab(dash,"داشبورد GL")

        tb=QWidget(); tl=QVBoxLayout(tb); tf=QHBoxLayout(); ts=QLineEdit(); te=QLineEdit(); ts.setPlaceholderText('از تاریخ YYYY-MM-DD'); te.setPlaceholderText('تا تاریخ YYYY-MM-DD'); tr=QPushButton('محاسبه Trial Balance'); tf.addWidget(ts);tf.addWidget(te);tf.addWidget(tr);tl.addLayout(tf); ttable=QVBoxLayout();tl.addLayout(ttable,1)
        def refresh_tb():
            try: rows=service.trial_balance(ts.text().strip() or None,te.text().strip() or None)
            except Exception as exc: QMessageBox.warning(self,'Trial Balance',str(exc));return
            while ttable.count():
                it=ttable.takeAt(0); w=it.widget(); w.deleteLater() if w else None
            self.make_table(ttable,['کد','حساب','نوع','بدهکار','بستانکار','مانده'],rows)
        tr.clicked.connect(refresh_tb); refresh_tb(); tabs.addTab(tb,'Trial Balance')

        ledger=QWidget(); ll=QVBoxLayout(ledger); lf=QHBoxLayout(); ac=QComboBox(); self._populate_finance_accounts(ac); ls=QLineEdit(); le=QLineEdit(); ls.setPlaceholderText('از تاریخ'); le.setPlaceholderText('تا تاریخ'); lr=QPushButton('نمایش دفتر حساب'); lf.addWidget(ac);lf.addWidget(ls);lf.addWidget(le);lf.addWidget(lr);ll.addLayout(lf); lbox=QVBoxLayout();ll.addLayout(lbox,1)
        def refresh_ledger():
            account,rows=service.account_ledger(ac.currentData(),ls.text().strip() or None,le.text().strip() or None)
            while lbox.count():
                it=lbox.takeAt(0);w=it.widget();w.deleteLater() if w else None
            if account:self.make_table(lbox,['تاریخ','شماره سند','شرح','بدهکار','بستانکار','مانده'],rows)
        lr.clicked.connect(refresh_ledger); tabs.addTab(ledger,'دفتر حساب')

        adj=QWidget(); al=QVBoxLayout(adj); af=QFormLayout(); ad=QComboBox(); cr=QComboBox(); self._populate_finance_accounts(ad); self._populate_finance_accounts(cr); amount=QLineEdit(); desc=QLineEdit(); dt=QLineEdit(); dt.setPlaceholderText('YYYY-MM-DD — خالی = امروز'); af.addRow('حساب بدهکار',ad);af.addRow('حساب بستانکار',cr);af.addRow('مبلغ',amount);af.addRow('شرح',desc);af.addRow('تاریخ',dt); ab=QPushButton('ثبت سند تعدیلی');af.addRow(ab);al.addLayout(af); rbox=QVBoxLayout();al.addLayout(rbox,1)
        def add_adjustment():
            if not self.can('finance.manage'): QMessageBox.warning(self,'عدم دسترسی','برای ثبت سند تعدیلی مجوز مدیریت مالی لازم است.');return
            ok,msg=service.post_adjustment(ad.currentData(),cr.currentData(),amount.text(),desc.text(),self.session['username'],dt.text().strip() or None); (QMessageBox.information if ok else QMessageBox.warning)(self,'سند تعدیلی',msg);
        ab.clicked.connect(add_adjustment); tabs.addTab(adj,'تعدیلات')

        rec=QWidget(); rl=QVBoxLayout(rec); rf=QFormLayout(); rac=QComboBox(); self._populate_finance_accounts(rac); rb=QLineEdit(); rd=QLineEdit(); rd.setPlaceholderText('YYYY-MM-DD'); rn=QLineEdit(); rsave=QPushButton('ثبت مغایرت‌گیری'); rf.addRow('حساب',rac);rf.addRow('مانده خارجی',rb);rf.addRow('تاریخ',rd);rf.addRow('یادداشت',rn);rf.addRow(rsave);rl.addLayout(rf); rtbl=QVBoxLayout();rl.addLayout(rtbl,1)
        def refresh_rec():
            while rtbl.count():
                it=rtbl.takeAt(0);w=it.widget();w.deleteLater() if w else None
            self.make_table(rtbl,['حساب','تاریخ','دفتر','خارجی','اختلاف','وضعیت','ثبت‌کننده'],[(a.code,r.as_of_date.strftime('%Y-%m-%d'),r.book_balance,r.external_balance,r.difference,r.status,r.prepared_by) for r,a in service.reconciliations()])
        def save_rec():
            if not self.can('finance.manage'): QMessageBox.warning(self,'عدم دسترسی','برای مغایرت‌گیری مجوز مدیریت مالی لازم است.');return
            ok,msg=service.reconcile(rac.currentData(),rb.text(),rd.text(),self.session['username'],notes=rn.text());(QMessageBox.information if ok else QMessageBox.warning)(self,'مغایرت‌گیری',msg);refresh_rec()
        rsave.clicked.connect(save_rec);refresh_rec();tabs.addTab(rec,'مغایرت‌گیری')

    def fiscal_periods_page(self, layout):
        service = FiscalPeriodService()
        layout.addWidget(QLabel("مدیریت دوره‌های مالی، کنترل ثبت اسناد و عملیات اختتامیه / افتتاحیه"))
        card = QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        form = QFormLayout(card); form.setContentsMargins(18,18,18,18)
        name, start, end = QLineEdit(), QLineEdit(), QLineEdit()
        name.setPlaceholderText("مثلاً سال مالی ۱۴۰۵")
        start.setPlaceholderText("YYYY-MM-DD"); end.setPlaceholderText("YYYY-MM-DD")
        form.addRow("نام دوره", name); form.addRow("تاریخ شروع", start); form.addRow("تاریخ پایان", end)
        create_btn = QPushButton("ایجاد دوره مالی"); form.addRow(create_btn); layout.addWidget(card)
        operations = QFrame(); operations.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        of = QFormLayout(operations); of.setContentsMargins(18,18,18,18)
        periods = QComboBox(); next_period = QComboBox(); retained = QLineEdit("3000")
        of.addRow("دوره انتخابی", periods); of.addRow("دوره بعدی برای سند افتتاحیه", next_period)
        of.addRow("کد حساب سود و زیان انباشته", retained)
        close_btn, opening_btn = QPushButton("بستن دوره و ثبت اختتامیه"), QPushButton("ایجاد سند افتتاحیه دوره بعد")
        of.addRow(close_btn); of.addRow(opening_btn); layout.addWidget(operations)
        table = QVBoxLayout(); layout.addLayout(table)

        def refresh():
            periods.clear(); next_period.clear()
            rows = service.list_periods()
            for item in rows:
                label = f"{item.name} | {item.start_date:%Y-%m-%d} تا {item.end_date:%Y-%m-%d} | {item.status}"
                periods.addItem(label, item.id)
                next_period.addItem(label, item.id)
            while table.count():
                it = table.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.make_table(table, ["نام دوره", "شروع", "پایان", "وضعیت", "بسته‌شده توسط", "زمان بستن"],
                [(x.name, x.start_date.strftime("%Y-%m-%d"), x.end_date.strftime("%Y-%m-%d"),
                  "بسته" if x.status == "Closed" else "باز", x.closed_by or "—",
                  x.closed_at.strftime("%Y-%m-%d %H:%M") if x.closed_at else "—") for x in rows])

        def create():
            if not self.can("finance.manage"):
                QMessageBox.warning(self, "عدم دسترسی", "مجوز مدیریت دوره مالی را ندارید."); return
            ok, msg = service.create_period(name.text(), start.text(), end.text(), self.session["username"])
            QMessageBox.information(self, "دوره مالی" if ok else "خطا", msg)
            if ok: name.clear(); start.clear(); end.clear(); refresh()

        def close_period():
            if not periods.currentData(): return
            answer = QMessageBox.question(self, "تأیید اختتامیه",
                "پس از بستن دوره، ثبت اسناد جدید در بازه آن مسدود می‌شود. ادامه می‌دهید؟")
            if answer != QMessageBox.StandardButton.Yes: return
            ok, msg = service.close_period(periods.currentData(), retained.text().strip(), self.session["username"])
            QMessageBox.information(self, "اختتامیه" if ok else "خطا", msg)
            refresh()

        def opening():
            if not periods.currentData() or not next_period.currentData(): return
            ok, msg = service.create_opening_entry(periods.currentData(), next_period.currentData(), self.session["username"])
            QMessageBox.information(self, "افتتاحیه" if ok else "خطا", msg)
            refresh()

        create_btn.clicked.connect(create); close_btn.clicked.connect(close_period); opening_btn.clicked.connect(opening)
        refresh()

    def _populate_finance_accounts(self, combo):
        combo.clear()
        for account in self.finance.accounts(active_only=True):
            combo.addItem(f"{account.code} — {account.name}", account.id)

    def refresh_finance(self):
        while self.finance_tables.count():
            item = self.finance_tables.takeAt(0)
            widget = item.widget()
            if widget: widget.deleteLater()
        self.make_table(self.finance_tables, ["کد", "حساب", "نوع", "بدهکار", "بستانکار", "مانده"],
                        [(a.code, a.name, a.account_type, d, c, b) for a, d, c, b in self.finance.account_balances()])
        self.make_table(self.finance_tables, ["شماره سند", "تاریخ", "شرح", "بدهکار", "بستانکار", "وضعیت"],
                        [(e.entry_no, e.entry_date, e.description, d, c, e.status) for e, d, c in self.finance.entries()])

    def bi_dashboard_page(self, layout):
        from datetime import date
        from PySide6.QtWidgets import QGroupBox
        header = QLabel("مرکز هوش تجاری و تصمیم‌سازی")
        header.setStyleSheet("font-size:24px;font-weight:900;color:#26335b;")
        layout.addWidget(header)
        hint = QLabel("شاخص‌ها از اسناد ثبت‌شده ERP محاسبه می‌شوند؛ بازه تاریخ بر اساس تاریخ میلادی ذخیره‌شده در پایگاه داده است.")
        hint.setStyleSheet("color:#718096;")
        layout.addWidget(hint)
        filters = QHBoxLayout()
        self.bi_start = QLineEdit(); self.bi_start.setPlaceholderText("از تاریخ YYYY-MM-DD")
        self.bi_end = QLineEdit(); self.bi_end.setPlaceholderText("تا تاریخ YYYY-MM-DD")
        self.bi_start.setText(date.today().replace(day=1).isoformat())
        self.bi_end.setText(date.today().isoformat())
        refresh = QPushButton("اعمال بازه و بروزرسانی")
        refresh.clicked.connect(self.refresh_bi_dashboard)
        filters.addWidget(QLabel("از")); filters.addWidget(self.bi_start); filters.addWidget(QLabel("تا")); filters.addWidget(self.bi_end); filters.addWidget(refresh)
        layout.addLayout(filters)
        actions = QHBoxLayout()
        csv_btn = QPushButton("خروجی CSV")
        pdf_btn = QPushButton("خروجی PDF")
        csv_btn.setProperty("secondary", True); pdf_btn.setProperty("secondary", True)
        csv_btn.clicked.connect(lambda: self.export_bi('csv'))
        pdf_btn.clicked.connect(lambda: self.export_bi('pdf'))
        actions.addWidget(csv_btn); actions.addWidget(pdf_btn); actions.addStretch()
        layout.addLayout(actions)
        self.bi_metrics = QGridLayout(); layout.addLayout(self.bi_metrics)
        charts = QHBoxLayout()
        self.bi_chart_sales = QFrame(); self.bi_chart_sales.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        self.bi_chart_layout = QVBoxLayout(self.bi_chart_sales)
        self.bi_chart_layout.addWidget(QLabel("مقایسه فروش و خرید"))
        self.bi_chart_area = QWidget(); self.bi_chart_area.setLayout(QVBoxLayout()); self.bi_chart_layout.addWidget(self.bi_chart_area)
        charts.addWidget(self.bi_chart_sales)
        self.bi_low_stock_frame = QFrame(); self.bi_low_stock_frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        self.bi_low_stock_layout = QVBoxLayout(self.bi_low_stock_frame); self.bi_low_stock_layout.addWidget(QLabel("هشدار کالاهای زیر حداقل موجودی"))
        charts.addWidget(self.bi_low_stock_frame)
        layout.addLayout(charts)
        self.bi_best_frame = QFrame(); self.bi_best_frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        self.bi_best_layout = QVBoxLayout(self.bi_best_frame); self.bi_best_layout.addWidget(QLabel("کالاهای پرفروش")); layout.addWidget(self.bi_best_frame)
        self.bi_recent_frame = QFrame(); self.bi_recent_frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
        self.bi_recent_layout = QVBoxLayout(self.bi_recent_frame); self.bi_recent_layout.addWidget(QLabel("آخرین اسناد تجاری")); layout.addWidget(self.bi_recent_frame)
        self.refresh_bi_dashboard()

    def _clear_layout(self, target):
        while target.count():
            item = target.takeAt(0)
            widget = item.widget()
            if widget: widget.deleteLater()
            elif item.layout(): self._clear_layout(item.layout())

    def refresh_bi_dashboard(self):
        try:
            data = self.analytics.dashboard(self.bi_start.text().strip() or None, self.bi_end.text().strip() or None)
        except Exception as exc:
            QMessageBox.warning(self, "بازه نامعتبر", str(exc)); return
        self.bi_data = data
        self._clear_layout(self.bi_metrics)
        metrics = [("فروش",data['sales']), ("خرید",data['purchases']), ("مطالبات",data['receivable']), ("بدهی به تأمین‌کننده",data['payable']), ("دریافت وجه",data['receipts']), ("پرداخت وجه",data['payments']), ("خالص جریان نقد",data['net_cash_movement']), ("کالاهای کم‌موجود",data['low_stock_count'])]
        for i,(title,value) in enumerate(metrics): self.bi_metrics.addWidget(MetricCard(title, f"{value:,}", "◈"), i//4, i%4)
        self._clear_layout(self.bi_chart_area.layout())
        self.bi_chart_area.layout().addWidget(MiniBarChart([data['sales'],data['purchases'],data['receipts'],data['payments']], ["فروش","خرید","دریافت","پرداخت"]))
        self._clear_layout(self.bi_low_stock_layout); self.bi_low_stock_layout.addWidget(QLabel("هشدار کالاهای زیر حداقل موجودی"))
        self.make_table(self.bi_low_stock_layout, ["کد","کالا","موجودی","حداقل"], data['low_stock'])
        self._clear_layout(self.bi_best_layout); self.bi_best_layout.addWidget(QLabel("کالاهای پرفروش"))
        self.make_table(self.bi_best_layout, ["شرح کالا","تعداد فروش","مبلغ"], data['best_sellers'])
        self._clear_layout(self.bi_recent_layout); self.bi_recent_layout.addWidget(QLabel("آخرین اسناد تجاری"))
        self.make_table(self.bi_recent_layout, ["شماره","نوع","تاریخ","طرف حساب","مبلغ","وضعیت"], data['recent_documents'])

    def export_bi(self, kind):
        data = getattr(self, 'bi_data', None)
        if not data: return
        path, _ = QFileDialog.getSaveFileName(self, "ذخیره گزارش", "AshkanERP_Management_Report." + ("csv" if kind == 'csv' else "pdf"), "CSV (*.csv)" if kind == 'csv' else "PDF (*.pdf)")
        if not path: return
        headers = ["شاخص", "مقدار"]
        rows = [("فروش",data['sales']),("خرید",data['purchases']),("مطالبات",data['receivable']),("بدهی",data['payable']),("دریافت",data['receipts']),("پرداخت",data['payments']),("خالص جریان نقد",data['net_cash_movement']),("کالاهای کم‌موجود",data['low_stock_count'])]
        try:
            if kind == 'csv': self.report_export.export_csv(path, headers, rows)
            else: self.report_export.export_pdf(path, "گزارش مدیریتی AshkanERP", headers, rows, rtl=True)
            QMessageBox.information(self, "گزارش آماده شد", "فایل گزارش با موفقیت ذخیره شد.")
        except Exception as exc: QMessageBox.critical(self, "خطا در خروجی", str(exc))

    def hr_page(self, layout):
        stats = self.hr.summary()
        cards = QHBoxLayout()
        for label, value in [("پرسنل فعال", stats["employees"]), ("واحدهای سازمانی", stats["departments"]),
                             ("مرخصی‌های در انتظار", stats["pending_leaves"])]:
            frame = QFrame(); frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:8px;")
            box = QVBoxLayout(frame)
            a = QLabel(label); a.setStyleSheet("color:#73809b;")
            b = QLabel(str(value)); b.setStyleSheet("font-size:20px;font-weight:900;color:#273451;")
            box.addWidget(a); box.addWidget(b); cards.addWidget(frame)
        layout.addLayout(cards)
        if self.can("hr.manage"):
            form = QFrame(); form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;")
            grid = QGridLayout(form)
            self.hr_code=QLineEdit(); self.hr_code.setPlaceholderText("کد پرسنلی")
            self.hr_first=QLineEdit(); self.hr_first.setPlaceholderText("نام")
            self.hr_last=QLineEdit(); self.hr_last.setPlaceholderText("نام خانوادگی")
            self.hr_nid=QLineEdit(); self.hr_nid.setPlaceholderText("کد ملی")
            self.hr_phone=QLineEdit(); self.hr_phone.setPlaceholderText("تلفن")
            self.hr_email=QLineEdit(); self.hr_email.setPlaceholderText("ایمیل")
            self.hr_job=QLineEdit(); self.hr_job.setPlaceholderText("عنوان شغلی")
            self.hr_hire=QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.hr_salary=QLineEdit(); self.hr_salary.setPlaceholderText("حقوق پایه ماهانه (ریال)")
            self.hr_contract=QComboBox()
            for label,value in [("دائمی","Permanent"),("موقت","Temporary"),("پروژه‌ای","Project"),("ساعتی","Hourly")]:
                self.hr_contract.addItem(label,value)
            self.hr_department=QComboBox()
            self.refresh_hr_departments()
            fields=[("کد پرسنلی",self.hr_code),("نام",self.hr_first),("نام خانوادگی",self.hr_last),
                    ("کد ملی",self.hr_nid),("تلفن",self.hr_phone),("ایمیل",self.hr_email),
                    ("عنوان شغلی",self.hr_job),("تاریخ استخدام YYYY-MM-DD",self.hr_hire),
                    ("حقوق پایه",self.hr_salary),("نوع قرارداد",self.hr_contract),("واحد",self.hr_department)]
            for i,(label,w) in enumerate(fields):
                grid.addWidget(QLabel(label),(i//4)*2,i%4); grid.addWidget(w,(i//4)*2+1,i%4)
            save=QPushButton("ثبت پرونده پرسنلی"); save.clicked.connect(self.hr_create_employee)
            dep_code=QLineEdit(); dep_code.setPlaceholderText("کد واحد جدید")
            dep_name=QLineEdit(); dep_name.setPlaceholderText("نام واحد جدید")
            dep_manager=QLineEdit(); dep_manager.setPlaceholderText("مدیر واحد")
            self.hr_dep_code,self.hr_dep_name,self.hr_dep_manager=dep_code,dep_name,dep_manager
            add_dep=QPushButton("ثبت واحد"); add_dep.setProperty("secondary",True); add_dep.clicked.connect(self.hr_create_department)
            grid.addWidget(save,6,0,1,2); grid.addWidget(dep_code,6,2); grid.addWidget(dep_name,6,3)
            grid.addWidget(dep_manager,7,0,1,2); grid.addWidget(add_dep,7,2,1,2)
            layout.addWidget(form)
        self.hr_tabs=QTabWidget()
        employees_tab=QWidget(); el=QVBoxLayout(employees_tab)
        self.hr_employee_table=QTableWidget(); self.hr_employee_table.setColumnCount(8)
        self.hr_employee_table.setHorizontalHeaderLabels(["شناسه","کد","نام","واحد","عنوان شغلی","نوع قرارداد","حقوق پایه","وضعیت"])
        el.addWidget(self.hr_employee_table)
        if self.can("hr.manage"):
            att=QHBoxLayout()
            self.hr_att_date=QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.hr_att_status=QComboBox()
            for label,value in [("حاضر","Present"),("غایب","Absent"),("دورکار","Remote"),("مأموریت","Mission"),("مرخصی","Leave")]:
                self.hr_att_status.addItem(label,value)
            self.hr_att_hours=QLineEdit("8"); self.hr_att_overtime=QLineEdit("0")
            mark=QPushButton("ثبت حضور و غیاب برای پرسنل انتخاب‌شده"); mark.clicked.connect(self.hr_record_attendance)
            att.addWidget(self.hr_att_date); att.addWidget(self.hr_att_status); att.addWidget(self.hr_att_hours)
            att.addWidget(self.hr_att_overtime); att.addWidget(mark); el.addLayout(att)
        self.hr_tabs.addTab(employees_tab,"پرسنل و حضور و غیاب")
        leave_tab=QWidget(); ll=QVBoxLayout(leave_tab)
        self.hr_leave_table=QTableWidget(); self.hr_leave_table.setColumnCount(6)
        self.hr_leave_table.setHorizontalHeaderLabels(["شناسه","پرسنل","نوع","از تاریخ","تا تاریخ","وضعیت"])
        ll.addWidget(self.hr_leave_table)
        if self.can("hr.manage"):
            leave_actions=QHBoxLayout()
            approve=QPushButton("تأیید درخواست"); approve.clicked.connect(lambda: self.hr_decide_leave("Approved"))
            reject=QPushButton("رد درخواست"); reject.setProperty("secondary",True); reject.clicked.connect(lambda: self.hr_decide_leave("Rejected"))
            leave_actions.addWidget(approve); leave_actions.addWidget(reject); ll.addLayout(leave_actions)
        self.hr_tabs.addTab(leave_tab,"درخواست‌های مرخصی")
        payroll_tab=QWidget(); pl=QVBoxLayout(payroll_tab)
        if self.can("hr.payroll"):
            payroll_actions=QHBoxLayout()
            self.hr_pay_period=QLineEdit(datetime.now().strftime("%Y-%m"))
            self.hr_overtime_rate=QLineEdit("0"); self.hr_deduction=QLineEdit("0")
            generate=QPushButton("محاسبه حقوق دوره"); generate.clicked.connect(self.hr_generate_payroll)
            payroll_actions.addWidget(QLabel("دوره YYYY-MM")); payroll_actions.addWidget(self.hr_pay_period)
            payroll_actions.addWidget(QLabel("نرخ هر ساعت اضافه‌کاری")); payroll_actions.addWidget(self.hr_overtime_rate)
            payroll_actions.addWidget(QLabel("کسورات ثابت هر نفر")); payroll_actions.addWidget(self.hr_deduction)
            payroll_actions.addWidget(generate); pl.addLayout(payroll_actions)
        self.hr_payroll_table=QTableWidget(); self.hr_payroll_table.setColumnCount(6)
        self.hr_payroll_table.setHorizontalHeaderLabels(["شناسه","دوره","تعداد نفرات","ناخالص","کسورات","خالص"])
        pl.addWidget(self.hr_payroll_table)
        self.hr_tabs.addTab(payroll_tab,"حقوق و دستمزد")

        # Phase 101 — Advanced HR
        advanced_tab=QWidget(); al=QVBoxLayout(advanced_tab)
        if self.can("hr.manage"):
            pos_box=QGroupBox("سمت‌ها و قراردادهای استخدامی"); pg=QGridLayout(pos_box)
            self.hr_pos_code=QLineEdit(); self.hr_pos_title=QLineEdit(); self.hr_pos_grade=QLineEdit(); self.hr_contract_no=QLineEdit()
            self.hr_contract_type=QComboBox(); self.hr_contract_type.addItems(["Permanent","FixedTerm","PartTime","Consultant"])
            self.hr_contract_start=QLineEdit(datetime.now().strftime("%Y-%m-%d")); self.hr_contract_end=QLineEdit(); self.hr_contract_salary=QLineEdit("0"); self.hr_contract_hours=QLineEdit("8")
            fields=[("کد سمت",self.hr_pos_code),("عنوان سمت",self.hr_pos_title),("گرید",self.hr_pos_grade),("شماره قرارداد",self.hr_contract_no),("نوع قرارداد",self.hr_contract_type),("شروع",self.hr_contract_start),("پایان",self.hr_contract_end),("حقوق قرارداد",self.hr_contract_salary)]
            for i,(lab,w) in enumerate(fields): pg.addWidget(QLabel(lab),0,i); pg.addWidget(w,1,i)
            pg.addWidget(QLabel("پرسنل قرارداد"),2,0); self.hr_contract_employee=QComboBox(); pg.addWidget(self.hr_contract_employee,3,0,1,2)
            pg.addWidget(QLabel("ساعت کاری"),2,2); pg.addWidget(self.hr_contract_hours,3,2)
            pbtn=QPushButton("ثبت سمت"); pbtn.clicked.connect(self.hr_create_position); cbtn=QPushButton("ثبت قرارداد"); cbtn.clicked.connect(self.hr_create_contract)
            pg.addWidget(pbtn,3,4); pg.addWidget(cbtn,3,5); al.addWidget(pos_box)
        contract_table=QTableWidget(); contract_table.setColumnCount(7); contract_table.setHorizontalHeaderLabels(["شناسه","شماره قرارداد","پرسنل","نوع","شروع","پایان","حقوق"])
        self.hr_contract_table=contract_table; al.addWidget(contract_table)

        comp_box=QGroupBox("مزایا و کسورات"); cg=QGridLayout(comp_box)
        self.hr_comp_code=QLineEdit(); self.hr_comp_name=QLineEdit(); self.hr_comp_kind=QComboBox(); self.hr_comp_kind.addItems(["Allowance","Deduction","Bonus","Insurance","Tax"])
        self.hr_comp_amount=QLineEdit("0"); self.hr_comp_employee=QComboBox(); self.hr_comp_component=QComboBox(); self.hr_comp_taxable=QCheckBox("مشمول مالیات"); self.hr_comp_taxable.setChecked(True); self.hr_comp_insurable=QCheckBox("مشمول بیمه"); self.hr_comp_insurable.setChecked(True)
        for i,(lab,w) in enumerate([("کد",self.hr_comp_code),("نام",self.hr_comp_name),("نوع",self.hr_comp_kind),("مبلغ",self.hr_comp_amount)]): cg.addWidget(QLabel(lab),0,i); cg.addWidget(w,1,i)
        cg.addWidget(self.hr_comp_taxable,0,4); cg.addWidget(self.hr_comp_insurable,1,4); cg.addWidget(QLabel("پرسنل"),2,0); cg.addWidget(self.hr_comp_employee,3,0,1,2); cg.addWidget(QLabel("مولفه موجود"),2,2); cg.addWidget(self.hr_comp_component,3,2,1,2)
        cb=QPushButton("ثبت مولفه حقوق"); cb.clicked.connect(self.hr_create_component); ab=QPushButton("اختصاص به پرسنل"); ab.clicked.connect(self.hr_assign_component); cg.addWidget(cb,3,4); cg.addWidget(ab,3,5); al.addWidget(comp_box)

        leave_box=QGroupBox("مانده مرخصی"); lg=QGridLayout(leave_box)
        self.hr_balance_employee=QComboBox(); self.hr_balance_year=QLineEdit(str(datetime.now().year)); self.hr_balance_entitlement=QLineEdit("26"); self.hr_balance_carried=QLineEdit("0"); self.hr_balance_type=QComboBox(); self.hr_balance_type.addItems(["Annual","Sick","Unpaid","Mission"])
        for i,(lab,w) in enumerate([("پرسنل",self.hr_balance_employee),("سال",self.hr_balance_year),("نوع",self.hr_balance_type),("سهمیه",self.hr_balance_entitlement),("انتقالی",self.hr_balance_carried)]): lg.addWidget(QLabel(lab),0,i); lg.addWidget(w,1,i)
        lb=QPushButton("ثبت / محاسبه مانده"); lb.clicked.connect(self.hr_update_balance); lg.addWidget(lb,1,5); al.addWidget(leave_box)

        posting=QGroupBox("تأیید حقوق و انتقال به دفترکل"); pg2=QGridLayout(posting)
        self.hr_post_run=QComboBox(); self.hr_debit_account=QComboBox(); self.hr_credit_account=QComboBox()
        approve=QPushButton("تأیید دوره"); approve.clicked.connect(self.hr_approve_payroll); post=QPushButton("انتقال به دفترکل"); post.clicked.connect(self.hr_post_payroll)
        pg2.addWidget(QLabel("دوره حقوق"),0,0); pg2.addWidget(self.hr_post_run,1,0); pg2.addWidget(QLabel("حساب هزینه حقوق"),0,1); pg2.addWidget(self.hr_debit_account,1,1); pg2.addWidget(QLabel("حقوق پرداختنی"),0,2); pg2.addWidget(self.hr_credit_account,1,2); pg2.addWidget(approve,1,3); pg2.addWidget(post,1,4); al.addWidget(posting)
        self.hr_tabs.addTab(advanced_tab,"مدیریت پیشرفته HR")
        layout.addWidget(self.hr_tabs,1)
        self.refresh_hr_advanced()
        self.refresh_hr_tables()

    def refresh_hr_departments(self):
        if not hasattr(self,"hr_department"): return
        self.hr_department.clear()
        for dep in self.hr.departments():
            self.hr_department.addItem(dep.name,dep.id)

    def hr_create_department(self):
        ok,msg=self.hr.create_department(self.hr_dep_code.text(),self.hr_dep_name.text(),
            self.hr_dep_manager.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"واحد سازمانی",msg)
        if ok: self.refresh_hr_departments()

    def hr_create_employee(self):
        ok,msg=self.hr.create_employee(self.hr_code.text(),self.hr_first.text(),self.hr_last.text(),
            self.hr_nid.text(),self.hr_phone.text(),self.hr_email.text(),self.hr_department.currentData(),
            self.hr_job.text(),self.hr_hire.text(),self.hr_contract.currentData(),self.hr_salary.text(),
            self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"پرسنل",msg)
        if ok: self.refresh_hr_tables()

    def refresh_hr_tables(self):
        deps={d.id:d.name for d in self.hr.departments()}
        emps=self.hr.employees()
        self._hr_employee_ids=[e.id for e in emps]
        self._hr_employee_names={e.id:f"{e.first_name} {e.last_name}" for e in emps}
        self.hr_employee_table.setRowCount(len(emps))
        for r,e in enumerate(emps):
            vals=[e.id,e.employee_code,self._hr_employee_names[e.id],deps.get(e.department_id,"-"),
                  e.job_title,e.contract_type,f"{e.base_salary:,}","فعال" if e.is_active else "غیرفعال"]
            for c,v in enumerate(vals): self.hr_employee_table.setItem(r,c,QTableWidgetItem(str(v)))
        leaves=self.hr.leave_requests()
        self._hr_leave_ids=[x.id for x in leaves]
        self.hr_leave_table.setRowCount(len(leaves))
        for r,x in enumerate(leaves):
            vals=[x.id,self._hr_employee_names.get(x.employee_id,str(x.employee_id)),x.leave_type,
                  x.start_date.strftime("%Y-%m-%d"),x.end_date.strftime("%Y-%m-%d"),x.status]
            for c,v in enumerate(vals): self.hr_leave_table.setItem(r,c,QTableWidgetItem(str(v)))
        runs=self.hr.payroll_runs()
        self.hr_payroll_table.setRowCount(len(runs))
        for r,x in enumerate(runs):
            vals=[x.id,x.period_key,x.employee_count,f"{x.gross_total:,}",f"{x.deduction_total:,}",f"{x.net_total:,}"]
            for c,v in enumerate(vals): self.hr_payroll_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.hr_employee_table.resizeColumnsToContents(); self.hr_leave_table.resizeColumnsToContents()
        self.hr_payroll_table.resizeColumnsToContents()

    def hr_record_attendance(self):
        row=self.hr_employee_table.currentRow()
        if row<0: return QMessageBox.warning(self,"حضور و غیاب","ابتدا یک پرسنل انتخاب کنید.")
        emp_id=self._hr_employee_ids[row]
        ok,msg=self.hr.record_attendance(emp_id,self.hr_att_date.text(),self.hr_att_status.currentData(),
            self.hr_att_hours.text(),self.hr_att_overtime.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"حضور و غیاب",msg)

    def hr_decide_leave(self,decision):
        row=self.hr_leave_table.currentRow()
        if row<0: return QMessageBox.warning(self,"مرخصی","ابتدا یک درخواست انتخاب کنید.")
        ok,msg=self.hr.decide_leave(self._hr_leave_ids[row],decision,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"مرخصی",msg)
        self.refresh_hr_tables()

    def hr_generate_payroll(self):
        ok,msg=self.hr.generate_payroll(self.hr_pay_period.text(),self.hr_overtime_rate.text(),
            self.hr_deduction.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"حقوق و دستمزد",msg)
        self.refresh_hr_tables()


    def refresh_hr_advanced(self):
        if not hasattr(self,"hr_contract_employee"): return
        emps=self.hr.employees(active_only=True)
        combos=[self.hr_contract_employee,self.hr_comp_employee,self.hr_balance_employee]
        for cb in combos:
            cb.clear()
            for e in emps: cb.addItem(f"{e.employee_code} - {e.first_name} {e.last_name}",e.id)
        self.hr_comp_component.clear()
        for c in self.hr.salary_components(): self.hr_comp_component.addItem(f"{c.code} - {c.name}",c.id)
        self.hr_post_run.clear()
        for r in self.hr.payroll_runs(): self.hr_post_run.addItem(f"{r.period_key} | {r.status} | {r.net_total:,}",r.id)
        self.hr_debit_account.clear(); self.hr_credit_account.clear()
        try:
            with DBSessionLocal() as db:
                from app.db.models import FinanceAccount
                accounts=db.query(FinanceAccount).filter_by(is_active=True).order_by(FinanceAccount.code).all()
                for a in accounts:
                    self.hr_debit_account.addItem(f"{a.code} - {a.name}",a.id); self.hr_credit_account.addItem(f"{a.code} - {a.name}",a.id)
        except Exception: pass
        rows=self.hr.contracts(); self.hr_contract_table.setRowCount(len(rows))
        for r,(c,e) in enumerate(rows):
            vals=[c.id,c.contract_no,f"{e.first_name} {e.last_name}",c.contract_type,c.start_date.strftime("%Y-%m-%d"),c.end_date.strftime("%Y-%m-%d") if c.end_date else "بدون پایان",f"{c.base_salary:,}"]
            for col,v in enumerate(vals): self.hr_contract_table.setItem(r,col,QTableWidgetItem(str(v)))
        self.hr_contract_table.resizeColumnsToContents()

    def hr_create_position(self):
        ok,msg=self.hr.create_position(self.hr_pos_code.text(),self.hr_pos_title.text(),self.hr_department.currentData(),self.hr_pos_grade.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"سمت سازمانی",msg)

    def hr_create_contract(self):
        ok,msg=self.hr.create_contract(self.hr_contract_employee.currentData(),self.hr_contract_no.text(),self.hr_contract_type.currentText(),self.hr_contract_start.text(),self.hr_contract_end.text(),self.hr_contract_salary.text(),self.hr_contract_hours.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"قرارداد استخدامی",msg)
        if ok:self.refresh_hr_advanced()

    def hr_create_component(self):
        ok,msg=self.hr.create_salary_component(self.hr_comp_code.text(),self.hr_comp_name.text(),self.hr_comp_kind.currentText(),self.hr_comp_amount.text(),self.hr_comp_taxable.isChecked(),self.hr_comp_insurable.isChecked(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"مولفه حقوق",msg)
        if ok:self.refresh_hr_advanced()

    def hr_assign_component(self):
        ok,msg=self.hr.assign_salary_component(self.hr_comp_employee.currentData(),self.hr_comp_component.currentData(),self.hr_comp_amount.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"اختصاص مولفه",msg)

    def hr_update_balance(self):
        ok,msg=self.hr.upsert_leave_balance(self.hr_balance_employee.currentData(),self.hr_balance_year.text(),self.hr_balance_type.currentText(),self.hr_balance_entitlement.text(),self.hr_balance_carried.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"مانده مرخصی",msg)

    def hr_approve_payroll(self):
        run_id=self.hr_post_run.currentData()
        ok,msg=self.hr.approve_payroll(run_id,"Approved",self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"تأیید حقوق",msg); self.refresh_hr_tables(); self.refresh_hr_advanced()

    def hr_post_payroll(self):
        run_id=self.hr_post_run.currentData(); debit=self.hr_debit_account.currentData(); credit=self.hr_credit_account.currentData()
        ok,msg=self.hr.post_payroll_to_gl(run_id,debit,credit,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"دفترکل",msg); self.refresh_hr_advanced()


    def projects_page(self, layout):
        stats=self.projects.summary()
        cards=QHBoxLayout()
        for label,value in [("کل پروژه‌ها",stats["total"]),("فعال",stats["active"]),("تکمیل‌شده",stats["completed"]),
                            ("پروژه‌های عقب‌افتاده",stats["overdue"]),("وظایف باز",stats["tasks_open"]),
                            ("بودجه کل",f'{stats["budget"]:,}'),("هزینه ثبت‌شده",f'{stats["spent"]:,}')]:
            frame=QFrame(); frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:8px;")
            box=QVBoxLayout(frame); lab=QLabel(label); lab.setStyleSheet("color:#73809b;")
            val=QLabel(str(value)); val.setStyleSheet("font-size:18px;font-weight:900;color:#273451;")
            box.addWidget(lab); box.addWidget(val); cards.addWidget(frame)
        layout.addLayout(cards)
        if self.can("projects.manage"):
            form=QFrame(); form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:10px;")
            grid=QGridLayout(form)
            self.pr_code=QLineEdit(); self.pr_code.setPlaceholderText("کد پروژه")
            self.pr_name=QLineEdit(); self.pr_name.setPlaceholderText("نام پروژه")
            self.pr_client=QLineEdit(); self.pr_client.setPlaceholderText("کارفرما / مشتری")
            self.pr_manager=QLineEdit(self.session.get("full_name") or self.session.get("username",""))
            self.pr_start=QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.pr_end=QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.pr_budget=QLineEdit("0"); self.pr_desc=QLineEdit(); self.pr_desc.setPlaceholderText("شرح پروژه")
            fields=[("کد",self.pr_code),("نام پروژه",self.pr_name),("کارفرما",self.pr_client),("مدیر پروژه",self.pr_manager),
                    ("شروع YYYY-MM-DD",self.pr_start),("پایان YYYY-MM-DD",self.pr_end),("بودجه (ریال)",self.pr_budget)]
            for i,(lab,w) in enumerate(fields): grid.addWidget(QLabel(lab),0,i); grid.addWidget(w,1,i)
            grid.addWidget(self.pr_desc,2,0,1,5)
            save=QPushButton("ایجاد پروژه"); save.clicked.connect(self.create_project_ui); grid.addWidget(save,2,5,1,2)
            layout.addWidget(form)
        search=QHBoxLayout(); self.pr_search=QLineEdit(); self.pr_search.setPlaceholderText("جستجوی کد، نام یا کارفرما")
        refresh=QPushButton("جستجو / تازه‌سازی"); refresh.clicked.connect(self.refresh_projects_ui)
        search.addWidget(self.pr_search); search.addWidget(refresh); layout.addLayout(search)
        self.pr_table=QTableWidget(); self.pr_table.setColumnCount(9)
        self.pr_table.setHorizontalHeaderLabels(["شناسه","کد","پروژه","کارفرما","مدیر","شروع","پایان","بودجه (ریال)","وضعیت / پیشرفت"])
        layout.addWidget(self.pr_table,2)
        actions=QHBoxLayout()
        if self.can("projects.manage"):
            self.pr_status=QComboBox()
            for st,fa in [("Planning","برنامه‌ریزی"),("Active","فعال"),("On Hold","متوقف"),("Completed","تکمیل‌شده"),("Cancelled","لغوشده")]: self.pr_status.addItem(fa,st)
            self.pr_progress=QLineEdit("0"); self.pr_progress.setMaximumWidth(75)
            update=QPushButton("ثبت وضعیت و پیشرفت"); update.clicked.connect(self.update_project_ui)
            add_task=QPushButton("افزودن وظیفه"); add_task.clicked.connect(self.add_project_task_ui)
            add_mile=QPushButton("افزودن نقطه عطف"); add_mile.clicked.connect(self.add_project_milestone_ui)
            add_exp=QPushButton("ثبت هزینه"); add_exp.clicked.connect(self.add_project_expense_ui)
            for w in [self.pr_status,self.pr_progress,update,add_task,add_mile,add_exp]: actions.addWidget(w)
        layout.addLayout(actions)
        tabs=QTabWidget(); layout.addWidget(tabs,2)
        task_page=QWidget(); tl=QVBoxLayout(task_page)
        self.pr_task_table=QTableWidget(); self.pr_task_table.setColumnCount(8)
        self.pr_task_table.setHorizontalHeaderLabels(["شناسه","پروژه","وظیفه","مسئول","اولویت","وضعیت","موعد","ساعت تخمینی"])
        tl.addWidget(self.pr_task_table)
        task_actions=QHBoxLayout()
        if self.can("projects.manage"):
            self.pr_task_status=QComboBox()
            for st,fa in [("Todo","برای انجام"),("In Progress","در حال انجام"),("Blocked","مسدود"),("Done","انجام‌شده")]: self.pr_task_status.addItem(fa,st)
            task_update=QPushButton("به‌روزرسانی وظیفه انتخاب‌شده"); task_update.clicked.connect(self.update_project_task_ui)
            task_actions.addWidget(self.pr_task_status); task_actions.addWidget(task_update)
        tl.addLayout(task_actions); tabs.addTab(task_page,"وظایف")
        mile_page=QWidget(); ml=QVBoxLayout(mile_page)
        self.pr_mile_table=QTableWidget(); self.pr_mile_table.setColumnCount(5)
        self.pr_mile_table.setHorizontalHeaderLabels(["شناسه","پروژه","نقطه عطف","موعد","وضعیت"])
        ml.addWidget(self.pr_mile_table); tabs.addTab(mile_page,"نقاط عطف")
        exp_page=QWidget(); el=QVBoxLayout(exp_page)
        self.pr_exp_table=QTableWidget(); self.pr_exp_table.setColumnCount(5)
        self.pr_exp_table.setHorizontalHeaderLabels(["شناسه","پروژه","شرح هزینه","تاریخ","مبلغ (ریال)"])
        el.addWidget(self.pr_exp_table); tabs.addTab(exp_page,"هزینه‌ها")
        self.refresh_projects_ui()

    def _selected_project_id(self):
        row=self.pr_table.currentRow()
        return self._pr_ids[row] if 0 <= row < len(self._pr_ids) else None

    def refresh_projects_ui(self):
        rows=self.projects.projects(self.pr_search.text() if hasattr(self,"pr_search") else "")
        self._pr_ids=[x.id for x in rows]; names={x.id:x.name for x in rows}
        self.pr_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            vals=[x.id,x.code,x.name,x.client_name,x.manager,x.start_date.strftime("%Y-%m-%d"),x.end_date.strftime("%Y-%m-%d"),f"{x.budget:,}",f"{x.status} / {x.progress}%"]
            for c,v in enumerate(vals): self.pr_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.pr_table.resizeColumnsToContents()
        tasks=self.projects.tasks(); self._pr_task_ids=[x.id for x in tasks]; self.pr_task_table.setRowCount(len(tasks))
        for r,x in enumerate(tasks):
            vals=[x.id,names.get(x.project_id,str(x.project_id)),x.title,x.assignee,x.priority,x.status,x.due_date.strftime("%Y-%m-%d"),x.estimated_hours]
            for c,v in enumerate(vals): self.pr_task_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.pr_task_table.resizeColumnsToContents()
        miles=self.projects.milestones(); self.pr_mile_table.setRowCount(len(miles))
        for r,x in enumerate(miles):
            vals=[x.id,names.get(x.project_id,str(x.project_id)),x.title,x.due_date.strftime("%Y-%m-%d"),x.status]
            for c,v in enumerate(vals): self.pr_mile_table.setItem(r,c,QTableWidgetItem(str(v)))
        exps=self.projects.expenses(); self.pr_exp_table.setRowCount(len(exps))
        for r,x in enumerate(exps):
            vals=[x.id,names.get(x.project_id,str(x.project_id)),x.title,x.expense_date.strftime("%Y-%m-%d"),f"{x.amount:,}"]
            for c,v in enumerate(vals): self.pr_exp_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.pr_mile_table.resizeColumnsToContents(); self.pr_exp_table.resizeColumnsToContents()

    def create_project_ui(self):
        ok,msg=self.projects.create_project(self.pr_code.text(),self.pr_name.text(),self.pr_client.text(),self.pr_manager.text(),
            self.pr_start.text(),self.pr_end.text(),self.pr_budget.text(),self.pr_desc.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"مدیریت پروژه",msg)
        if ok: self.refresh_projects_ui()

    def update_project_ui(self):
        pid=self._selected_project_id()
        if not pid: return QMessageBox.warning(self,"پروژه","ابتدا یک پروژه انتخاب کنید.")
        ok,msg=self.projects.update_project(pid,self.pr_status.currentData(),self.pr_progress.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"پروژه",msg); self.refresh_projects_ui()

    def add_project_task_ui(self):
        pid=self._selected_project_id()
        if not pid: return QMessageBox.warning(self,"وظیفه","ابتدا یک پروژه انتخاب کنید.")
        title,ok=QInputDialog.getText(self,"وظیفه","عنوان وظیفه:")
        if not ok or not title.strip(): return
        assignee,ok=QInputDialog.getText(self,"وظیفه","مسئول:")
        if not ok: return
        start,ok=QInputDialog.getText(self,"وظیفه","تاریخ شروع YYYY-MM-DD:",text=datetime.now().strftime("%Y-%m-%d"))
        if not ok: return
        due,ok=QInputDialog.getText(self,"وظیفه","موعد تحویل YYYY-MM-DD:",text=start)
        if not ok: return
        estimate,ok=QInputDialog.getText(self,"وظیفه","ساعت تخمینی:",text="0")
        if not ok: return
        ok,msg=self.projects.create_task(pid,title,assignee,"Medium",start,due,estimate)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"وظیفه",msg); self.refresh_projects_ui()

    def update_project_task_ui(self):
        row=self.pr_task_table.currentRow()
        if row<0: return QMessageBox.warning(self,"وظیفه","ابتدا یک وظیفه انتخاب کنید.")
        ok,msg=self.projects.update_task(self._pr_task_ids[row],self.pr_task_status.currentData())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"وظیفه",msg); self.refresh_projects_ui()

    def add_project_milestone_ui(self):
        pid=self._selected_project_id()
        if not pid: return QMessageBox.warning(self,"نقطه عطف","ابتدا یک پروژه انتخاب کنید.")
        title,ok=QInputDialog.getText(self,"نقطه عطف","عنوان:")
        if not ok or not title.strip(): return
        due,ok=QInputDialog.getText(self,"نقطه عطف","موعد YYYY-MM-DD:")
        if not ok: return
        ok,msg=self.projects.add_milestone(pid,title,due)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"نقطه عطف",msg); self.refresh_projects_ui()

    def add_project_expense_ui(self):
        pid=self._selected_project_id()
        if not pid: return QMessageBox.warning(self,"هزینه","ابتدا یک پروژه انتخاب کنید.")
        title,ok=QInputDialog.getText(self,"هزینه پروژه","شرح هزینه:")
        if not ok or not title.strip(): return
        amount,ok=QInputDialog.getText(self,"هزینه پروژه","مبلغ ریال:")
        if not ok: return
        d,ok=QInputDialog.getText(self,"هزینه پروژه","تاریخ YYYY-MM-DD:",text=datetime.now().strftime("%Y-%m-%d"))
        if not ok: return
        ok,msg=self.projects.add_expense(pid,title,amount,d)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"هزینه پروژه",msg); self.refresh_projects_ui()


    def project_accounting_page(self, layout):
        stats=self.project_accounting.summary()
        cards=QHBoxLayout()
        for label,value in [("پروژه‌ها",stats["projects"]),("هزینه واقعی",f'{stats["cost"]:,}'),("درآمد پروژه",f'{stats["revenue"]:,}'),("سود پروژه",f'{stats["profit"]:,}'),("حاشیه سود",f'{stats["margin"]}%')]:
            frame=QFrame(); frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:8px;")
            box=QVBoxLayout(frame); lab=QLabel(label); lab.setStyleSheet("color:#73809b;"); val=QLabel(str(value)); val.setStyleSheet("font-size:18px;font-weight:900;color:#273451;"); box.addWidget(lab); box.addWidget(val); cards.addWidget(frame)
        layout.addLayout(cards)
        self.pa_project=QComboBox()
        projects=self.projects.projects()
        for p in projects: self.pa_project.addItem(f"{p.code} — {p.name}",p.id)
        self.pa_project.currentIndexChanged.connect(self.refresh_project_accounting_ui)
        top=QHBoxLayout(); top.addWidget(QLabel("پروژه:")); top.addWidget(self.pa_project,2)
        refresh=QPushButton("تازه‌سازی"); refresh.clicked.connect(self.refresh_project_accounting_ui); top.addWidget(refresh)
        layout.addLayout(top)
        pnl=QFrame(); pnl.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:10px;"); pg=QGridLayout(pnl)
        self.pa_pnl=QLabel("-"); self.pa_pnl.setStyleSheet("font-size:15px;font-weight:800;"); pg.addWidget(QLabel("وضعیت سود و زیان:"),0,0); pg.addWidget(self.pa_pnl,0,1,1,5)
        if self.can("project_accounting.manage"):
            add_cost=QPushButton("ثبت هزینه پروژه"); add_cost.clicked.connect(self.add_project_cost_ui)
            add_rev=QPushButton("ثبت درآمد پروژه"); add_rev.clicked.connect(self.add_project_revenue_ui)
            labor=QPushButton("ثبت هزینه نیروی انسانی"); labor.clicked.connect(self.add_project_labor_ui)
            snap=QPushButton("ثبت Snapshot مالی"); snap.clicked.connect(self.snapshot_project_ui)
            for i,w in enumerate((add_cost,add_rev,labor,snap)): pg.addWidget(w,1,i)
        layout.addWidget(pnl)
        self.pa_table=QTableWidget(); self.pa_table.setColumnCount(8); self.pa_table.setHorizontalHeaderLabels(["کد","پروژه","بودجه","هزینه","درآمد","سود/زیان","حاشیه سود","پیشرفت"]); layout.addWidget(self.pa_table,2)
        self.pa_cost_table=QTableWidget(); self.pa_cost_table.setColumnCount(6); self.pa_cost_table.setHorizontalHeaderLabels(["نوع","شرح","مبلغ","تعداد","منبع","تاریخ"])
        self.pa_rev_table=QTableWidget(); self.pa_rev_table.setColumnCount(5); self.pa_rev_table.setHorizontalHeaderLabels(["شرح","مبلغ","منبع","تاریخ","وضعیت"])
        tabs=QTabWidget(); cpage=QWidget(); cl=QVBoxLayout(cpage); cl.addWidget(self.pa_cost_table); tabs.addTab(cpage,"هزینه‌ها")
        rpage=QWidget(); rl=QVBoxLayout(rpage); rl.addWidget(self.pa_rev_table); tabs.addTab(rpage,"درآمدها")
        layout.addWidget(tabs,2)
        self.refresh_project_accounting_ui()

    def _pa_pid(self):
        return self.pa_project.currentData() if hasattr(self,"pa_project") else None

    def refresh_project_accounting_ui(self):
        rows=self.project_accounting.all_project_pnl(); self.pa_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            vals=[x["code"],x["name"],f'{x["budget"]:,}',f'{x["cost"]:,}',f'{x["revenue"]:,}',f'{x["profit"]:,}',f'{(x["profit"]/x["revenue"]*100 if x["revenue"] else 0):.2f}%',f'{x["progress"]}%']
            for c,v in enumerate(vals): self.pa_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.pa_table.resizeColumnsToContents()
        pid=self._pa_pid()
        if not pid: self.pa_pnl.setText("پروژه‌ای برای تحلیل وجود ندارد."); self.pa_cost_table.setRowCount(0); self.pa_rev_table.setRowCount(0); return
        pnl=self.project_accounting.project_pnl(pid)
        self.pa_pnl.setText(f'بودجه: {pnl["budget"]:,} | هزینه: {pnl["cost"]:,} | درآمد: {pnl["revenue"]:,} | سود/زیان: {pnl["profit"]:,} | حاشیه: {pnl["margin"]}% | انحراف بودجه: {pnl["budget_variance"]:,}')
        self.pa_cost_table.setRowCount(len(pnl["costs"])+len(pnl["legacy_expenses"]))
        rr=0
        for x in pnl["costs"]:
            vals=[x.cost_type,x.description,f'{x.amount:,}',x.quantity,x.source_type,x.cost_date.strftime("%Y-%m-%d")]
            for c,v in enumerate(vals): self.pa_cost_table.setItem(rr,c,QTableWidgetItem(str(v)))
            rr+=1
        for x in pnl["legacy_expenses"]:
            vals=[x.category,x.title,f'{x.amount:,}',1,"Legacy Expense",x.expense_date.strftime("%Y-%m-%d")]
            for c,v in enumerate(vals): self.pa_cost_table.setItem(rr,c,QTableWidgetItem(str(v)))
            rr+=1
        self.pa_rev_table.setRowCount(len(pnl["revenues"]))
        for r,x in enumerate(pnl["revenues"]):
            vals=[x.description,f'{x.amount:,}',x.source_type,x.revenue_date.strftime("%Y-%m-%d"),x.status]
            for c,v in enumerate(vals): self.pa_rev_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.pa_cost_table.resizeColumnsToContents(); self.pa_rev_table.resizeColumnsToContents()

    def add_project_cost_ui(self):
        pid=self._pa_pid()
        if not pid: return QMessageBox.warning(self,"حسابداری پروژه","ابتدا پروژه را انتخاب کنید.")
        desc,ok=QInputDialog.getText(self,"هزینه پروژه","شرح هزینه:")
        if not ok or not desc.strip(): return
        amount,ok=QInputDialog.getText(self,"هزینه پروژه","مبلغ ریال:",text="0")
        if not ok: return
        typ,ok=QInputDialog.getItem(self,"نوع هزینه","نوع:",["Material","Labor","Expense","Subcontract","Service","Other"],0,False)
        if not ok: return
        d,ok=QInputDialog.getText(self,"هزینه پروژه","تاریخ YYYY-MM-DD:",text=datetime.now().strftime("%Y-%m-%d"))
        if not ok: return
        ok,msg=self.project_accounting.add_cost(pid,typ,desc,amount,1,0,d,"Manual","",self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"حسابداری پروژه",msg); self.refresh_project_accounting_ui()

    def add_project_revenue_ui(self):
        pid=self._pa_pid()
        if not pid: return QMessageBox.warning(self,"درآمد پروژه","ابتدا پروژه را انتخاب کنید.")
        desc,ok=QInputDialog.getText(self,"درآمد پروژه","شرح درآمد:")
        if not ok or not desc.strip(): return
        amount,ok=QInputDialog.getText(self,"درآمد پروژه","مبلغ ریال:",text="0")
        if not ok: return
        d,ok=QInputDialog.getText(self,"درآمد پروژه","تاریخ YYYY-MM-DD:",text=datetime.now().strftime("%Y-%m-%d"))
        if not ok: return
        ok,msg=self.project_accounting.add_revenue(pid,desc,amount,d,"Manual","",self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"درآمد پروژه",msg); self.refresh_project_accounting_ui()

    def add_project_labor_ui(self):
        pid=self._pa_pid()
        if not pid: return QMessageBox.warning(self,"نیروی انسانی پروژه","ابتدا پروژه را انتخاب کنید.")
        tasks=self.projects.tasks(pid)
        if not tasks: return QMessageBox.warning(self,"نیروی انسانی پروژه","برای این پروژه وظیفه‌ای وجود ندارد.")
        items=[f"{t.id} — {t.title}" for t in tasks]
        selected,ok=QInputDialog.getItem(self,"هزینه نیروی انسانی","وظیفه:",items,0,False)
        if not ok: return
        tid=int(selected.split(" — ",1)[0]); hours,ok=QInputDialog.getText(self,"هزینه نیروی انسانی","ساعت:",text="1")
        if not ok: return
        rate,ok=QInputDialog.getText(self,"هزینه نیروی انسانی","نرخ ساعتی ریال:",text="0")
        if not ok: return
        ok,msg=self.project_accounting.record_task_labor(pid,tid,hours,rate,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"هزینه نیروی انسانی",msg); self.refresh_project_accounting_ui()

    def snapshot_project_ui(self):
        pid=self._pa_pid()
        if not pid: return QMessageBox.warning(self,"Snapshot","ابتدا پروژه را انتخاب کنید.")
        fc,ok=QInputDialog.getText(self,"Forecast هزینه","هزینه پیش‌بینی‌شده:",text="0")
        if not ok: return
        fr,ok=QInputDialog.getText(self,"Forecast درآمد","درآمد پیش‌بینی‌شده:",text="0")
        if not ok: return
        ok,msg=self.project_accounting.snapshot(pid,fc,fr,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"Snapshot",msg)

    def contracts_page(self, layout):
        stats=self.contracts.summary()
        cards=QHBoxLayout()
        for label,value in [("کل قراردادها",stats["total"]),("فعال",stats["active"]),("در انتظار تأیید",stats["pending"]),("سررسید تا ۳۰ روز",stats["expiring"]),("منقضی",stats["overdue"])]:
            frame=QFrame(); frame.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:8px;")
            box=QVBoxLayout(frame); title=QLabel(label); title.setStyleSheet("color:#73809b;")
            val=QLabel(str(value)); val.setStyleSheet("font-size:19px;font-weight:900;color:#273451;")
            box.addWidget(title); box.addWidget(val); cards.addWidget(frame)
        layout.addLayout(cards)
        if self.can("contracts.manage"):
            form=QFrame(); form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:10px;")
            grid=QGridLayout(form)
            self.ct_no=QLineEdit(); self.ct_no.setPlaceholderText("شماره قرارداد")
            self.ct_title=QLineEdit(); self.ct_title.setPlaceholderText("عنوان قرارداد")
            self.ct_party=QLineEdit(); self.ct_party.setPlaceholderText("طرف قرارداد")
            self.ct_type=QComboBox()
            for t in ["Commercial","Employment","Service","Lease","Purchase","Other"]: self.ct_type.addItem(t,t)
            self.ct_start=QLineEdit(datetime.now().strftime("%Y-%m-%d")); self.ct_end=QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.ct_amount=QLineEdit("0"); self.ct_owner=QLineEdit(); self.ct_owner.setPlaceholderText("مسئول قرارداد")
            self.ct_notes=QLineEdit(); self.ct_notes.setPlaceholderText("توضیحات")
            fields=[("شماره",self.ct_no),("عنوان",self.ct_title),("طرف قرارداد",self.ct_party),("نوع",self.ct_type),("شروع YYYY-MM-DD",self.ct_start),("پایان YYYY-MM-DD",self.ct_end),("مبلغ (ریال)",self.ct_amount),("مسئول",self.ct_owner)]
            for i,(lab,w) in enumerate(fields): grid.addWidget(QLabel(lab),0,i); grid.addWidget(w,1,i)
            grid.addWidget(self.ct_notes,2,0,1,6)
            save=QPushButton("ثبت قرارداد برای تأیید"); save.clicked.connect(self.create_contract_ui); grid.addWidget(save,2,6,1,2)
            layout.addWidget(form)
        search=QHBoxLayout(); self.ct_search=QLineEdit(); self.ct_search.setPlaceholderText("جستجوی شماره، عنوان یا طرف قرارداد")
        btn=QPushButton("جستجو / تازه‌سازی"); btn.clicked.connect(self.refresh_contracts_ui); search.addWidget(self.ct_search); search.addWidget(btn); layout.addLayout(search)
        self.ct_table=QTableWidget(); self.ct_table.setColumnCount(9)
        self.ct_table.setHorizontalHeaderLabels(["شناسه","شماره","عنوان","طرف قرارداد","نوع","شروع","پایان","مبلغ (ریال)","وضعیت"])
        layout.addWidget(self.ct_table,1)
        actions=QHBoxLayout()
        if self.can("contracts.approve"):
            approve=QPushButton("تأیید قرارداد انتخاب‌شده"); approve.clicked.connect(lambda:self.decide_contract_ui("Active")); actions.addWidget(approve)
            reject=QPushButton("رد قرارداد"); reject.setProperty("secondary",True); reject.clicked.connect(lambda:self.decide_contract_ui("Rejected")); actions.addWidget(reject)
        if self.can("contracts.manage"):
            add_ob=QPushButton("ثبت تعهد مالی برای قرارداد"); add_ob.clicked.connect(self.add_contract_obligation_ui); actions.addWidget(add_ob)
            attach=QPushButton("ثبت پیوست قرارداد"); attach.setProperty("secondary",True); attach.clicked.connect(self.add_contract_attachment_ui); actions.addWidget(attach)
        layout.addLayout(actions)
        self.ct_ob_table=QTableWidget(); self.ct_ob_table.setColumnCount(6)
        self.ct_ob_table.setHorizontalHeaderLabels(["شناسه","قرارداد","عنوان تعهد","سررسید","مبلغ","وضعیت"])
        layout.addWidget(QLabel("تعهدات مالی قراردادها")); layout.addWidget(self.ct_ob_table)
        self.refresh_contracts_ui()

    def _selected_contract_id(self):
        row=self.ct_table.currentRow()
        return self._ct_ids[row] if 0 <= row < len(self._ct_ids) else None

    def refresh_contracts_ui(self):
        rows=self.contracts.contracts(self.ct_search.text() if hasattr(self,"ct_search") else "")
        self._ct_ids=[x.id for x in rows]; self._ct_titles={x.id:x.title for x in rows}
        self.ct_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            vals=[x.id,x.contract_no,x.title,x.party_name,x.contract_type,x.start_date.strftime("%Y-%m-%d"),x.end_date.strftime("%Y-%m-%d"),f"{x.amount:,}",x.status]
            for c,v in enumerate(vals): self.ct_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.ct_table.resizeColumnsToContents()
        obs=self.contracts.obligations(); self.ct_ob_table.setRowCount(len(obs))
        for r,o in enumerate(obs):
            vals=[o.id,self._ct_titles.get(o.contract_id,str(o.contract_id)),o.title,o.due_date.strftime("%Y-%m-%d"),f"{o.amount:,}",o.status]
            for c,v in enumerate(vals): self.ct_ob_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.ct_ob_table.resizeColumnsToContents()

    def create_contract_ui(self):
        ok,msg=self.contracts.create(self.ct_no.text(),self.ct_title.text(),self.ct_type.currentData(),self.ct_party.text(),self.ct_start.text(),self.ct_end.text(),self.ct_amount.text(),"IRR",self.ct_owner.text(),self.ct_notes.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"قرارداد",msg)
        if ok: self.refresh_contracts_ui()

    def decide_contract_ui(self,decision):
        cid=self._selected_contract_id()
        if not cid: return QMessageBox.warning(self,"قرارداد","ابتدا یک قرارداد انتخاب کنید.")
        ok,msg=self.contracts.decide(cid,decision,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"قرارداد",msg); self.refresh_contracts_ui()

    def add_contract_obligation_ui(self):
        cid=self._selected_contract_id()
        if not cid: return QMessageBox.warning(self,"تعهد مالی","ابتدا یک قرارداد انتخاب کنید.")
        title,ok=QInputDialog.getText(self,"تعهد مالی","عنوان تعهد:")
        if not ok or not title.strip(): return
        due,ok=QInputDialog.getText(self,"تعهد مالی","سررسید YYYY-MM-DD:")
        if not ok: return
        amount,ok=QInputDialog.getText(self,"تعهد مالی","مبلغ به ریال:")
        if not ok: return
        success,msg=self.contracts.add_obligation(cid,title,due,amount)
        (QMessageBox.information if success else QMessageBox.warning)(self,"تعهد مالی",msg); self.refresh_contracts_ui()

    def add_contract_attachment_ui(self):
        cid=self._selected_contract_id()
        if not cid: return QMessageBox.warning(self,"پیوست","ابتدا یک قرارداد انتخاب کنید.")
        file_path,_=QFileDialog.getOpenFileName(self,"انتخاب فایل قرارداد")
        if not file_path: return
        import os
        ok,msg=self.contracts.add_attachment(cid,os.path.basename(file_path),file_path)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"پیوست",msg)

    def maintenance_page(self, layout):
        stats = self.maintenance.summary()
        cards = QHBoxLayout()
        for label, value in [("کل درخواست‌ها", stats["total_orders"]),
                             ("در انتظار اقدام", stats["open_orders"]),
                             ("سرویس‌های سررسیدشده", stats["due_plans"]),
                             ("هزینه ثبت‌شده (ریال)", f'{stats["total_cost"]:,}')]:
            card = QFrame()
            card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:8px;")
            box = QVBoxLayout(card)
            name = QLabel(label); name.setStyleSheet("color:#73809b;")
            val = QLabel(str(value)); val.setStyleSheet("font-size:19px;font-weight:900;color:#273451;")
            box.addWidget(name); box.addWidget(val); cards.addWidget(card)
        layout.addLayout(cards)
        assets = self.maintenance.assets()
        if self.can("maintenance.manage"):
            form = QFrame()
            form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;")
            grid = QGridLayout(form)
            self.mt_asset = QComboBox()
            for aid, code, name in assets:
                self.mt_asset.addItem(f"{code} - {name}", aid)
            self.mt_title = QLineEdit(); self.mt_title.setPlaceholderText("عنوان درخواست / برنامه سرویس")
            self.mt_desc = QLineEdit(); self.mt_desc.setPlaceholderText("شرح خرابی یا اقدامات موردنیاز")
            self.mt_priority = QComboBox()
            for label, value in [("کم","Low"),("متوسط","Medium"),("زیاد","High"),("بحرانی","Critical")]:
                self.mt_priority.addItem(label, value)
            self.mt_assignee = QLineEdit(); self.mt_assignee.setPlaceholderText("تکنسین / مسئول")
            self.mt_date = QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.mt_interval = QLineEdit("30"); self.mt_interval.setPlaceholderText("فاصله سرویس (روز)")
            fields = [("دارایی",self.mt_asset),("عنوان",self.mt_title),("شرح",self.mt_desc),
                      ("اولویت",self.mt_priority),("مسئول",self.mt_assignee),("تاریخ برنامه‌ریزی",self.mt_date),
                      ("فاصله سرویس (روز)",self.mt_interval)]
            for i,(label,widget) in enumerate(fields):
                grid.addWidget(QLabel(label),i//4*2,i%4)
                grid.addWidget(widget,i//4*2+1,i%4)
            create_order = QPushButton("ثبت درخواست تعمیر")
            create_order.clicked.connect(self.create_maintenance_order)
            create_plan = QPushButton("ثبت برنامه سرویس دوره‌ای")
            create_plan.setProperty("secondary",True)
            create_plan.clicked.connect(self.create_maintenance_plan)
            grid.addWidget(create_order,4,0,1,2); grid.addWidget(create_plan,4,2,1,2)
            layout.addWidget(form)
        self.mt_table = QTableWidget()
        self.mt_table.setColumnCount(8)
        self.mt_table.setHorizontalHeaderLabels(["شناسه","شماره درخواست","دارایی","عنوان","اولویت","وضعیت","مسئول","هزینه کل"])
        self.mt_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.mt_table.setAlternatingRowColors(True)
        layout.addWidget(self.mt_table,1)
        if self.can("maintenance.manage"):
            actions = QHBoxLayout()
            self.mt_labor = QLineEdit("0"); self.mt_labor.setPlaceholderText("هزینه نیروی انسانی (ریال)")
            complete = QPushButton("تکمیل درخواست انتخاب‌شده")
            complete.clicked.connect(self.complete_maintenance_order)
            refresh = QPushButton("به‌روزرسانی")
            refresh.setProperty("secondary",True)
            refresh.clicked.connect(self.refresh_maintenance_table)
            actions.addWidget(self.mt_labor); actions.addWidget(complete); actions.addWidget(refresh)
            layout.addLayout(actions)

        if self.can("maintenance.manage"):
            eam = QFrame()
            eam.setStyleSheet("background:#fbfcff;border:1px solid #dfe5f2;border-radius:14px;")
            eg = QGridLayout(eam)
            self.eam_asset = QComboBox()
            for aid, code, name in assets:
                self.eam_asset.addItem(f"{code} - {name}", aid)
            self.eam_meter_type = QComboBox()
            self.eam_meter_type.addItem("ساعت کارکرد", "hours")
            self.eam_meter_type.addItem("شمارنده چرخه", "cycles")
            self.eam_meter_value = QLineEdit("0")
            self.eam_meter_date = QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.eam_reason = QLineEdit(); self.eam_reason.setPlaceholderText("علت توقف / هزینه / توضیحات")
            self.eam_amount = QLineEdit("0"); self.eam_amount.setPlaceholderText("مبلغ هزینه (ریال)")
            self.eam_cost_type = QComboBox()
            for x in ["Labor", "Parts", "ExternalService", "Energy", "Other"]: self.eam_cost_type.addItem(x, x)
            self.eam_start = QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.eam_end = QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            meter_btn = QPushButton("ثبت قرائت کنتور")
            meter_btn.clicked.connect(self.record_eam_meter)
            down_btn = QPushButton("ثبت توقف")
            down_btn.setProperty("secondary", True)
            down_btn.clicked.connect(self.record_eam_downtime)
            cost_btn = QPushButton("ثبت هزینه دارایی")
            cost_btn.clicked.connect(self.record_eam_cost)
            kpi_btn = QPushButton("نمایش KPI و TCO")
            kpi_btn.setProperty("secondary", True)
            kpi_btn.clicked.connect(self.show_eam_kpis)
            fields=[("دارایی",self.eam_asset),("نوع کنتور",self.eam_meter_type),("قرائت",self.eam_meter_value),("تاریخ قرائت",self.eam_meter_date),
                    ("نوع هزینه",self.eam_cost_type),("مبلغ",self.eam_amount),("شروع توقف",self.eam_start),("پایان توقف",self.eam_end),("شرح",self.eam_reason)]
            for i,(label,w) in enumerate(fields):
                eg.addWidget(QLabel(label), (i//5)*2, i%5); eg.addWidget(w, (i//5)*2+1, i%5)
            eg.addWidget(meter_btn,4,0); eg.addWidget(down_btn,4,1); eg.addWidget(cost_btn,4,2); eg.addWidget(kpi_btn,4,3,1,2)
            layout.addWidget(eam)
        self.refresh_maintenance_table()

    def refresh_maintenance_table(self):
        orders = self.maintenance.work_orders()
        self._mt_ids = [o.id for o in orders]
        asset_map = {aid: f"{code} - {name}" for aid,code,name in self.maintenance.assets()}
        self.mt_table.setRowCount(len(orders))
        for r,o in enumerate(orders):
            total = int(o.labor_cost or 0) + int(o.parts_cost or 0)
            values = [o.id,o.order_no,asset_map.get(o.asset_id,str(o.asset_id)),o.title,
                      o.priority,o.status,o.assigned_to,f"{total:,}"]
            for c,v in enumerate(values):
                self.mt_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.mt_table.resizeColumnsToContents()

    def _selected_mt_id(self):
        row = self.mt_table.currentRow()
        return self._mt_ids[row] if 0 <= row < len(getattr(self,"_mt_ids",[])) else None

    def create_maintenance_order(self):
        if self.mt_asset.count() == 0:
            return QMessageBox.warning(self,"تعمیرات","ابتدا یک دارایی فعال ثبت کنید.")
        ok,msg = self.maintenance.create_work_order(self.mt_asset.currentData(),self.mt_title.text(),
            self.mt_desc.text(),self.mt_priority.currentData(),self.mt_assignee.text(),self.mt_date.text(),
            self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"درخواست تعمیر",msg)
        self.refresh_maintenance_table()

    def create_maintenance_plan(self):
        if self.mt_asset.count() == 0:
            return QMessageBox.warning(self,"سرویس دوره‌ای","ابتدا یک دارایی فعال ثبت کنید.")
        ok,msg = self.maintenance.create_plan(self.mt_asset.currentData(),self.mt_title.text(),
            self.mt_interval.text(),self.mt_date.text(),self.mt_assignee.text(),
            self.session.get("username","system"),self.mt_desc.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"برنامه سرویس",msg)

    def complete_maintenance_order(self):
        order_id = self._selected_mt_id()
        if not order_id:
            return QMessageBox.warning(self,"تعمیرات","ابتدا یک درخواست انتخاب کنید.")
        ok,msg = self.maintenance.complete_work_order(order_id,self.mt_labor.text(),
            self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"تکمیل تعمیر",msg)
        self.refresh_maintenance_table()

    def record_eam_meter(self):
        if self.eam_asset.count() == 0:
            return QMessageBox.warning(self, "EAM", "ابتدا یک دارایی فعال ثبت کنید.")
        ok,msg=self.maintenance.record_meter(self.eam_asset.currentData(), self.eam_meter_type.currentData(),
            self.eam_meter_value.text(), self.eam_meter_date.text(), self.session.get("username","system"), self.eam_reason.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"کنتور دارایی",msg)

    def record_eam_downtime(self):
        if self.eam_asset.count() == 0:
            return QMessageBox.warning(self, "EAM", "ابتدا یک دارایی فعال ثبت کنید.")
        order_id=self._selected_mt_id()
        ok,msg=self.maintenance.add_downtime(self.eam_asset.currentData(), order_id, self.eam_start.text(), self.eam_end.text(),
            self.eam_reason.text(), self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"توقف دارایی",msg)

    def record_eam_cost(self):
        if self.eam_asset.count() == 0:
            return QMessageBox.warning(self, "EAM", "ابتدا یک دارایی فعال ثبت کنید.")
        order_id=self._selected_mt_id()
        ok,msg=self.maintenance.add_asset_cost(self.eam_asset.currentData(), order_id, self.eam_cost_type.currentData(),
            self.eam_amount.text(), "", self.eam_reason.text(), self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"هزینه دارایی",msg)
        if ok: self.refresh_maintenance_table()

    def show_eam_kpis(self):
        k=self.maintenance.reliability_kpis()
        text=(f"دارایی‌های فعال: {k['active_assets']}\n"
              f"کل Work Order: {k['work_orders']}\n"
              f"تکمیل‌شده: {k['completed_orders']}\n"
              f"توقف ثبت‌شده: {k['downtime_hours']} ساعت\n"
              f"MTTR تقریبی: {k['mttr']} ساعت\n"
              f"هزینه نگهداری: {k['maintenance_cost']:,} ریال")
        if self.eam_asset.count():
            t=self.maintenance.asset_tco(self.eam_asset.currentData())
            if t:
                text += (f"\n\nTCO دارایی انتخابی ({t['asset_code']}): {t['tco']:,} ریال"
                         f"\nهزینه نگهداری دارایی: {t['maintenance_cost']:,} ریال"
                         f"\nتوقف دارایی: {t['downtime_hours']} ساعت")
        QMessageBox.information(self,"EAM KPI / Asset TCO",text)

    def fixed_assets_page(self, layout):
        title = QLabel("مدیریت دارایی‌های ثابت")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#202942;")
        layout.addWidget(title)
        if self.can("assets.manage"):
            form = QFrame()
            form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
            grid = QGridLayout(form)
            self.fa_code = QLineEdit(); self.fa_code.setPlaceholderText("کد دارایی")
            self.fa_name = QLineEdit(); self.fa_name.setPlaceholderText("نام دارایی")
            self.fa_category = QLineEdit("تجهیزات")
            self.fa_date = QLineEdit(datetime.now().strftime("%Y-%m-%d"))
            self.fa_cost = QLineEdit(); self.fa_cost.setPlaceholderText("بهای تمام‌شده (ریال)")
            self.fa_salvage = QLineEdit("0")
            self.fa_life = QLineEdit("60")
            self.fa_method = QComboBox()
            self.fa_method.addItem("خط مستقیم", "StraightLine")
            self.fa_method.addItem("مانده نزولی مضاعف", "DecliningBalance")
            self.fa_department = QLineEdit("عمومی")
            self.fa_location = QLineEdit(); self.fa_location.setPlaceholderText("محل استقرار")
            fields = [("کد", self.fa_code), ("نام", self.fa_name), ("دسته", self.fa_category),
                      ("تاریخ تحصیل YYYY-MM-DD", self.fa_date), ("بهای تمام‌شده", self.fa_cost),
                      ("ارزش اسقاط", self.fa_salvage), ("عمر مفید (ماه)", self.fa_life),
                      ("روش استهلاک", self.fa_method), ("واحد", self.fa_department), ("مکان", self.fa_location)]
            for i, (label, widget) in enumerate(fields):
                grid.addWidget(QLabel(label), (i // 4) * 2, i % 4)
                grid.addWidget(widget, (i // 4) * 2 + 1, i % 4)
            save = QPushButton("ثبت دارایی")
            save.clicked.connect(self.save_fixed_asset)
            grid.addWidget(save, 6, 0, 1, 4)
            layout.addWidget(form)
        actions = QHBoxLayout()
        self.fa_period = QLineEdit(datetime.now().strftime("%Y-%m"))
        self.fa_period.setMaximumWidth(130)
        post = QPushButton("ثبت استهلاک ماهانه")
        post.setProperty("secondary", True)
        post.clicked.connect(self.post_asset_depreciation)
        refresh = QPushButton("به‌روزرسانی")
        refresh.setProperty("secondary", True)
        refresh.clicked.connect(self.refresh_fixed_assets)
        actions.addWidget(QLabel("دوره استهلاک YYYY-MM"))
        actions.addWidget(self.fa_period); actions.addWidget(post); actions.addWidget(refresh)
        layout.addLayout(actions)
        self.fa_table = QTableWidget()
        self.fa_table.setColumnCount(9)
        self.fa_table.setHorizontalHeaderLabels(["کد", "نام", "دسته", "بهای تمام‌شده", "استهلاک انباشته",
                                                 "ارزش دفتری", "واحد", "مکان", "وضعیت"])
        self.fa_table.setAlternatingRowColors(True)
        self.fa_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.fa_table, 1)
        if self.can("assets.manage"):
            transfer = QHBoxLayout()
            self.fa_new_department = QLineEdit(); self.fa_new_department.setPlaceholderText("واحد جدید")
            self.fa_new_location = QLineEdit(); self.fa_new_location.setPlaceholderText("مکان جدید")
            move = QPushButton("انتقال دارایی انتخاب‌شده")
            move.clicked.connect(self.transfer_selected_asset)
            dispose = QPushButton("اسقاط دارایی انتخاب‌شده")
            dispose.setProperty("secondary", True)
            dispose.clicked.connect(self.dispose_selected_asset)
            transfer.addWidget(self.fa_new_department); transfer.addWidget(self.fa_new_location)
            transfer.addWidget(move); transfer.addWidget(dispose)
            layout.addLayout(transfer)
        self.refresh_fixed_assets()

    def save_fixed_asset(self):
        ok, msg = self.fixed_assets.create_asset(
            self.fa_code.text(), self.fa_name.text(), self.fa_category.text(), self.fa_date.text(),
            self.fa_cost.text().replace(",", ""), self.fa_salvage.text().replace(",", ""),
            self.fa_life.text(), self.fa_method.currentData(), self.fa_department.text(),
            self.fa_location.text(), self.session.get("username", "system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self, "دارایی ثابت", msg)
        if ok: self.refresh_fixed_assets()

    def refresh_fixed_assets(self):
        rows = self.fixed_assets.list_assets()
        self._fa_ids = [a.id for a, _, _ in rows]
        self.fa_table.setRowCount(len(rows))
        for r, (a, acc, book) in enumerate(rows):
            values = [a.asset_code, a.name, a.category, f"{a.acquisition_cost:,}", f"{acc:,}",
                      f"{book:,}", a.department, a.location, a.status]
            for c, value in enumerate(values):
                self.fa_table.setItem(r, c, QTableWidgetItem(str(value)))
        self.fa_table.resizeColumnsToContents()

    def _selected_fa_id(self):
        row = self.fa_table.currentRow()
        return self._fa_ids[row] if 0 <= row < len(getattr(self, "_fa_ids", [])) else None

    def post_asset_depreciation(self):
        ok, msg = self.fixed_assets.post_monthly_depreciation(
            self.fa_period.text().strip(), self.session.get("username", "system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self, "استهلاک دارایی", msg)
        self.refresh_fixed_assets()

    def transfer_selected_asset(self):
        asset_id = self._selected_fa_id()
        if not asset_id:
            return QMessageBox.warning(self, "انتقال", "ابتدا یک دارایی انتخاب کنید.")
        ok, msg = self.fixed_assets.transfer_asset(asset_id, self.fa_new_department.text(),
            self.fa_new_location.text(), self.session.get("username", "system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self, "انتقال دارایی", msg)
        self.refresh_fixed_assets()

    def dispose_selected_asset(self):
        asset_id = self._selected_fa_id()
        if not asset_id:
            return QMessageBox.warning(self, "اسقاط", "ابتدا یک دارایی انتخاب کنید.")
        answer = QMessageBox.question(self, "تأیید اسقاط", "وضعیت دارایی به «اسقاط‌شده» تغییر کند؟")
        if answer != QMessageBox.Yes:
            return
        ok, msg = self.fixed_assets.change_status(asset_id, "Disposed", self.session.get("username", "system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self, "اسقاط دارایی", msg)
        self.refresh_fixed_assets()


    def financial_planning_page(self, layout):
        tabs=QTabWidget()
        layout.addWidget(tabs)

        plans_tab=QWidget(); pv=QVBoxLayout(plans_tab)
        form=QGroupBox("ایجاد برنامه مالی") ; grid=QGridLayout(form)
        name=QLineEdit(); name.setPlaceholderText("مثلاً برنامه مالی ۱۴۰۶")
        year=QLineEdit("1406"); scenario=QComboBox(); scenario.addItems(["Base","Optimistic","Conservative"])
        notes=QLineEdit(); notes.setPlaceholderText("توضیحات")
        create=QPushButton("ایجاد برنامه")
        grid.addWidget(QLabel("عنوان"),0,0); grid.addWidget(name,0,1); grid.addWidget(QLabel("سال"),0,2); grid.addWidget(year,0,3)
        grid.addWidget(QLabel("سناریو"),1,0); grid.addWidget(scenario,1,1); grid.addWidget(QLabel("توضیحات"),1,2); grid.addWidget(notes,1,3); grid.addWidget(create,0,4,2,1)
        pv.addWidget(form)
        plan_table=QTableWidget(); plan_table.setColumnCount(7); plan_table.setHorizontalHeaderLabels(["ID","عنوان","سال","سناریو","نسخه","وضعیت","یادداشت"])
        plan_table.setSelectionBehavior(QTableWidget.SelectRows); plan_table.setAlternatingRowColors(True); pv.addWidget(plan_table,1)
        actions=QHBoxLayout(); refresh=QPushButton("به‌روزرسانی"); approve=QPushButton("تأیید برنامه"); review=QPushButton("ارسال برای بررسی"); clone=QPushButton("کپی به سناریو"); actions.addWidget(refresh); actions.addWidget(review); actions.addWidget(approve); actions.addWidget(clone); actions.addStretch(); pv.addLayout(actions)
        tabs.addTab(plans_tab,"📊 برنامه‌ها")

        lines_tab=QWidget(); lv=QVBoxLayout(lines_tab)
        line_form=QGroupBox("ثبت ردیف ماهانه") ; lg=QGridLayout(line_form)
        month=QComboBox(); month.addItems(["فروردین","اردیبهشت","خرداد","تیر","مرداد","شهریور","مهر","آبان","آذر","دی","بهمن","اسفند"])
        dept=QLineEdit("عمومی"); cat=QLineEdit("عمومی"); rev=QLineEdit("0"); exp=QLineEdit("0"); cap=QLineEdit("0"); line_notes=QLineEdit()
        add=QPushButton("ثبت ردیف")
        labels=[("ماه",month),("واحد",dept),("سرفصل",cat),("درآمد",rev),("هزینه",exp),("CAPEX",cap),("یادداشت",line_notes)]
        for i,(lab,w) in enumerate(labels): lg.addWidget(QLabel(lab),i//4,(i%4)*2); lg.addWidget(w,i//4,(i%4)*2+1)
        lg.addWidget(add,2,6); lv.addWidget(line_form)
        line_table=QTableWidget(); line_table.setColumnCount(8); line_table.setHorizontalHeaderLabels(["ماه","واحد","سرفصل","درآمد","هزینه","CAPEX","خالص","یادداشت"]); line_table.setAlternatingRowColors(True); lv.addWidget(line_table,1)
        tabs.addTab(lines_tab,"🧮 جزئیات برنامه")

        forecast_tab=QWidget(); fv=QVBoxLayout(forecast_tab)
        metrics=QGridLayout(); fv.addLayout(metrics)
        forecast_table=QTableWidget(); forecast_table.setColumnCount(6); forecast_table.setHorizontalHeaderLabels(["ماه","درآمد پیش‌بینی","هزینه پیش‌بینی","CAPEX","خالص","وضعیت"]); forecast_table.setAlternatingRowColors(True); fv.addWidget(forecast_table,1)
        f_actions=QHBoxLayout(); forecast_refresh=QPushButton("محاسبه Rolling Forecast"); snapshot=QPushButton("ذخیره Snapshot"); f_actions.addWidget(forecast_refresh); f_actions.addWidget(snapshot); f_actions.addStretch(); fv.addLayout(f_actions)
        tabs.addTab(forecast_tab,"🔮 Rolling Forecast")

        self._fp_ids=[]
        def selected_plan_id():
            r=plan_table.currentRow(); return self._fp_ids[r] if 0<=r<len(self._fp_ids) else None
        def refresh_plans():
            rows=self.financial_planning.plans(year.text())
            self._fp_ids=[x.id for x in rows]; plan_table.setRowCount(len(rows))
            for r,p in enumerate(rows):
                vals=[p.id,p.name,p.fiscal_year,p.scenario,p.version,p.status,p.notes]
                for c,v in enumerate(vals): plan_table.setItem(r,c,QTableWidgetItem(str(v)))
            plan_table.resizeColumnsToContents()
            if rows and plan_table.currentRow()<0: plan_table.selectRow(0)
            refresh_lines(); refresh_forecast()
        def refresh_lines():
            pid=selected_plan_id()
            if not pid: line_table.setRowCount(0); return
            rows=self.financial_planning.lines(pid); line_table.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x.period_month,x.department,x.category,f"{x.revenue_amount:,}",f"{x.expense_amount:,}",f"{x.capex_amount:,}",f"{x.revenue_amount-x.expense_amount-x.capex_amount:,}",x.notes]
                for c,v in enumerate(vals): line_table.setItem(r,c,QTableWidgetItem(str(v)))
            line_table.resizeColumnsToContents()
        def refresh_forecast():
            pid=selected_plan_id()
            while metrics.count():
                item=metrics.takeAt(0)
                if item.widget(): item.widget().deleteLater()
            if not pid: forecast_table.setRowCount(0); return
            dash=self.financial_planning.dashboard(pid); rows=self.financial_planning.rolling_forecast(pid)
            if dash:
                for i,(title,val) in enumerate([("درآمد برنامه",dash['revenue']),("هزینه",dash['expense']),("CAPEX",dash['capex']),("خالص",dash['net'])]): metrics.addWidget(MetricCard(title,f"{val:,} ریال","◈"),0,i)
            forecast_table.setRowCount(len(rows))
            for r,(m,rvv,ee,cc,net) in enumerate(rows):
                vals=[m,f"{rvv:,}",f"{ee:,}",f"{cc:,}",f"{net:,}","Actual + Plan" if rvv or ee else "Plan"]
                for c,v in enumerate(vals): forecast_table.setItem(r,c,QTableWidgetItem(str(v)))
            forecast_table.resizeColumnsToContents()
        def create_plan():
            if not self.can("budget.manage"): QMessageBox.warning(self,"دسترسی","مجوز مدیریت بودجه ندارید."); return
            ok,msg=self.financial_planning.create_plan(name.text(),year.text(),scenario.currentText(),self.session.get('username','system'),notes.text()); (QMessageBox.information if ok else QMessageBox.warning)(self,"برنامه مالی",msg); refresh_plans()
        def add_line():
            if not self.can("budget.manage"): QMessageBox.warning(self,"دسترسی","مجوز مدیریت بودجه ندارید."); return
            pid=selected_plan_id()
            if not pid: QMessageBox.warning(self,"برنامه","ابتدا یک برنامه را انتخاب کنید."); return
            ok,msg=self.financial_planning.add_line(pid,month.currentIndex()+1,dept.text(),cat.text(),rev.text(),exp.text(),cap.text(),self.session.get('username','system'),line_notes.text()); (QMessageBox.information if ok else QMessageBox.warning)(self,"ردیف برنامه",msg); refresh_lines(); refresh_forecast()
        def change_status(status):
            if not self.can("budget.manage"): QMessageBox.warning(self,"دسترسی","مجوز مدیریت بودجه ندارید."); return
            pid=selected_plan_id()
            if not pid: return
            ok,msg=self.financial_planning.set_status(pid,status,self.session.get('username','system')); (QMessageBox.information if ok else QMessageBox.warning)(self,"برنامه مالی",msg); refresh_plans()
        def clone_plan():
            pid=selected_plan_id()
            if not pid: return QMessageBox.warning(self,"سناریو","ابتدا برنامه را انتخاب کنید.")
            choices=[x for x in self.financial_planning.SCENARIOS if x!=scenario.currentText()]
            choice,ok=QInputDialog.getItem(self,"کپی سناریو","سناریوی مقصد:",choices,0,False)
            if ok:
                good,msg=self.financial_planning.clone_scenario(pid,choice,self.session.get('username','system')); (QMessageBox.information if good else QMessageBox.warning)(self,"سناریو",msg); refresh_plans()
        def save_snapshot():
            pid=selected_plan_id()
            if not pid: return
            ok,msg=self.financial_planning.save_snapshot(pid,self.session.get('username','system')); (QMessageBox.information if ok else QMessageBox.warning)(self,"Forecast Snapshot",msg)
        create.clicked.connect(create_plan); add.clicked.connect(add_line); refresh.clicked.connect(refresh_plans); review.clicked.connect(lambda: change_status("In Review")); approve.clicked.connect(lambda: change_status("Approved")); clone.clicked.connect(clone_plan); plan_table.itemSelectionChanged.connect(lambda: (refresh_lines(),refresh_forecast())); forecast_refresh.clicked.connect(refresh_forecast); snapshot.clicked.connect(save_snapshot)
        refresh_plans()

    def budget_page(self, layout):
        intro = QLabel("برنامه‌ریزی بودجه سالانه و ماهانه، کنترل هزینه‌های ثبت‌شده و تحلیل انحراف از بودجه")
        intro.setWordWrap(True); layout.addWidget(intro)
        if self.can("budget.manage"):
            form = QFrame(); form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:16px;")
            grid = QGridLayout(form); grid.setContentsMargins(16,16,16,16)
            self.budget_name = QLineEdit(); self.budget_name.setPlaceholderText("عنوان بودجه")
            self.budget_year = QLineEdit("1405"); self.budget_year.setPlaceholderText("سال شمسی")
            self.budget_period = QComboBox(); self.budget_period.addItem("ماهانه", "Monthly"); self.budget_period.addItem("سالانه", "Annual")
            self.budget_month = QComboBox()
            for i, label in enumerate(["فروردین","اردیبهشت","خرداد","تیر","مرداد","شهریور","مهر","آبان","آذر","دی","بهمن","اسفند"],1): self.budget_month.addItem(label, i)
            self.budget_department = QLineEdit("عمومی"); self.budget_category = QLineEdit("هزینه‌های عملیاتی")
            self.budget_amount = QLineEdit(); self.budget_amount.setPlaceholderText("مبلغ به ریال")
            self.budget_notes = QLineEdit(); self.budget_notes.setPlaceholderText("توضیحات (اختیاری)")
            grid.addWidget(QLabel("عنوان"),0,0); grid.addWidget(self.budget_name,0,1)
            grid.addWidget(QLabel("سال شمسی"),0,2); grid.addWidget(self.budget_year,0,3)
            grid.addWidget(QLabel("دوره"),1,0); grid.addWidget(self.budget_period,1,1)
            grid.addWidget(QLabel("ماه"),1,2); grid.addWidget(self.budget_month,1,3)
            grid.addWidget(QLabel("واحد سازمانی"),2,0); grid.addWidget(self.budget_department,2,1)
            grid.addWidget(QLabel("سرفصل"),2,2); grid.addWidget(self.budget_category,2,3)
            grid.addWidget(QLabel("بودجه (ریال)"),3,0); grid.addWidget(self.budget_amount,3,1)
            grid.addWidget(self.budget_notes,3,2,1,2)
            save = QPushButton("ثبت بودجه")
            save.clicked.connect(self.save_budget); grid.addWidget(save,4,0,1,4)
            self.budget_period.currentIndexChanged.connect(lambda *_: self.budget_month.setEnabled(self.budget_period.currentData()=="Monthly"))
            layout.addWidget(form)
        actions = QHBoxLayout()
        refresh = QPushButton("به‌روزرسانی گزارش"); refresh.setProperty("secondary", True); refresh.clicked.connect(self.refresh_budgets)
        delete = QPushButton("حذف بودجه انتخاب‌شده"); delete.setProperty("secondary", True); delete.clicked.connect(self.remove_selected_budget)
        actions.addWidget(refresh)
        if self.can("budget.manage"): actions.addWidget(delete)
        actions.addStretch(); layout.addLayout(actions)
        self.budget_summary = QGridLayout(); layout.addLayout(self.budget_summary)
        self.budget_table = QTableWidget(); self.budget_table.setColumnCount(8)
        self.budget_table.setHorizontalHeaderLabels(["عنوان","سال","دوره","واحد","سرفصل","بودجه","هزینه واقعی","انحراف"])
        self.budget_table.setAlternatingRowColors(True); self.budget_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.budget_table,1)
        self.refresh_budgets()

    def save_budget(self):
        ok, msg = self.budgets.add_budget(self.budget_name.text(), self.budget_year.text(),
            self.budget_period.currentData(), self.budget_month.currentData(), self.budget_department.text(),
            self.budget_category.text(), self.budget_amount.text().replace(',',''), self.session.get('username','system'), self.budget_notes.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self, "بودجه‌بندی", msg)
        if ok:
            self.budget_name.clear(); self.budget_amount.clear(); self.budget_notes.clear(); self.refresh_budgets()

    def refresh_budgets(self):
        rows = self.budgets.list_with_actuals()
        self._budget_ids = [b.id for b, *_ in rows]
        self.budget_table.setRowCount(len(rows))
        total_plan = total_actual = 0
        for r, (b, actual, variance, ratio) in enumerate(rows):
            period = "سالانه" if b.period_type == "Annual" else f"ماه {b.period_month}"
            values = [b.name, str(b.fiscal_year), period, b.department, b.category,
                      f"{b.planned_amount:,}", f"{actual:,}", f"{variance:,}"]
            for c, value in enumerate(values): self.budget_table.setItem(r,c,QTableWidgetItem(value))
            total_plan += b.planned_amount; total_actual += actual
        self.budget_table.resizeColumnsToContents()
        while self.budget_summary.count():
            item=self.budget_summary.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        for i,(title,val) in enumerate([("مجموع بودجه",total_plan),("هزینه واقعی ثبت‌شده",total_actual),("مانده بودجه",total_plan-total_actual)]):
            self.budget_summary.addWidget(MetricCard(title, f"{val:,} ریال", "◈"),0,i)

    def remove_selected_budget(self):
        row = self.budget_table.currentRow()
        if row < 0 or row >= len(getattr(self,'_budget_ids',[])):
            QMessageBox.warning(self,"انتخاب بودجه","ابتدا یک ردیف را انتخاب کنید."); return
        if QMessageBox.question(self,"تأیید حذف","آیا از حذف بودجه انتخاب‌شده مطمئن هستید؟") != QMessageBox.Yes: return
        ok,msg=self.budgets.delete_budget(self._budget_ids[row],self.session.get('username','system'))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"بودجه‌بندی",msg); self.refresh_budgets()

    def enterprise_reporting_page(self, layout):
        can_manage=self.can("report.center.manage")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.5 #7c3aed,stop:1 #06b6d4);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        t=QLabel("📊 Enterprise Report Center"); t.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(t)
        d=QLabel("گزارش‌های مدیریتی، مالی، فروش، مطالبات، موجودی، CRM و سودآوری پروژه در یک مرکز واحد")
        d.setStyleSheet("color:#eaf7ff;font-weight:700;"); hl.addWidget(d); layout.addWidget(hero)
        bar=QHBoxLayout(); template=QComboBox(); days=QComboBox(); days.addItem("۷ روز",7); days.addItem("۳۰ روز",30); days.addItem("۹۰ روز",90); days.setCurrentIndex(1)
        fmt=QComboBox(); fmt.addItems(["CSV","PDF"]); run=QPushButton("اجرای گزارش"); schedule=QPushButton("زمان‌بندی"); scan=QPushButton("اجرای زمان‌بندی‌های سررسید"); schedule.setEnabled(can_manage); scan.setEnabled(can_manage); bar.addWidget(QLabel("گزارش:")); bar.addWidget(template,2); bar.addWidget(QLabel("بازه:")); bar.addWidget(days); bar.addWidget(fmt); bar.addWidget(run); bar.addWidget(schedule); layout.addLayout(bar)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        catalog=QWidget(); cl=QVBoxLayout(catalog); table=QTableWidget(); table.setColumnCount(4); table.setHorizontalHeaderLabels(["Code","نام","دسته","توضیح"]); table.setEditTriggers(QAbstractItemView.NoEditTriggers); cl.addWidget(table); tabs.addTab(catalog,"کاتالوگ گزارش‌ها")
        runs_tab=QWidget(); rl=QVBoxLayout(runs_tab); run_table=QTableWidget(); run_table.setColumnCount(8); run_table.setHorizontalHeaderLabels(["ID","Run No","Template","Days","Format","Status","Rows","File"]); run_table.setEditTriggers(QAbstractItemView.NoEditTriggers); rl.addWidget(run_table); tabs.addTab(runs_tab,"تاریخچه اجرا")
        sched_tab=QWidget(); sl=QVBoxLayout(sched_tab); sched_table=QTableWidget(); sched_table.setColumnCount(6); sched_table.setHorizontalHeaderLabels(["ID","Template","Minutes","Format","Next Run","Active"]); sched_table.setEditTriggers(QAbstractItemView.NoEditTriggers); sl.addWidget(sched_table); tabs.addTab(sched_tab,"زمان‌بندی‌ها")
        status=QLabel("آماده اجرای گزارش"); status.setStyleSheet("background:white;border-radius:12px;padding:12px;font-weight:800;color:#334155;"); layout.addWidget(status)
        def refresh():
            templates=self.enterprise_reporting.templates(); template.clear()
            for x in templates: template.addItem(f"{x.code} — {x.name}",x.code)
            table.setRowCount(len(templates))
            for i,x in enumerate(templates):
                for j,v in enumerate((x.code,x.name,x.category,x.description)): table.setItem(i,j,QTableWidgetItem(str(v)))
            runs=self.enterprise_reporting.runs(); run_table.setRowCount(len(runs))
            for i,r in enumerate(runs):
                for j,v in enumerate(r): run_table.setItem(i,j,QTableWidgetItem(str(v)))
            schedules=self.enterprise_reporting.schedules(); sched_table.setRowCount(len(schedules))
            for i,x in enumerate(schedules):
                vals=(x.id,x.template_id,x.frequency_minutes,x.output_format,x.next_run_at,x.active)
                for j,v in enumerate(vals): sched_table.setItem(i,j,QTableWidgetItem(str(v)))
        def execute():
            try:
                path,count=self.enterprise_reporting.run(template.currentData(),days.currentData(),fmt.currentText(),self.session.get("username", "system"))
                status.setText(f"گزارش آماده شد • {count} ردیف • {path}"); refresh()
            except Exception as e: QMessageBox.critical(self,"Report Error",str(e))
        def create_schedule():
            minutes,ok=QInputDialog.getInt(self,"زمان‌بندی گزارش","فاصله اجرا (دقیقه):",1440,1,525600,1)
            if not ok: return
            recipients,ok=QInputDialog.getText(self,"گیرندگان","ایمیل‌ها با کاما جدا شوند:")
            if not ok: return
            try:
                sid=self.enterprise_reporting.schedule(template.currentData(),minutes,fmt.currentText(),recipients,self.session.get("username", "system"))
                status.setText(f"زمان‌بندی #{sid} ایجاد شد"); refresh()
            except Exception as e: QMessageBox.critical(self,"Schedule Error",str(e))
        def scan_due():
            try:
                generated=self.enterprise_reporting.scan_due_schedules(self.session.get("username", "system"))
                status.setText(f"{len(generated)} زمان‌بندی سررسید اجرا شد"); refresh()
            except Exception as e: QMessageBox.critical(self,"Scheduler Error",str(e))
        run.clicked.connect(execute); schedule.clicked.connect(create_schedule); scan.clicked.connect(scan_due); refresh()

    def integration_hub_page(self, layout):
        actor=self.session.get("username","system")
        stats=self.integration_hub.dashboard()
        hero=QFrame(); hero.setStyleSheet("QFrame{background:#16233d;border-radius:18px;} QLabel{color:white;}")
        hv=QHBoxLayout(hero); title=QLabel("🔌  Enterprise Integration Hub"); title.setStyleSheet("font-size:22px;font-weight:900;"); hv.addWidget(title); hv.addStretch(); hv.addWidget(QLabel("API • Webhook • Jobs • Retry")); layout.addWidget(hero)
        grid=QGridLayout(); cards=[]
        for label,key in [("Endpoints","endpoints"),("Active","active"),("Jobs","jobs"),("Success Runs","success"),("Failed Runs","failed"),("Inbound Events","inbound")]:
            f=QFrame(); f.setStyleSheet("QFrame{background:white;border:1px solid #e8edf5;border-radius:14px;}"); v=QVBoxLayout(f); v.addWidget(QLabel(label)); val=QLabel(str(stats[key])); val.setStyleSheet("font-size:24px;font-weight:900;color:#5548d1;"); v.addWidget(val); cards.append((f,val))
        for i,(f,_) in enumerate(cards): grid.addWidget(f,0,i); 
        layout.addLayout(grid)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        epw=QWidget(); ev=QVBoxLayout(epw); eb=QHBoxLayout(); add=QPushButton("+ Endpoint"); refresh=QPushButton("Refresh"); toggle=QPushButton("فعال/غیرفعال"); eb.addWidget(add); eb.addWidget(toggle); eb.addWidget(refresh); eb.addStretch(); ev.addLayout(eb)
        et=QTableWidget(0,7); et.setHorizontalHeaderLabels(["ID","Name","Type","URL","Auth","Active","Timeout"]); et.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); ev.addWidget(et); tabs.addTab(epw,"Endpoints")
        jw=QWidget(); jv=QVBoxLayout(jw); jb=QHBoxLayout(); jadd=QPushButton("+ Job"); jrun=QPushButton("Run Selected"); jtoggle=QPushButton("فعال/غیرفعال"); jscan=QPushButton("Run Due Jobs"); jb.addWidget(jadd); jb.addWidget(jrun); jb.addWidget(jtoggle); jb.addWidget(jscan); jb.addStretch(); jv.addLayout(jb)
        jt=QTableWidget(0,8); jt.setHorizontalHeaderLabels(["ID","Name","Endpoint","Operation","Path","Schedule","Active","Next Run"]); jt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); jv.addWidget(jt); tabs.addTab(jw,"Jobs")
        rw=QWidget(); rv=QVBoxLayout(rw); rt=QTableWidget(0,8); rt.setHorizontalHeaderLabels(["ID","Job","Status","Attempt","HTTP","Duration ms","Triggered By","Finished"]); rt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); rv.addWidget(rt); tabs.addTab(rw,"Run History")
        ew=QWidget(); ewl=QVBoxLayout(ew); ewt=QTableWidget(0,6); ewt.setHorizontalHeaderLabels(["ID","Direction","Type","External ID","Status","Created"]); ewt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); ewl.addWidget(ewt); tabs.addTab(ew,"Events")
        epids=[]; jids=[]
        def refresh_all():
            st=self.integration_hub.dashboard()
            for i,key in enumerate(("endpoints","active","jobs","success","failed","inbound")): cards[i][1].setText(str(st[key]))
            eps=self.integration_hub.endpoints(); epids[:]=[x.id for x in eps]; et.setRowCount(len(eps))
            for r,x in enumerate(eps):
                vals=[x.id,x.name,x.system_type,x.base_url,x.auth_type,"Yes" if x.active else "No",x.timeout_seconds]
                for c,v in enumerate(vals): et.setItem(r,c,QTableWidgetItem(str(v)))
            jobs=self.integration_hub.jobs(); jids[:]=[x.id for x in jobs]; jt.setRowCount(len(jobs))
            for r,x in enumerate(jobs):
                vals=[x.id,x.name,x.endpoint_id,x.operation,x.path,x.schedule_minutes,"Yes" if x.active else "No",x.next_run_at or "-"]
                for c,v in enumerate(vals): jt.setItem(r,c,QTableWidgetItem(str(v)))
            runs=self.integration_hub.runs(); rt.setRowCount(len(runs))
            for r,x in enumerate(runs):
                vals=[x.id,x.job_id,x.status,x.attempt,x.http_status,x.duration_ms,x.triggered_by,x.finished_at or "-"]
                for c,v in enumerate(vals): rt.setItem(r,c,QTableWidgetItem(str(v)))
            events=self.integration_hub.events(); ewt.setRowCount(len(events))
            for r,x in enumerate(events):
                vals=[x.id,x.direction,x.event_type,x.external_id,x.status,x.created_at]
                for c,v in enumerate(vals): ewt.setItem(r,c,QTableWidgetItem(str(v)))
        def add_endpoint():
            name,ok=QInputDialog.getText(self,"Endpoint","نام Endpoint:")
            if not ok:return
            url,ok=QInputDialog.getText(self,"Endpoint","Base URL:")
            if not ok:return
            st,ok=QInputDialog.getText(self,"Endpoint","System Type (REST/Webhook/...):","REST")
            if not ok:return
            at,ok=QInputDialog.getText(self,"Endpoint","Auth Type (None/Bearer/API-Key):","None")
            if not ok:return
            token,ok=QInputDialog.getText(self,"Endpoint","Auth Token (اختیاری):")
            if not ok:return
            good,msg=self.integration_hub.create_endpoint(name,st,url,at,token,15,3,actor); (QMessageBox.information if good else QMessageBox.warning)(self,"Integration Hub",msg); refresh_all()
        def toggle_endpoint():
            r=et.currentRow()
            if r<0:return
            row=self.integration_hub.endpoints()[r]; good,msg=self.integration_hub.toggle_endpoint(row.id,not row.active); (QMessageBox.information if good else QMessageBox.warning)(self,"Endpoint",msg); refresh_all()
        def add_job():
            eps=self.integration_hub.endpoints()
            if not eps:return QMessageBox.warning(self,"Job","ابتدا یک Endpoint ایجاد کنید.")
            eid,ok=QInputDialog.getInt(self,"Job","Endpoint ID:",eps[0].id,1,999999)
            if not ok:return
            name,ok=QInputDialog.getText(self,"Job","نام Job:")
            if not ok:return
            op,ok=QInputDialog.getText(self,"Job","Operation:","GET")
            if not ok:return
            path,ok=QInputDialog.getText(self,"Job","Path:","")
            if not ok:return
            payload,ok=QInputDialog.getMultiLineText(self,"Job","JSON Payload:","")
            if not ok:return
            schedule,ok=QInputDialog.getInt(self,"Job","Schedule Minutes (0=manual):",0,0,100000)
            if not ok:return
            good,msg=self.integration_hub.create_job(eid,name,op,path,payload,schedule,actor); (QMessageBox.information if good else QMessageBox.warning)(self,"Integration Job",msg); refresh_all()
        def run_selected():
            r=jt.currentRow()
            if r<0:return
            good,msg=self.integration_hub.run_job(jids[r],actor); (QMessageBox.information if good else QMessageBox.warning)(self,"Integration Job",msg); refresh_all()
        def toggle_job():
            r=jt.currentRow()
            if r<0:return
            row=self.integration_hub.jobs()[r]; good,msg=self.integration_hub.toggle_job(row.id,not row.active); (QMessageBox.information if good else QMessageBox.warning)(self,"Integration Job",msg); refresh_all()
        def scan_due():
            a,b=self.integration_hub.process_due_jobs(actor); QMessageBox.information(self,"Scheduler",f"Due Jobs اجرا شدند. موفق: {a} | ناموفق: {b}"); refresh_all()
        add.clicked.connect(add_endpoint); toggle.clicked.connect(toggle_endpoint); refresh.clicked.connect(refresh_all); jadd.clicked.connect(add_job); jrun.clicked.connect(run_selected); jtoggle.clicked.connect(toggle_job); jscan.clicked.connect(scan_due)
        refresh_all()

    def security_governance_page(self, layout):
        actor=self.session.get("username","system")
        title=QLabel("مرکز امنیت و حاکمیت سازمانی")
        title.setStyleSheet("font-size:22px;font-weight:900;color:#202942;")
        layout.addWidget(title)
        stats=self.security_governance.dashboard()
        grid=QGridLayout()
        cards=[("کاربران",stats["users"],"♙"),("حساب‌های قفل",stats["locked"],"⚠"),("رمزهای نیازمند بازبینی",stats["stale_passwords"],"🔑"),("بازبینی‌های باز",stats["open_reviews"],"◌"),("یافته‌های امنیتی",stats["open_governance"],"△"),("امتیاز حاکمیت",f'{stats["score"]}/100',"✓")]
        for i,(t,v,ic) in enumerate(cards): grid.addWidget(MetricCard(t,v,ic),0,i%3)
        layout.addLayout(grid)
        tabs=QTabWidget(); layout.addWidget(tabs,1)

        polw=QWidget(); pl=QVBoxLayout(polw)
        pt=QTableWidget(0,4); pt.setHorizontalHeaderLabels(["سیاست","مقدار","توضیح","به‌روزرسانی توسط"]); pt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); pl.addWidget(pt)
        self._security_policy_ids=[]
        def refresh_policies():
            rows=self.security_governance.policies(); self._security_policy_ids=[x.id for x in rows]; pt.setRowCount(len(rows))
            for r,x in enumerate(rows):
                pt.setItem(r,0,QTableWidgetItem(x.title));pt.setItem(r,1,QTableWidgetItem(x.value));pt.setItem(r,2,QTableWidgetItem(x.description));pt.setItem(r,3,QTableWidgetItem(x.updated_by))
        actions=QHBoxLayout(); edit=QPushButton("ویرایش سیاست انتخاب‌شده");
        def edit_policy():
            r=pt.currentRow()
            if r<0:return
            val,ok=QInputDialog.getText(self,"سیاست امنیتی","مقدار جدید:",text=pt.item(r,1).text())
            if ok:
                good,msg=self.security_governance.save_policy(self._security_policy_ids[r],val,actor);(QMessageBox.information if good else QMessageBox.warning)(self,"امنیت",msg);refresh_policies()
        edit.clicked.connect(edit_policy);actions.addWidget(edit);actions.addStretch();pl.addLayout(actions);refresh_policies();tabs.addTab(polw,"Security Policies")

        uw=QWidget(); ul=QVBoxLayout(uw)
        ut=QTableWidget(0,6);ut.setHorizontalHeaderLabels(["ID","کاربر","نقش","وضعیت","تلاش ناموفق","آخرین تغییر رمز"]);ut.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);ul.addWidget(ut)
        ids=[]
        def refresh_users():
            rows=self.security_governance.users();ids[:]=[r[0] for r in rows];ut.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x[0],x[1],x[2],x[3],x[4],str(x[5] or "-")]
                for c,v in enumerate(vals):ut.setItem(r,c,QTableWidgetItem(str(v)))
        unlock=QPushButton("بازکردن قفل کاربر")
        def unlock_user():
            r=ut.currentRow()
            if r<0:return
            good,msg=self.security_governance.unlock(ids[r],actor);(QMessageBox.information if good else QMessageBox.warning)(self,"حساب کاربری",msg);refresh_users()
        unlock.clicked.connect(unlock_user);ul.addWidget(unlock);refresh_users();tabs.addTab(uw,"Access Governance")

        rw=QWidget();rl=QVBoxLayout(rw)
        actions=QHBoxLayout();newr=QPushButton("ایجاد Access Review");complete=QPushButton("تکمیل Review");actions.addWidget(newr);actions.addWidget(complete);actions.addStretch();rl.addLayout(actions)
        rt=QTableWidget(0,6);rt.setHorizontalHeaderLabels(["شماره","Scope","Reviewer","Status","Due","Findings"]);rt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);rl.addWidget(rt)
        rids=[]
        def refresh_reviews():
            rows=self.security_governance.reviews();rids[:]=[x.id for x in rows];rt.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x.review_no,x.scope,x.reviewer,x.status,str(x.due_date or "-")[:19],x.findings]
                for c,v in enumerate(vals):rt.setItem(r,c,QTableWidgetItem(str(v)))
        def create_review():
            scope,ok=QInputDialog.getText(self,"Access Review","Scope:",text="All Users")
            if ok and scope.strip(): self.security_governance.create_review(scope.strip(),actor);refresh_reviews()
        def finish_review():
            r=rt.currentRow()
            if r<0:return
            finding,ok=QInputDialog.getMultiLineText(self,"تکمیل Review","یافته‌ها:")
            if ok:
                good,msg=self.security_governance.complete_review(rids[r],finding,actor);(QMessageBox.information if good else QMessageBox.warning)(self,"Access Review",msg);refresh_reviews()
        newr.clicked.connect(create_review);complete.clicked.connect(finish_review);refresh_reviews();tabs.addTab(rw,"Access Reviews")

        gw=QWidget();gl=QVBoxLayout(gw);ga=QHBoxLayout();scan=QPushButton("اجرای Security Scan");resolve=QPushButton("رفع مورد انتخاب‌شده");ga.addWidget(scan);ga.addWidget(resolve);ga.addStretch();gl.addLayout(ga)
        gt=QTableWidget(0,6);gt.setHorizontalHeaderLabels(["ID","Severity","عنوان","جزئیات","Status","Date"]);gt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);gl.addWidget(gt);gids=[]
        def refresh_gov():
            rows=self.security_governance.governance_events();gids[:]=[x.id for x in rows];gt.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x.id,x.severity,x.title,x.details,x.status,str(x.created_at)[:19]]
                for c,v in enumerate(vals):gt.setItem(r,c,QTableWidgetItem(str(v)))
        def run_scan():
            n=self.security_governance.detect(actor);QMessageBox.information(self,"Security Scan",f"اسکن امنیتی انجام شد. {n} مورد جدید شناسایی شد.");refresh_gov()
        def resolve_finding():
            r=gt.currentRow()
            if r<0:return
            good,msg=self.security_governance.resolve(gids[r],actor);(QMessageBox.information if good else QMessageBox.warning)(self,"Security Finding",msg);refresh_gov()
        scan.clicked.connect(run_scan);resolve.clicked.connect(resolve_finding);refresh_gov();tabs.addTab(gw,"Governance Findings")

    def profile_security(self, layout):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setSpacing(16)

        card = QFrame()
        card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        form = QFormLayout(card)
        form.setContentsMargins(22, 22, 22, 22)
        user = self.security.profile(self.session["id"])
        full_name = QLineEdit(user.full_name or "")
        email = QLineEdit(user.email or "")
        phone = QLineEdit(user.phone or "")
        form.addRow("نام و نام خانوادگی", full_name)
        form.addRow("ایمیل", email)
        form.addRow("تلفن", phone)
        save = QPushButton("ذخیره پروفایل")
        form.addRow(save)
        save.clicked.connect(lambda: self._save_profile(full_name.text(), email.text(), phone.text()))
        bl.addWidget(card)

        sec = QFrame()
        sec.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:18px;")
        sf = QFormLayout(sec)
        sf.setContentsMargins(22, 22, 22, 22)
        current = QLineEdit(); current.setEchoMode(QLineEdit.Password)
        new = QLineEdit(); new.setEchoMode(QLineEdit.Password)
        confirm = QLineEdit(); confirm.setEchoMode(QLineEdit.Password)
        strength = QLabel("قدرت رمز: -")
        for label, widget in [("رمز فعلی", current), ("رمز جدید", new), ("تکرار رمز جدید", confirm)]: sf.addRow(label, widget)
        sf.addRow(strength)
        change = QPushButton("تغییر رمز عبور")
        sf.addRow(change)
        new.textChanged.connect(lambda value: strength.setText(self._password_strength_text(value)))
        change.clicked.connect(lambda: self._change_password(current.text(), new.text(), confirm.text()))
        bl.addWidget(sec)

        events = self.security.security_events(self.session["id"], 50)
        self.make_table(bl, ["رویداد", "موفق", "جزئیات", "تاریخ"],
                        [(e.event_type, "بله" if e.success else "خیر", e.details, e.created_at) for e in events])
        scroll.setWidget(body)
        layout.addWidget(scroll)

    def _password_strength_text(self, value):
        score = self.security.password_strength(value)
        levels = {0:"بسیار ضعیف",1:"ضعیف",2:"متوسط",3:"قابل قبول",4:"قوی",5:"بسیار قوی"}
        return f"قدرت رمز: {levels.get(score, 'نامشخص')} ({score}/5)"

    def _save_profile(self, full_name, email, phone):
        ok, msg = self.security.update_profile(self.session["id"], full_name, email, phone)
        QMessageBox.information(self, "پروفایل" if ok else "خطا", msg)

    def _change_password(self, current, new, confirm):
        if new != confirm:
            QMessageBox.warning(self, "خطا", "تکرار رمز جدید صحیح نیست.")
            return
        ok, msg = self.security.change_password(self.session["id"], current, new)
        QMessageBox.information(self, "امنیت" if ok else "خطا", msg)


    def workflow(self, layout):
        tabs=QTabWidget(); layout.addWidget(tabs)
        setup=QWidget(); sl=QVBoxLayout(setup)
        if self.can("workflow.manage"):
            form=QFormLayout()
            self.wf_name=QLineEdit(); self.wf_entity=QLineEdit()
            self.wf_steps=QLineEdit(); self.wf_steps.setPlaceholderText("بررسی مدیر:Manager, تأیید مالی:Accountant")
            create=QPushButton("ایجاد گردش‌کار")
            form.addRow("نام گردش‌کار",self.wf_name); form.addRow("نوع موجودیت",self.wf_entity)
            form.addRow("مراحل (عنوان:نقش)",self.wf_steps); form.addRow(create); sl.addLayout(form)
            create.clicked.connect(self.create_workflow_ui)
        self.wf_table=QTableWidget(); self.wf_table.setColumnCount(4)
        self.wf_table.setHorizontalHeaderLabels(["شناسه","نام","نوع موجودیت","فعال"])
        sl.addWidget(self.wf_table); tabs.addTab(setup,"تعریف گردش‌کار")
        requests=QWidget(); rl=QVBoxLayout(requests)
        if self.can("workflow.manage"):
            start_form=QFormLayout()
            self.wf_select=QComboBox()
            self.wf_entity_id=QLineEdit(); self.wf_entity_id.setPlaceholderText("شناسه رکورد")
            self.wf_entity_title=QLineEdit(); self.wf_entity_title.setPlaceholderText("عنوان درخواست")
            launch=QPushButton("ارسال برای تأیید")
            start_form.addRow("گردش‌کار",self.wf_select); start_form.addRow("شناسه موجودیت",self.wf_entity_id)
            start_form.addRow("عنوان",self.wf_entity_title); start_form.addRow(launch)
            rl.addLayout(start_form); launch.clicked.connect(self.start_workflow_ui)
        self.wf_run_table=QTableWidget(); self.wf_run_table.setColumnCount(8)
        self.wf_run_table.setHorizontalHeaderLabels(["شناسه","گردش‌کار","نوع","شناسه رکورد","عنوان","درخواست‌کننده","مرحله","وضعیت"])
        rl.addWidget(self.wf_run_table)
        if self.can("workflow.approve") or self.can("workflow.manage"):
            decision=QHBoxLayout(); self.wf_comment=QLineEdit(); self.wf_comment.setPlaceholderText("توضیح تصمیم")
            approve=QPushButton("تأیید مرحله"); reject=QPushButton("رد درخواست")
            approve.clicked.connect(lambda:self.decide_workflow_ui("Approved"))
            reject.clicked.connect(lambda:self.decide_workflow_ui("Rejected"))
            decision.addWidget(self.wf_comment); decision.addWidget(approve); decision.addWidget(reject); rl.addLayout(decision)
        tabs.addTab(requests,"درخواست‌ها و تأییدها")
        auto=QWidget(); al=QVBoxLayout(auto)
        if self.can("workflow.manage"):
            af=QFormLayout()
            self.auto_name=QLineEdit(); self.auto_event=QLineEdit(); self.auto_event.setPlaceholderText("مثلاً contract.expiring")
            self.auto_action=QComboBox(); self.auto_action.addItem("ارسال اعلان","Notify"); self.auto_action.addItem("ثبت رویداد","Audit")
            self.auto_target=QLineEdit(); self.auto_target.setPlaceholderText("نام کاربری مقصد (خالی = اعلان عمومی)")
            self.auto_message=QLineEdit(); self.auto_message.setPlaceholderText("متن اعلان؛ متغیرها مانند {title}")
            add=QPushButton("ثبت قانون اتوماسیون")
            for label,w in [("نام قانون",self.auto_name),("کلید رویداد",self.auto_event),("اقدام",self.auto_action),
                            ("کاربر مقصد",self.auto_target),("پیام",self.auto_message)]: af.addRow(label,w)
            af.addRow(add); al.addLayout(af); add.clicked.connect(self.create_automation_ui)
        self.auto_table=QTableWidget(); self.auto_table.setColumnCount(6)
        self.auto_table.setHorizontalHeaderLabels(["شناسه","قانون","رویداد","اقدام","فعال","ایجادکننده"])
        al.addWidget(self.auto_table)
        if self.can("workflow.manage"):
            toggle=QPushButton("فعال / غیرفعال کردن قانون انتخاب‌شده")
            toggle.clicked.connect(self.toggle_automation_ui); al.addWidget(toggle)
        tabs.addTab(auto,"قوانین اتوماسیون")
        enterprise=QWidget(); el=QVBoxLayout(enterprise); self.enterprise_workflow_panel(el); tabs.addTab(enterprise,"Enterprise Engine")
        self.refresh_workflow_ui()

    def refresh_workflow_ui(self):
        workflows=self.workflow_automation.workflows()
        self.wf_table.setRowCount(len(workflows))
        if hasattr(self,"wf_select"):
            self.wf_select.clear()
            for w in workflows: self.wf_select.addItem(f"{w.name} ({w.entity_type})",w.id)
        for r,w in enumerate(workflows):
            for c,v in enumerate([w.id,w.name,w.entity_type,"بله" if w.active else "خیر"]):
                self.wf_table.setItem(r,c,QTableWidgetItem(str(v)))
        runs=self.workflow_automation.executions()
        self._wf_run_ids=[x.id for x in runs]; self.wf_run_table.setRowCount(len(runs))
        wnames={w.id:w.name for w in workflows}
        for r,x in enumerate(runs):
            vals=[x.id,wnames.get(x.workflow_id,x.workflow_id),x.entity_type,x.entity_id,x.entity_title,x.requester,x.current_step,x.status]
            for c,v in enumerate(vals): self.wf_run_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.wf_run_table.resizeColumnsToContents()
        rules=self.workflow_automation.rules()
        self._auto_rule_ids=[x.id for x in rules]; self.auto_table.setRowCount(len(rules))
        for r,x in enumerate(rules):
            vals=[x.id,x.name,x.event_key,x.action_type,"فعال" if x.enabled else "غیرفعال",x.created_by]
            for c,v in enumerate(vals): self.auto_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.auto_table.resizeColumnsToContents()

    def enterprise_workflow_panel(self, layout):
        hero=QFrame(); hero.setStyleSheet("QFrame{background:#172554;border-radius:18px;} QLabel{color:white;}")
        hl=QHBoxLayout(hero); title=QLabel("⚡ Enterprise Workflow Engine"); title.setStyleSheet("font-size:24px;font-weight:900;")
        sub=QLabel("SLA • Escalation • Delegation • Auto-Approval • Workflow Monitoring")
        hl.addWidget(title); hl.addStretch(); hl.addWidget(sub); layout.addWidget(hero)
        cards=QGridLayout(); layout.addLayout(cards)
        labels=[]
        for i,(k,t) in enumerate([("total","کل اجراها"),("pending","در انتظار"),("approved","تأییدشده"),("rejected","ردشده"),("escalated","Escalated"),("overdue","Overdue")]):
            box=QFrame(); box.setStyleSheet("QFrame{background:white;border:1px solid #e6eaf2;border-radius:14px;}")
            bl=QVBoxLayout(box); a=QLabel(t); a.setStyleSheet("color:#64748b;font-weight:700;"); v=QLabel("0"); v.setStyleSheet("font-size:24px;font-weight:900;color:#111827;"); bl.addWidget(a); bl.addWidget(v); cards.addWidget(box,0,i); labels.append((k,v))
        tabs=QTabWidget(); layout.addWidget(tabs)
        monitor=QWidget(); ml=QVBoxLayout(monitor)
        row=QHBoxLayout(); refresh=QPushButton("به‌روزرسانی"); scan=QPushButton("اجرای SLA Scanner"); row.addWidget(refresh); row.addWidget(scan); row.addStretch(); ml.addLayout(row)
        table=QTableWidget(); table.setColumnCount(9); table.setHorizontalHeaderLabels(["ID","عنوان","نوع","درخواست‌کننده","مرحله","وضعیت","Due","Escalated","Priority"]); ml.addWidget(table); tabs.addTab(monitor,"Execution Monitor")
        sla_tab=QWidget(); sl=QVBoxLayout(sla_tab)
        sf=QFormLayout(); self.ew_sla_workflow=QComboBox(); self.ew_sla_hours=QLineEdit("24"); self.ew_escalation_hours=QLineEdit("48"); self.ew_escalation_role=QLineEdit("Administrator"); self.ew_auto=QCheckBox("Auto-Approve در صورت عبور از SLA"); save=QPushButton("ذخیره SLA")
        workflows=self.workflow_automation.workflows()
        for w in workflows: self.ew_sla_workflow.addItem(f"{w.name} ({w.entity_type})",w.id)
        for label,w in [("گردش‌کار",self.ew_sla_workflow),("SLA ساعت",self.ew_sla_hours),("Escalation ساعت",self.ew_escalation_hours),("نقش Escalation",self.ew_escalation_role),("Auto-Approval",self.ew_auto)]: sf.addRow(label,w)
        sf.addRow(save); sl.addLayout(sf)
        sla_table=QTableWidget(); sla_table.setColumnCount(6); sla_table.setHorizontalHeaderLabels(["Workflow","SLA","Escalation","Role","Auto","Active"]); sl.addWidget(sla_table); tabs.addTab(sla_tab,"SLA & Escalation")
        del_tab=QWidget(); dl=QVBoxLayout(del_tab)
        df=QFormLayout(); frm=QLineEdit(); to=QLineEdit(); reason=QLineEdit(); add=QPushButton("ثبت Delegation"); df.addRow("از کاربر",frm); df.addRow("به کاربر",to); df.addRow("دلیل",reason); df.addRow(add); dl.addLayout(df)
        dt=QTableWidget(); dt.setColumnCount(6); dt.setHorizontalHeaderLabels(["ID","From","To","شروع","پایان","فعال"]); dl.addWidget(dt); tabs.addTab(del_tab,"Delegation")
        def refresh_panel():
            d=self.enterprise_workflow.overview()
            for k,v in labels: v.setText(str(d.get(k,0)))
            rows=self.enterprise_workflow.executions(); table.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x.id,x.entity_title,x.entity_type,x.requester,x.current_step,x.status,x.due_at.strftime("%Y-%m-%d %H:%M") if x.due_at else "-", "بله" if x.escalated else "خیر", x.priority]
                for c,v in enumerate(vals): table.setItem(r,c,QTableWidgetItem(str(v)))
            slas=self.enterprise_workflow.slas(); sla_table.setRowCount(len(slas))
            wn={w.id:w.name for w in workflows}
            for r,x in enumerate(slas):
                for c,v in enumerate([wn.get(x.workflow_id,x.workflow_id),x.step_hours,x.escalation_hours,x.escalation_role,"بله" if x.auto_approve else "خیر","فعال" if x.active else "غیرفعال"]): sla_table.setItem(r,c,QTableWidgetItem(str(v)))
            ds=self.enterprise_workflow.delegations(); dt.setRowCount(len(ds))
            for r,x in enumerate(ds):
                for c,v in enumerate([x.id,x.from_user,x.to_user,x.starts_at.strftime("%Y-%m-%d"),x.ends_at.strftime("%Y-%m-%d") if x.ends_at else "-","فعال" if x.active else "غیرفعال"]): dt.setItem(r,c,QTableWidgetItem(str(v)))
            table.resizeColumnsToContents(); sla_table.resizeColumnsToContents(); dt.resizeColumnsToContents()
        def do_scan():
            e,a=self.enterprise_workflow.scan_sla(self.session.get("username","system")); QMessageBox.information(self,"SLA Scanner",f"Escalation: {e} | Auto-Approval: {a}"); refresh_panel()
        def do_sla():
            try: vals=(int(self.ew_sla_hours.text()),int(self.ew_escalation_hours.text()))
            except ValueError: return QMessageBox.warning(self,"SLA","مقادیر ساعت باید عددی باشند.")
            ok,msg=self.enterprise_workflow.configure_sla(self.ew_sla_workflow.currentData(),vals[0],vals[1],self.ew_escalation_role.text(),self.ew_auto.isChecked(),self.session.get("username","system")); QMessageBox.information(self,"SLA" if ok else "خطا",msg); refresh_panel()
        def do_delegation():
            from datetime import datetime
            ok,msg=self.enterprise_workflow.create_delegation(frm.text(),to.text(),datetime.utcnow(),None,reason.text(),self.session.get("username","system")); QMessageBox.information(self,"Delegation" if ok else "خطا",msg); refresh_panel()
        refresh.clicked.connect(refresh_panel); scan.clicked.connect(do_scan); save.clicked.connect(do_sla); add.clicked.connect(do_delegation); refresh_panel()

    def create_workflow_ui(self):
        steps=[tuple(part.strip().split(":",1)) for part in self.wf_steps.text().split(",") if ":" in part]
        ok,msg=self.workflow_automation.create_workflow(self.wf_name.text(),self.wf_entity.text(),steps)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"گردش‌کار",msg); self.refresh_workflow_ui()

    def start_workflow_ui(self):
        wid=self.wf_select.currentData()
        if not wid: return QMessageBox.warning(self,"گردش‌کار","ابتدا یک گردش‌کار انتخاب کنید.")
        ok,msg=self.workflow_automation.start(wid,self.wf_entity.text() if hasattr(self,"wf_entity") else "General",
            self.wf_entity_id.text(),self.wf_entity_title.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"گردش‌کار",msg); self.refresh_workflow_ui()

    def decide_workflow_ui(self,decision):
        row=self.wf_run_table.currentRow()
        if row<0: return QMessageBox.warning(self,"تأیید","ابتدا یک درخواست انتخاب کنید.")
        ok,msg=self.workflow_automation.decide(self._wf_run_ids[row],self.session.get("username","system"),
            self.session.get("role","User"),decision,self.wf_comment.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"تأیید",msg); self.refresh_workflow_ui()

    def create_automation_ui(self):
        ok,msg=self.workflow_automation.create_rule(self.auto_name.text(),self.auto_event.text(),
            self.auto_action.currentData(),self.auto_target.text(),self.auto_message.text(),
            self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"اتوماسیون",msg); self.refresh_workflow_ui()

    def toggle_automation_ui(self):
        row=self.auto_table.currentRow()
        if row<0: return QMessageBox.warning(self,"اتوماسیون","ابتدا یک قانون انتخاب کنید.")
        rules=self.workflow_automation.rules()
        rule=next((x for x in rules if x.id==self._auto_rule_ids[row]),None)
        if not rule: return
        ok,msg=self.workflow_automation.toggle_rule(rule.id,not rule.enabled)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"اتوماسیون",msg); self.refresh_workflow_ui()

    def notifications(self, layout):
        self.make_table(layout, ["ID", "عنوان", "پیام", "خوانده", "تاریخ"],
                        [(n.id, n.title, n.message, n.read, n.created_at) for n in self.service.notifications()])

    def documents(self, layout):
        tabs=QTabWidget(); layout.addWidget(tabs)
        library=QWidget(); ll=QVBoxLayout(library)
        form=QFormLayout()
        self.doc_name=QLineEdit(); self.doc_type=QComboBox()
        self.doc_type.addItems(["General","Contract","Invoice","HR","Project","Legal","Technical","Other"])
        self.doc_path=QLineEdit(); browse=QPushButton("انتخاب فایل")
        browse.clicked.connect(self.browse_document_file)
        pathrow=QHBoxLayout(); pathrow.addWidget(self.doc_path); pathrow.addWidget(browse)
        pathwrap=QWidget(); pathwrap.setLayout(pathrow)
        self.doc_tags=QLineEdit(); self.doc_tags.setPlaceholderText("تگ‌ها با کاما جدا شوند؛ برای انقضا: expires:YYYY-MM-DD")
        add=QPushButton("ثبت سند و بایگانی فایل")
        form.addRow("عنوان سند",self.doc_name); form.addRow("دسته‌بندی",self.doc_type)
        form.addRow("فایل",pathwrap); form.addRow("تگ‌ها",self.doc_tags); form.addRow(add)
        ll.addLayout(form)
        add.clicked.connect(self.add_document_ui)
        searchrow=QHBoxLayout(); self.doc_search=QLineEdit(); self.doc_search.setPlaceholderText("جستجو در عنوان، دسته‌بندی و تگ‌ها")
        search=QPushButton("جستجو"); search.clicked.connect(self.refresh_document_ui)
        searchrow.addWidget(self.doc_search); searchrow.addWidget(search); ll.addLayout(searchrow)
        self.doc_table=QTableWidget(); self.doc_table.setColumnCount(6)
        self.doc_table.setHorizontalHeaderLabels(["شناسه","عنوان","نوع","تعداد نسخه","آخرین فایل","تگ‌ها"])
        ll.addWidget(self.doc_table)
        actions=QHBoxLayout()
        version=QPushButton("ثبت نسخه جدید"); version.clicked.connect(self.add_document_version_ui)
        history=QPushButton("تاریخچه نسخه‌ها"); history.clicked.connect(self.show_document_versions_ui)
        open_btn=QPushButton("باز کردن فایل"); open_btn.clicked.connect(self.open_document_ui)
        link=QPushButton("اتصال به رکورد"); link.clicked.connect(self.link_document_ui)
        access=QPushButton("تنظیم دسترسی کاربر"); access.clicked.connect(self.grant_document_access_ui)
        for b in [version,history,open_btn,link,access]: actions.addWidget(b)
        ll.addLayout(actions); tabs.addTab(library,"کتابخانه اسناد")
        expiry=QWidget(); el=QVBoxLayout(expiry)
        self.doc_expiry_table=QTableWidget(); self.doc_expiry_table.setColumnCount(4)
        self.doc_expiry_table.setHorizontalHeaderLabels(["شناسه","عنوان سند","تاریخ انقضا","نوع"])
        el.addWidget(self.doc_expiry_table)
        refresh_exp=QPushButton("بررسی انقضای ۳۰ روز آینده"); refresh_exp.clicked.connect(self.refresh_document_ui)
        el.addWidget(refresh_exp); tabs.addTab(expiry,"اسناد نزدیک انقضا")
        self.refresh_document_ui()

    def browse_document_file(self):
        path,_=QFileDialog.getOpenFileName(self,"انتخاب سند","","All Files (*.*)")
        if path: self.doc_path.setText(path)

    def _selected_document_id(self):
        row=self.doc_table.currentRow()
        return self._doc_ids[row] if 0<=row<len(self._doc_ids) else None

    def refresh_document_ui(self):
        rows=self.document_manager.documents(self.doc_search.text() if hasattr(self,"doc_search") else "")
        self._doc_ids=[x.id for x in rows]
        self.doc_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            versions=self.document_manager.versions(x.id)
            vals=[x.id,x.name,x.document_type,len(versions),pathlib.Path(x.path).name if x.path else "",x.tags]
            for c,v in enumerate(vals): self.doc_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.doc_table.resizeColumnsToContents()
        exp=self.document_manager.expiring_documents(30)
        self.doc_expiry_table.setRowCount(len(exp))
        for r,(doc,due) in enumerate(exp):
            vals=[doc.id,doc.name,due.strftime("%Y-%m-%d"),doc.document_type]
            for c,v in enumerate(vals): self.doc_expiry_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.doc_expiry_table.resizeColumnsToContents()

    def add_document_ui(self):
        ok,msg=self.document_manager.add_document(self.doc_name.text(),self.doc_type.currentText(),
            self.doc_path.text(),self.doc_tags.text(),self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"بایگانی اسناد",msg)
        if ok: self.refresh_document_ui()

    def add_document_version_ui(self):
        did=self._selected_document_id()
        if not did: return QMessageBox.warning(self,"نسخه سند","ابتدا یک سند انتخاب کنید.")
        path,_=QFileDialog.getOpenFileName(self,"انتخاب نسخه جدید","","All Files (*.*)")
        if not path: return
        note,ok=QInputDialog.getText(self,"نسخه جدید","شرح تغییرات:")
        if not ok: return
        ok,msg=self.document_manager.add_version(did,path,note,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"نسخه سند",msg); self.refresh_document_ui()

    def show_document_versions_ui(self):
        did=self._selected_document_id()
        if not did: return QMessageBox.warning(self,"تاریخچه","ابتدا یک سند انتخاب کنید.")
        versions=self.document_manager.versions(did)
        lines=[f"نسخه {v.version_no} | {v.file_name} | {v.created_at} | {v.uploaded_by} | {v.change_note}" for v in versions]
        QMessageBox.information(self,"تاریخچه نسخه‌ها","\n".join(lines) or "نسخه‌ای ثبت نشده است.")

    def open_document_ui(self):
        did=self._selected_document_id()
        if not did: return QMessageBox.warning(self,"فایل","ابتدا یک سند انتخاب کنید.")
        path=self.document_manager.open_file_path(did)
        if not path: return QMessageBox.warning(self,"فایل","فایل بایگانی‌شده پیدا نشد.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def link_document_ui(self):
        did=self._selected_document_id()
        if not did: return QMessageBox.warning(self,"اتصال","ابتدا یک سند انتخاب کنید.")
        typ,ok=QInputDialog.getText(self,"اتصال سند","نوع رکورد (مثلاً Project یا Contract):")
        if not ok or not typ.strip(): return
        eid,ok=QInputDialog.getText(self,"اتصال سند","شناسه رکورد:")
        if not ok or not eid.strip(): return
        ok,msg=self.document_manager.link(did,typ,eid,self.session.get("username","system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self,"اتصال سند",msg)

    def grant_document_access_ui(self):
        did=self._selected_document_id()
        if not did: return QMessageBox.warning(self,"دسترسی","ابتدا یک سند انتخاب کنید.")
        username,ok=QInputDialog.getText(self,"دسترسی سند","نام کاربری:")
        if not ok or not username.strip(): return
        manage=QMessageBox.question(self,"دسترسی سند","آیا این کاربر اجازه مدیریت نسخه‌ها را داشته باشد؟")==QMessageBox.StandardButton.Yes
        ok,msg=self.document_manager.grant_access(did,username,True,manage)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"دسترسی سند",msg)

    def rbac(self, layout):
        layout.addWidget(QLabel("ماتریس RBAC — انتخاب نقش و تعیین دسترسی‌ها"))
        row = QHBoxLayout()
        role_box = QComboBox()
        roles = self.service.roles()
        for r in roles:
            role_box.addItem(r.title_fa or r.name, r.id)
        row.addWidget(QLabel("نقش:"))
        row.addWidget(role_box)
        row.addStretch()
        layout.addLayout(row)
        checks = QVBoxLayout()
        layout.addLayout(checks)

        def load():
            while checks.count():
                item = checks.takeAt(0)
                w = item.widget()
                if w:
                    w.deleteLater()
            if role_box.currentData() is None:
                return
            for perm, granted in self.service.role_permissions(role_box.currentData()):
                cb = QCheckBox(f"{perm.title_fa or perm.title}  •  {perm.code}")
                cb.setChecked(granted)
                cb.setProperty("permission_id", perm.id)
                checks.addWidget(cb)
            save = QPushButton("ذخیره دسترسی‌های نقش")
            save.clicked.connect(lambda: self.service.save_role_permissions(
                role_box.currentData(),
                [
                    checks.itemAt(i).widget().property("permission_id")
                    for i in range(checks.count())
                    if isinstance(checks.itemAt(i).widget(), QCheckBox)
                    and checks.itemAt(i).widget().isChecked()
                ]
            ))
            checks.addWidget(save)

        role_box.currentIndexChanged.connect(load)
        load()

    def settings(self, layout):
        form = QFormLayout()
        key, value = QLineEdit(), QLineEdit()
        button = QPushButton("ذخیره تنظیم")
        form.addRow("Key", key)
        form.addRow("Value", value)
        form.addRow(button)
        layout.addLayout(form)
        button.clicked.connect(lambda: self.service.set_setting(key.text(), value.text()))
        self.make_table(layout, ["Key", "Value"], [(x.key, x.value) for x in self.service.settings()])

    def search(self, layout):
        bar = QHBoxLayout()
        query, button = QLineEdit(), QPushButton("جستجو")
        bar.addWidget(query)
        bar.addWidget(button)
        layout.addLayout(bar)
        output = QTextEdit()
        output.setReadOnly(True)
        layout.addWidget(output)
        button.clicked.connect(lambda: output.setPlainText("\n".join(self.service.search(query.text()))))

    def reports(self, layout):
        form = QFormLayout()
        name, source, columns, filters = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        button = QPushButton("ساخت گزارش")
        for label, widget in [("نام", name), ("Source", source), ("Columns", columns), ("Filters", filters)]:
            form.addRow(label, widget)
        form.addRow(button)
        layout.addLayout(form)
        button.clicked.connect(lambda: self.service.add_report(name.text(), source.text(), columns.text(), filters.text()))
        self.make_table(layout, ["ID", "نام", "Source", "Columns", "Active"],
                        [(x.id, x.name, x.source, x.columns, x.active) for x in self.service.reports()])

    def backup(self, layout):
        layout.addWidget(QLabel("پشتیبان‌گیری SQLite برای Disaster Recovery"))
        button = QPushButton("ایجاد Backup")
        layout.addWidget(button)
        button.clicked.connect(lambda: QMessageBox.information(self, "Backup", str(self.service.backup())))

    def health(self, layout):
        layout.addWidget(QLabel("AshkanERP Enterprise Health Check"))
        self.make_table(layout, ["Check", "Result"], [(k, v) for k, v in self.enterprise.health().items()])

    def audit(self, layout):
        self.make_table(layout, ["ID", "Actor", "Action", "Entity", "Details", "Date"],
                        [(x.id, x.actor, x.action, x.entity, x.details, x.created_at) for x in self.service.audit()])

    def users(self, layout):
        form = QFormLayout()
        user_box, role_box, password = QComboBox(), QComboBox(), QLineEdit()
        password.setPlaceholderText("رمز جدید (حداقل ۸ کاراکتر)")
        password.setEchoMode(QLineEdit.Password)
        users, roles = self.service.users(), self.service.roles()
        for u in users:
            user_box.addItem(f"{u.username} — {u.full_name}", u.id)
        for r in roles:
            role_box.addItem(r.title_fa or r.name, r.id)
        apply_role, active, reset, unlock = QPushButton("تغییر نقش"), QPushButton("فعال/غیرفعال کردن"), QPushButton("تغییر رمز عبور"), QPushButton("باز کردن قفل حساب")
        form.addRow("کاربر:", user_box)
        form.addRow("نقش:", role_box)
        form.addRow(apply_role)
        form.addRow(active)
        form.addRow("رمز جدید:", password)
        form.addRow(reset)
        form.addRow(unlock)
        layout.addLayout(form)
        apply_role.clicked.connect(lambda: self.service.set_user_role(user_box.currentData(), role_box.currentData()))
        active.clicked.connect(lambda: self.toggle_user(user_box.currentData()))
        reset.clicked.connect(lambda: self.reset_user(user_box.currentData(), password.text()))
        unlock.clicked.connect(lambda: self.unlock_user(user_box.currentData()))
        self.make_table(
            layout, ["ID", "Username", "نام", "نقش", "فعال", "Failed", "قفل تا", "آخرین ورود"],
            [
                (u.id, u.username, u.full_name,
                 next((r.title_fa for r in roles if r.id == u.role_id), "کاربر"),
                 u.is_active, u.failed_login_attempts or 0, u.locked_until or "-", u.last_login or "-")
                for u in users
            ]
        )

    def toggle_user(self, user_id):
        from app.db.models import SessionLocal as DBSessionLocal, User
        with DBSessionLocal() as s:
            u = s.get(User, user_id)
            current = u.is_active if u else False
        self.service.set_user_active(user_id, not current)

    def reset_user(self, user_id, password):
        if not self.service.reset_password(user_id, password):
            QMessageBox.warning(self, "خطا", "رمز عبور باید حداقل ۸ کاراکتر باشد.")
        else:
            QMessageBox.information(self, "موفق", "رمز عبور کاربر تغییر کرد.")

    def unlock_user(self, user_id):
        if self.service.unlock_user(user_id):
            QMessageBox.information(self, "امنیت", "قفل حساب باز شد و شمارنده خطا صفر شد.")
        else:
            QMessageBox.warning(self, "خطا", "کاربر پیدا نشد.")

    def erp_administration_page(self, layout):
        """Phase 115 — ERP Administration Center."""
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.55 #7c3aed,stop:1 #06b6d4);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("⚙ ERP Administration Center"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(title)
        desc=QLabel("پیکربندی مرکزی • Feature Flags • Numbering • Diagnostics • Configuration Backup")
        desc.setStyleSheet("color:#eaf7ff;font-weight:700;"); hl.addWidget(desc); layout.addWidget(hero)
        toolbar=QHBoxLayout(); refresh=QPushButton("به‌روزرسانی"); export=QPushButton("Export Configuration"); backup=QPushButton("Backup Database")
        toolbar.addWidget(refresh); toolbar.addWidget(export); toolbar.addWidget(backup); toolbar.addStretch(); layout.addLayout(toolbar)
        tabs=QTabWidget(); layout.addWidget(tabs,1)

        dash=QWidget(); dl=QVBoxLayout(dash); cards=QGridLayout(); dash_labels={}
        for i,(k,t) in enumerate([("table_count","Tables"),("missing_tables","Missing Tables"),("db_size_mb","DB Size MB"),("settings","Settings"),("audit_rows","Audit Rows"),("enabled_modules","Enabled Modules")]):
            card=MetricCard(t,"-","•"); cards.addWidget(card,i//3,i%3); dash_labels[k]=card
        dl.addLayout(cards); diag_table=QTableWidget(0,2); diag_table.setHorizontalHeaderLabels(["Check","Result"]); diag_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); dl.addWidget(diag_table,1)
        def refresh_diag():
            d=self.erp_admin.diagnostics(); modules=self.erp_admin.modules(); d["enabled_modules"]=sum(1 for x in modules if x["enabled"])
            for k,card in dash_labels.items():
                labels=card.findChildren(QLabel)
                if labels: labels[-1].setText(str(d.get(k,"-")))
            rows=[("Database",d["database"]),("ORM Tables",d["orm_tables"]),("Missing Tables",d["missing_tables"]),("DB Size (MB)",d["db_size_mb"]),("Settings",d["settings"]),("Audit Rows",d["audit_rows"])]
            if d["missing"]: rows.append(("Missing",", ".join(d["missing"][:8])))
            diag_table.setRowCount(len(rows))
            for r,row in enumerate(rows):
                diag_table.setItem(r,0,QTableWidgetItem(str(row[0]))); diag_table.setItem(r,1,QTableWidgetItem(str(row[1])))
        refresh.clicked.connect(refresh_diag); tabs.addTab(dash,"System Diagnostics")

        modules_tab=QWidget(); ml=QVBoxLayout(modules_tab); mt=QTableWidget(0,5); mt.setHorizontalHeaderLabels(["Key","Module","Status","Enabled","Action"]); mt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); ml.addWidget(mt,1)
        def refresh_modules():
            rows=self.erp_admin.modules(); mt.setRowCount(len(rows))
            for r,x in enumerate(rows):
                vals=[x["key"],x["name_fa"],x["status"],"فعال" if x["enabled"] else "غیرفعال"]
                for c,v in enumerate(vals): mt.setItem(r,c,QTableWidgetItem(str(v)))
                btn=QPushButton("تغییر وضعیت")
                btn.clicked.connect(lambda checked=False,key=x["key"]: toggle_module(key))
                mt.setCellWidget(r,4,btn)
        def toggle_module(key):
            current=next((x["enabled"] for x in self.erp_admin.modules() if x["key"]==key),False)
            ok,msg=self.erp_admin.set_feature(key,not current,self.session["username"]); (QMessageBox.information if ok else QMessageBox.warning)(self,"Feature Flag",msg); refresh_modules()
        refresh_modules(); tabs.addTab(modules_tab,"Feature Flags")

        numbering=QWidget(); nl=QVBoxLayout(numbering); nf=QFormLayout(); nkey=QComboBox(); nkey.addItems(["sales_invoice","purchase_invoice","sales_order","purchase_order","journal"]); nprefix=QLineEdit(); nsave=QPushButton("ذخیره الگوی شماره‌گذاری"); nf.addRow("Document",nkey); nf.addRow("Pattern",nprefix); nf.addRow(nsave); nl.addLayout(nf)
        nt=QTableWidget(0,2); nt.setHorizontalHeaderLabels(["Key","Pattern"]); nt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); nl.addWidget(nt,1)
        def refresh_numbering():
            rows=self.erp_admin.numbering_rules(); nt.setRowCount(len(rows))
            for r,x in enumerate(rows): nt.setItem(r,0,QTableWidgetItem(x.key)); nt.setItem(r,1,QTableWidgetItem(x.value))
            found=next((x.value for x in rows if x.key==f"numbering.{nkey.currentData() or nkey.currentText()}"),""); nprefix.setText(found)
        def save_numbering():
            ok,msg=self.erp_admin.set_numbering(nkey.currentData() or nkey.currentText(),nprefix.text(),self.session["username"]); (QMessageBox.information if ok else QMessageBox.warning)(self,"Numbering",msg); refresh_numbering()
        nkey.currentIndexChanged.connect(refresh_numbering); nsave.clicked.connect(save_numbering); refresh_numbering(); tabs.addTab(numbering,"Numbering")

        settings_tab=QWidget(); sl=QVBoxLayout(settings_tab); sf=QFormLayout(); skey=QLineEdit(); sval=QLineEdit(); ssave=QPushButton("ذخیره تنظیم"); sf.addRow("Key",skey); sf.addRow("Value",sval); sf.addRow(ssave); sl.addLayout(sf)
        st=QTableWidget(0,2); st.setHorizontalHeaderLabels(["Key","Value"]); st.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); sl.addWidget(st,1)
        def refresh_settings():
            rows=self.erp_admin.settings(); st.setRowCount(len(rows))
            for r,x in enumerate(rows): st.setItem(r,0,QTableWidgetItem(x.key)); st.setItem(r,1,QTableWidgetItem(x.value))
        ssave.clicked.connect(lambda: (self.erp_admin.set_setting(skey.text(),sval.text(),self.session["username"]), refresh_settings())); refresh_settings(); tabs.addTab(settings_tab,"System Configuration")

        integrity=QWidget(); il=QVBoxLayout(integrity); it=QTableWidget(0,2); it.setHorizontalHeaderLabels(["Integrity Check","Result"]); it.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); il.addWidget(it,1); ib=QPushButton("اجرای Integrity Checks"); il.addWidget(ib)
        def run_integrity():
            rows=self.erp_admin.integrity_checks(); it.setRowCount(len(rows))
            for r,row in enumerate(rows): it.setItem(r,0,QTableWidgetItem(str(row[0]))); it.setItem(r,1,QTableWidgetItem(str(row[1])))
        ib.clicked.connect(run_integrity); tabs.addTab(integrity,"Data Maintenance")

        def do_export():
            try: p=self.erp_admin.configuration_export(self.session["username"]); QMessageBox.information(self,"Configuration",f"فایل پیکربندی ایجاد شد:\
{p}")
            except Exception as exc: QMessageBox.warning(self,"Configuration",str(exc))
        def do_backup():
            try: p=self.service.backup(); QMessageBox.information(self,"Backup",f"Backup ایجاد شد:\
{p}")
            except Exception as exc: QMessageBox.warning(self,"Backup",str(exc))
        export.clicked.connect(do_export); backup.clicked.connect(do_backup); refresh_diag()

    def logout(self):
        answer = QMessageBox.question(self, "خروج", "آیا می‌خواهید از حساب کاربری خارج شوید؟")
        if answer == QMessageBox.Yes:
            self.logout_requested.emit()
            self.close()




    def enterprise_hardening_page(self, layout):
        can_manage = self.can("system.hardening")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0f172a,stop:.5 #334155,stop:1 #0f766e);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("🛡 Enterprise Hardening & Reliability"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        sub=QLabel("Performance • Security • Backup • Data Integrity • Error Handling • Production Readiness"); sub.setStyleSheet("color:#dff7f2;font-weight:700;")
        hl.addWidget(title); hl.addWidget(sub); layout.addWidget(hero)
        toolbar=QHBoxLayout(); refresh=QPushButton("اسکن سلامت"); backup=QPushButton("ایجاد Backup"); snapshot=QPushButton("ثبت Snapshot"); export=QPushButton("خروجی Diagnostics")
        backup.setEnabled(can_manage); snapshot.setEnabled(can_manage); export.setEnabled(can_manage)
        for w in [refresh,backup,snapshot,export]: toolbar.addWidget(w)
        toolbar.addStretch(); layout.addLayout(toolbar)
        grid=QGridLayout(); layout.addLayout(grid)
        cards=[]
        for i,(key,title_txt,icon) in enumerate([("health_score","Health Score","♥"),("table_count","Tables","▦"),("db_size_mb","DB Size MB","◈"),("backup_status","Backup","◉"),("integrity_status","Integrity","✓"),("error_count","Errors","⚠")]):
            card=MetricCard(title_txt,"-",icon); grid.addWidget(card,i//3,i%3); cards.append((key,card))
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        overview=QWidget(); ol=QVBoxLayout(overview); summary=QLabel("-"); summary.setWordWrap(True); summary.setStyleSheet("background:white;border-radius:14px;padding:14px;font-weight:800;color:#334155;"); ol.addWidget(summary)
        checks=QTableWidget(0,2); checks.setHorizontalHeaderLabels(["Check","Result"]); checks.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); ol.addWidget(checks); tabs.addTab(overview,"Health & Integrity")
        backups=QWidget(); bl=QVBoxLayout(backups); bt=QTableWidget(0,5); bt.setHorizontalHeaderLabels(["No","Path","Size MB","Integrity","Created"]); bl.addWidget(bt); tabs.addTab(backups,"Backups")
        errors=QWidget(); el=QVBoxLayout(errors); et=QTableWidget(0,5); et.setHorizontalHeaderLabels(["ID","Type","Message","Module","Date"]); el.addWidget(et); tabs.addTab(errors,"Error Log")
        perf=QWidget(); pl=QVBoxLayout(perf); psummary=QLabel("-"); psummary.setStyleSheet("background:white;border-radius:14px;padding:14px;font-weight:800;"); pl.addWidget(psummary); pt=QTableWidget(0,4); pt.setHorizontalHeaderLabels(["Metric","Duration ms","Context","Date"]); pl.addWidget(pt); tabs.addTab(perf,"Performance")
        def refresh_ui():
            d=self.hardening.diagnostics(); errs=self.hardening.errors(); perf_d=self.hardening.performance_summary()
            values={"health_score":f"{d['health_score']}%","table_count":d['table_count'],"db_size_mb":d['db_size_mb'],"backup_status":d['backup_status'],"integrity_status":d['integrity_status'],"error_count":len(errs)}
            for k,card in cards:
                labs=card.findChildren(QLabel)
                if labs: labs[-1].setText(str(values[k]))
            summary.setText(f"Database: {d['database_status']}  •  Integrity: {d['integrity_status']}  •  Backup: {d['backup_status']}  •  ORM tables: {d['orm_tables']}  •  Missing: {len(d['missing_tables'])}  •  Performance avg: {perf_d['avg_ms']} ms  •  Slow operations: {perf_d['slow']}")
            checks.setRowCount(len(d['integrity']['checks'])+1)
            for r,x in enumerate(d['integrity']['checks']): checks.setItem(r,0,QTableWidgetItem(x['check'])); checks.setItem(r,1,QTableWidgetItem(x['status']))
            checks.setItem(len(d['integrity']['checks']),0,QTableWidgetItem("Missing ORM tables")); checks.setItem(len(d['integrity']['checks']),1,QTableWidgetItem(", ".join(d['missing_tables']) if d['missing_tables'] else "OK"))
            with DBSessionLocal() as db: brecs=db.query(SystemBackupRecord).order_by(SystemBackupRecord.created_at.desc()).limit(50).all()
            bt.setRowCount(len(brecs))
            for r,x in enumerate(brecs):
                for c,v in enumerate([x.backup_no,x.file_path,x.file_size_mb,x.integrity_status,x.created_at]): bt.setItem(r,c,QTableWidgetItem(str(v)))
            et.setRowCount(len(errs))
            for r,x in enumerate(errs):
                for c,v in enumerate([x.id,x.error_type,x.message,x.module,x.created_at]): et.setItem(r,c,QTableWidgetItem(str(v)))
            with DBSessionLocal() as db: prows=db.query(PerformanceMetric).order_by(PerformanceMetric.created_at.desc()).limit(100).all()
            psummary.setText(f"تعداد: {perf_d['count']}  •  میانگین: {perf_d['avg_ms']} ms  •  بیشینه: {perf_d['max_ms']} ms  •  Slow ≥ 500ms: {perf_d['slow']}")
            pt.setRowCount(len(prows))
            for r,x in enumerate(prows):
                for c,v in enumerate([x.metric_name,x.duration_ms,x.context,x.created_at]): pt.setItem(r,c,QTableWidgetItem(str(v)))
        def do_backup():
            path,status=self.hardening.create_backup(self.session.get('username','system')); QMessageBox.information(self,"Backup",f"{status}\n{path}"); refresh_ui()
        def do_snapshot():
            d=self.hardening.snapshot(self.session.get('username','system')); QMessageBox.information(self,"Snapshot",f"Health Score: {d['health_score']}%"); refresh_ui()
        def do_export():
            d=self.hardening.diagnostics(); target=Path(pathlib(__file__).resolve().parents[2]) / "data" / f"hardening_diagnostics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"; target.write_text(__import__('json').dumps(d,ensure_ascii=False,indent=2,default=str),encoding='utf-8'); QMessageBox.information(self,"Diagnostics",str(target))
        refresh.clicked.connect(refresh_ui); backup.clicked.connect(do_backup); snapshot.clicked.connect(do_snapshot); export.clicked.connect(do_export); refresh_ui()

    def disaster_recovery_page(self, layout):
        can_manage=self.can("disaster.recovery")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.5 #0f766e,stop:1 #06b6d4);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("💾 Backup, Restore & Disaster Recovery Center"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        desc=QLabel("Verified SQLite Backups • Restore-to-Copy • Retention • Recovery Readiness • RPO/RTO visibility"); desc.setStyleSheet("color:#e6fffb;font-weight:700;")
        hl.addWidget(title); hl.addWidget(desc); layout.addWidget(hero)
        toolbar=QHBoxLayout(); create=QPushButton("ایجاد Full Backup"); validate=QPushButton("اعتبارسنجی Backup"); restore=QPushButton("Restore به فایل Copy"); snapshot=QPushButton("ثبت DR Snapshot"); prune=QPushButton("اجرای Retention")
        for w in (create,validate,restore,snapshot,prune): w.setEnabled(can_manage); toolbar.addWidget(w)
        toolbar.addStretch(); layout.addLayout(toolbar)
        grid=QGridLayout(); layout.addLayout(grid); cards=[]
        for i,(t,icon) in enumerate([("Readiness","🛡"),("Backups","💾"),("Verified","✓"),("Latest Age","⏱")]):
            card=MetricCard(t,"-",icon); grid.addWidget(card,0,i); cards.append(card)
        summary=QLabel("-"); summary.setWordWrap(True); summary.setStyleSheet("background:white;border-radius:14px;padding:14px;font-weight:800;color:#334155;"); layout.addWidget(summary)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        bt=QTableWidget(0,6); bt.setHorizontalHeaderLabels(["Backup","Type","Status","Size MB","Created By","Created At"]); bt.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch); tabs.addTab(bt,"Backup Catalog")
        vt=QTableWidget(0,6); vt.setHorizontalHeaderLabels(["Backup","Status","Integrity","Tables","Size MB","Validated At"]); vt.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch); tabs.addTab(vt,"Validation History")
        def set_cards(d):
            vals=[d.get("readiness_score",0),d.get("backup_count",0),d.get("verified_backups",0),round(d.get("latest_backup_age_hours",0),1)]
            for i,(card,val) in enumerate(zip(cards,vals)):
                labels=card.findChildren(QLabel)
                if labels: labels[-1].setText(str(val)+("%" if i==0 else (" h" if i==3 else "")))
        def refresh_ui():
            d=self.disaster_recovery.readiness(); set_cards(d); summary.setText(f"Readiness: {d['readiness_score']}% • Verified: {d['verified_backups']} • Latest Backup Age: {d['latest_backup_age_hours']}h • Retention Target: {d['retention_target']} • Recovery Point: {d['recovery_point']}")
            rows=self.disaster_recovery.backups(); bt.setRowCount(len(rows))
            for r,x in enumerate(rows):
                for c,v in enumerate([x.backup_no,x.backup_type,x.integrity_status,x.file_size_mb,x.created_by,x.created_at]): bt.setItem(r,c,QTableWidgetItem(str(v or "")))
            vals=self.disaster_recovery.validations(); vt.setRowCount(len(vals))
            for r,x in enumerate(vals):
                for c,v in enumerate([x.backup_no,x.validation_status,x.integrity_result,x.table_count,x.file_size_mb,x.validated_at]): vt.setItem(r,c,QTableWidgetItem(str(v or "")))
        def do_create():
            path,res=self.disaster_recovery.create_full_backup(self.session.get("username","system")); QMessageBox.information(self,"Backup",f"{res.get('status')}\n{path}"); refresh_ui()
        def selected_backup():
            r=bt.currentRow()
            return bt.item(r,0).text() if r>=0 and bt.item(r,0) else ""
        def do_validate():
            no=selected_backup()
            if not no: return
            row=next((x for x in self.disaster_recovery.backups() if x.backup_no==no),None)
            if not row: return
            res=self.disaster_recovery.validate_backup(row.file_path,self.session.get("username","system"),row.backup_no); QMessageBox.information(self,"Validation",f"{res.get('status')} • {res.get('integrity_result','')}"); refresh_ui()
        def do_restore():
            no=selected_backup()
            if not no: return
            row=next((x for x in self.disaster_recovery.backups() if x.backup_no==no),None)
            if not row: return
            target,_=QFileDialog.getSaveFileName(self,"Restore as Copy",str(pathlib(__file__).resolve().parents[2]/"data"/f"restore_{no}.db"),"SQLite DB (*.db)")
            if not target: return
            ok,msg=self.disaster_recovery.restore_to_copy(row.file_path,target,self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"Restore",msg); refresh_ui()
        def do_snapshot():
            d=self.disaster_recovery.snapshot(self.session.get("username","system")); QMessageBox.information(self,"DR Snapshot",f"Readiness: {d['readiness_score']}%"); refresh_ui()
        def do_prune():
            removed=self.disaster_recovery.prune(self.disaster_recovery.RETENTION_TARGET,self.session.get("username","system")); QMessageBox.information(self,"Retention",f"Backupهای حذف‌شده: {removed}"); refresh_ui()
        create.clicked.connect(do_create); validate.clicked.connect(do_validate); restore.clicked.connect(do_restore); snapshot.clicked.connect(do_snapshot); prune.clicked.connect(do_prune); refresh_ui()

    def data_integrity_page(self, layout):
        can_manage=self.can("data.integrity")
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0f172a,stop:.5 #334155,stop:1 #0ea5e9);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("🗄 مرکز Data Integrity & Migration"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hl.addWidget(title)
        desc=QLabel("Schema Validation • Foreign Keys • Duplicate Detection • Migration History • Safe Reconciliation"); desc.setStyleSheet("color:#eaf7ff;font-weight:700;"); hl.addWidget(desc); layout.addWidget(hero)
        toolbar=QHBoxLayout(); scan=QPushButton("اسکن یکپارچگی"); reconcile=QPushButton("Reconcile Schema"); snapshot=QPushButton("ثبت Snapshot"); reconcile.setEnabled(can_manage); snapshot.setEnabled(can_manage); toolbar.addWidget(scan); toolbar.addWidget(reconcile); toolbar.addWidget(snapshot); toolbar.addStretch(); layout.addLayout(toolbar)
        summary=QLabel("-"); summary.setStyleSheet("background:white;border-radius:14px;padding:12px;font-weight:800;color:#334155;"); layout.addWidget(summary)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        issues_tab=QWidget(); il=QVBoxLayout(issues_tab); issues=QTableWidget(0,6); issues.setHorizontalHeaderLabels(["ID","Category","Severity","Details","Status","Detected"]); issues.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch); il.addWidget(issues); resolve=QPushButton("Resolve Issue"); resolve.setEnabled(can_manage); il.addWidget(resolve); tabs.addTab(issues_tab,"Integrity Issues")
        mig_tab=QWidget(); ml=QVBoxLayout(mig_tab); migrations=QTableWidget(0,5); migrations.setHorizontalHeaderLabels(["Migration","Type","Status","Executed By","Executed At"]); migrations.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch); ml.addWidget(migrations); tabs.addTab(mig_tab,"Migration History")
        schema_tab=QWidget(); sl=QVBoxLayout(schema_tab); schema=QTableWidget(0,3); schema.setHorizontalHeaderLabels(["Type","Object","Status"]); schema.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch); sl.addWidget(schema); tabs.addTab(schema_tab,"Schema Validation")
        def refresh_ui():
            d=self.data_integrity.scan(self.session.get("username","system")); sc=d["schema"]; summary.setText(f"Health Preview: {max(0,100-d['issue_count']*4)}% • Missing Tables: {len(sc['missing_tables'])} • Missing Columns: {len(sc['missing_columns'])} • FK Issues: {len(d['foreign_keys'])} • Duplicate Groups: {len(d['duplicates'])} • Required NULL Groups: {len(d['required_nulls'])}")
            rows=self.data_integrity.issues(); issues.setRowCount(len(rows))
            for r,x in enumerate(rows):
                for c,v in enumerate([x.id,x.category,x.severity,x.details,x.status,x.detected_at]): issues.setItem(r,c,QTableWidgetItem(str(v or "")))
            mig=self.data_integrity.migrations(); migrations.setRowCount(len(mig))
            for r,x in enumerate(mig):
                for c,v in enumerate([x.migration_no,x.migration_type,x.status,x.executed_by,x.executed_at]): migrations.setItem(r,c,QTableWidgetItem(str(v or "")))
            schema.setRowCount(0)
            for t in sc["missing_tables"]:
                rr=schema.rowCount(); schema.insertRow(rr); schema.setItem(rr,0,QTableWidgetItem("Table")); schema.setItem(rr,1,QTableWidgetItem(t)); schema.setItem(rr,2,QTableWidgetItem("Missing"))
            for x in sc["missing_columns"]:
                rr=schema.rowCount(); schema.insertRow(rr); schema.setItem(rr,0,QTableWidgetItem("Column")); schema.setItem(rr,1,QTableWidgetItem(f"{x['table']}.{x['column']}")); schema.setItem(rr,2,QTableWidgetItem("Missing"))
            if schema.rowCount()==0:
                rr=schema.rowCount(); schema.insertRow(rr); schema.setItem(rr,0,QTableWidgetItem("Schema")); schema.setItem(rr,1,QTableWidgetItem("ORM Schema")); schema.setItem(rr,2,QTableWidgetItem("OK"))
        def do_scan(): refresh_ui(); QMessageBox.information(self,"Data Integrity","اسکن یکپارچگی داده انجام شد.")
        def do_reconcile():
            result=self.data_integrity.reconcile_schema(self.session.get("username","system")); QMessageBox.information(self,"Migration",f"Schema reconciliation انجام شد. Missing Tables: {len(result['missing_tables'])}, Missing Columns: {len(result['missing_columns'])}"); refresh_ui()
        def do_snapshot():
            d=self.data_integrity.snapshot(self.session.get("username","system")); QMessageBox.information(self,"Snapshot",f"Health Score: {d['health_score']}%"); refresh_ui()
        def do_resolve():
            r=issues.currentRow()
            if r<0: return
            iid=int(issues.item(r,0).text()); ok,msg=self.data_integrity.resolve_issue(iid,self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"Integrity Issue",msg); refresh_ui()
        scan.clicked.connect(do_scan); reconcile.clicked.connect(do_reconcile); snapshot.clicked.connect(do_snapshot); resolve.clicked.connect(do_resolve); refresh_ui()

    def production_readiness_page(self, layout):
        service = getattr(self, "production_readiness", None) or ProductionReadinessService()
        self.production_readiness = service
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.5 #0f766e,stop:1 #2563eb);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("✓ Production Readiness & Release Certification"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        sub=QLabel("Final QA • Source Validation • Database Integrity • Security Permissions • Release Artifacts"); sub.setStyleSheet("color:#e0f2fe;font-weight:700;")
        hl.addWidget(title); hl.addWidget(sub); layout.addWidget(hero)
        toolbar=QHBoxLayout(); scan=QPushButton("اجرای Final QA"); export=QPushButton("خروجی JSON"); toolbar.addWidget(scan); toolbar.addWidget(export); toolbar.addStretch(); layout.addLayout(toolbar)
        score=MetricCard("Release Score","-","✓"); layout.addWidget(score)
        summary=QLabel("-"); summary.setStyleSheet("background:white;border-radius:14px;padding:14px;font-weight:800;color:#334155;"); layout.addWidget(summary)
        table=QTableWidget(0,4); table.setHorizontalHeaderLabels(["Check","Status","Details","Severity"]); table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch); layout.addWidget(table,1)
        def refresh_ui(result=None):
            result=result or service.run(); labs=score.findChildren(QLabel);
            if labs: labs[-1].setText(f"{result['score']}%")
            summary.setText(f"Status: {result['status']} • Version: {result['version']} • Phase: {result['phase']} • Checked: {result['checked_at']}")
            table.setRowCount(len(result['checks']))
            for r,x in enumerate(result['checks']):
                vals=[x['name'],"PASS" if x['ok'] else "FAIL",x['details'],x['severity']]
                for c,v in enumerate(vals): table.setItem(r,c,QTableWidgetItem(str(v)))
            return result
        def do_scan():
            result=refresh_ui(); QMessageBox.information(self,"Production QA",f"{result['status']}\nScore: {result['score']}%")
        def do_export():
            target,_=QFileDialog.getSaveFileName(self,"Export QA JSON",str(pathlib(__file__).resolve().parents[2]/"release_readiness.json"),"JSON (*.json)")
            if not target: return
            path,_res=service.export_json(target,self.session.get("username","system")); QMessageBox.information(self,"Export",f"Saved: {path}")
        scan.clicked.connect(do_scan); export.clicked.connect(do_export); refresh_ui()

    def functional_qa_page(self, layout):
        service = getattr(self, "functional_qa", None) or FunctionalQAService()
        self.functional_qa = service
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #162033,stop:.55 #6d5dfc,stop:1 #00a78f);border-radius:20px;")
        hv=QVBoxLayout(hero); title=QLabel("🧪 Final Functional QA & End-to-End Testing"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hv.addWidget(title)
        sub=QLabel("Core flows • RBAC • Database • Critical services • Dashboards • Regression smoke tests"); sub.setStyleSheet("color:#e8f7ff;font-weight:700;"); hv.addWidget(sub); layout.addWidget(hero)
        stats=QHBoxLayout(); score=QLabel("—"); score.setStyleSheet("font-size:26px;font-weight:900;color:#6d5dfc;"); status=QLabel("Not executed"); status.setStyleSheet("font-size:18px;font-weight:800;"); passed=QLabel("0 / 0");
        for lab,txt in (("Score",score),("Status",status),("Passed",passed)):
            card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e6ebf4;border-radius:16px;"); cv=QVBoxLayout(card); cv.addWidget(QLabel(lab)); cv.addWidget(txt); stats.addWidget(card)
        layout.addLayout(stats)
        bar=QHBoxLayout(); run=QPushButton("اجرای Final QA"); run.setMinimumHeight(42); export=QPushButton("ذخیره گزارش JSON"); export.setProperty("secondary",True); bar.addWidget(run); bar.addWidget(export); bar.addStretch(); layout.addLayout(bar)
        table=QTableWidget(0,5); table.setHorizontalHeaderLabels(["Area","Test","Status","Details","ms"]); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); layout.addWidget(table,1)
        def render(result):
            score.setText(f"{result['score']}%"); status.setText(result['status']); passed.setText(f"{result['passed']} / {len(result['checks'])}"); table.setRowCount(0)
            for c in result['checks']:
                r=table.rowCount(); table.insertRow(r)
                vals=[c['area'],c['title'],c['status'],c['details'],c['duration_ms']]
                for i,v in enumerate(vals): table.setItem(r,i,QTableWidgetItem(str(v)))
        def run_qa():
            try: render(service.run(self.session.get("username","system"),persist=True)); QMessageBox.information(self,"Final QA","تست عملکرد نهایی با موفقیت اجرا شد.")
            except Exception as e: QMessageBox.warning(self,"Final QA",str(e))
        def save_json():
            try:
                from json import dumps
                from pathlib import Path
                path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش QA","functional_qa.json","JSON (*.json)")
                if not path:return
                result=service.run(self.session.get("username","system"),persist=True); Path(path).write_text(dumps(result,ensure_ascii=False,indent=2),encoding="utf-8"); render(result); QMessageBox.information(self,"Final QA","گزارش ذخیره شد.")
            except Exception as e: QMessageBox.warning(self,"Final QA",str(e))
        run.clicked.connect(run_qa); export.clicked.connect(save_json)

    def stability_qa_page(self, layout):
        service = getattr(self, "stability_qa", None) or StabilityService()
        self.stability_qa = service
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.55 #0f766e,stop:1 #2563eb);border-radius:20px;")
        hv=QVBoxLayout(hero); title=QLabel("🛡 Regression Fixes & Stability Engineering"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hv.addWidget(title)
        sub=QLabel("Runtime Contracts • Transaction Safety • Service Imports • Database Integrity • Release Consistency"); sub.setStyleSheet("color:#e0f2fe;font-weight:700;"); hv.addWidget(sub); layout.addWidget(hero)
        stats=QHBoxLayout(); score=QLabel("—"); status=QLabel("Not executed"); passed=QLabel("0 / 0")
        for lab,txt in (("Score",score),("Status",status),("Passed",passed)):
            card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e6ebf4;border-radius:16px;"); cv=QVBoxLayout(card); cv.addWidget(QLabel(lab)); cv.addWidget(txt); stats.addWidget(card)
        layout.addLayout(stats)
        bar=QHBoxLayout(); run=QPushButton("اجرای Stability QA"); export=QPushButton("ذخیره JSON"); export.setProperty("secondary",True); bar.addWidget(run); bar.addWidget(export); bar.addStretch(); layout.addLayout(bar)
        table=QTableWidget(0,5); table.setHorizontalHeaderLabels(["Area","Test","Status","Details","ms"]); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); layout.addWidget(table,1)
        hint=QLabel("تست‌ها non-destructive هستند و تراکنش‌های واقعی فروش/خرید/انبار/مالی ایجاد نمی‌کنند."); hint.setStyleSheet("color:#64748b;font-weight:700;"); layout.addWidget(hint)
        def render(result):
            score.setText(f"{result['score']}%"); status.setText(result['status']); passed.setText(f"{result['passed']} / {len(result['checks'])}"); table.setRowCount(0)
            for c in result['checks']:
                r=table.rowCount(); table.insertRow(r)
                for i,v in enumerate([c['area'],c['title'],c['status'],c['details'],c['duration_ms']]): table.setItem(r,i,QTableWidgetItem(str(v)))
        def run_qa():
            try:
                result=service.run(self.session.get("username","system"),persist=True); render(result)
                QMessageBox.information(self,"Stability QA",f"{result['status']}\nScore: {result['score']}%")
            except Exception as e: QMessageBox.warning(self,"Stability QA",str(e))
        def save_json():
            try:
                from json import dumps
                path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش Stability QA","stability_qa.json","JSON (*.json)")
                if not path:return
                result=service.run(self.session.get("username","system"),persist=True); pathlib(path).write_text(dumps(result,ensure_ascii=False,indent=2),encoding="utf-8"); render(result)
            except Exception as e: QMessageBox.warning(self,"Stability QA",str(e))
        run.clicked.connect(run_qa); export.clicked.connect(save_json)

    def regression_suite_page(self, layout):
        service = getattr(self, "regression_suite", None) or RegressionTestService()
        self.regression_suite = service
        hero = QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.5 #7c3aed,stop:1 #06b6d4);border-radius:20px;")
        hv = QVBoxLayout(hero); title = QLabel("🧪 Automated Regression Test Suite"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        sub = QLabel("Core • Security • Finance • Commercial • Operations • Enterprise — Non-destructive automated checks")
        sub.setStyleSheet("color:#e0f2fe;font-weight:700;"); hv.addWidget(title); hv.addWidget(sub); layout.addWidget(hero)
        stats = QHBoxLayout(); score = QLabel("—"); status = QLabel("Not executed"); passed = QLabel("0 / 0")
        for lab, value in (("Score", score), ("Status", status), ("Passed", passed)):
            card = QFrame(); card.setStyleSheet("background:white;border:1px solid #e6ebf4;border-radius:16px;")
            cv = QVBoxLayout(card); cv.addWidget(QLabel(lab)); cv.addWidget(value); stats.addWidget(card)
        layout.addLayout(stats)
        bar = QHBoxLayout(); run = QPushButton("اجرای Regression Suite"); export = QPushButton("ذخیره JSON"); export.setProperty("secondary", True)
        bar.addWidget(run); bar.addWidget(export); bar.addStretch(); layout.addLayout(bar)
        table = QTableWidget(0, 5); table.setHorizontalHeaderLabels(["Group", "Test", "Status", "Details", "ms"]); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); layout.addWidget(table, 1)
        hint = QLabel("این تست‌ها تراکنش تجاری ایجاد نمی‌کنند؛ probeهای دیتابیس فقط خواندنی هستند و rollback می‌شوند.")
        hint.setStyleSheet("color:#64748b;font-weight:700;"); layout.addWidget(hint)
        def render(result):
            score.setText(f"{result['score']}%"); status.setText(result['status']); passed.setText(f"{result['passed']} / {len(result['checks'])}"); table.setRowCount(0)
            for check in result['checks']:
                row = table.rowCount(); table.insertRow(row)
                for col, value in enumerate([check['group'], check['title'], check['status'], check['details'], check['duration_ms']]):
                    table.setItem(row, col, QTableWidgetItem(str(value)))
        def run_suite():
            try:
                result = service.run(); render(result)
                QMessageBox.information(self, "Regression Suite", f"{result['status']}\nScore: {result['score']}%")
            except Exception as exc:
                QMessageBox.warning(self, "Regression Suite", str(exc))
        def save_json():
            try:
                from json import dumps
                path, _ = QFileDialog.getSaveFileName(self, "ذخیره گزارش Regression", "regression_suite.json", "JSON (*.json)")
                if not path: return
                result = service.run(); Path(path).write_text(dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"); render(result)
                QMessageBox.information(self, "Regression Suite", "گزارش ذخیره شد.")
            except Exception as exc:
                QMessageBox.warning(self, "Regression Suite", str(exc))
        run.clicked.connect(run_suite); export.clicked.connect(save_json)

    def module_qa_page(self, layout):
        service = getattr(self, "module_qa_service", None) or ModuleQATestService()
        self.module_qa_service = service
        hero = QFrame()
        hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.48 #0f766e,stop:1 #06b6d4);border-radius:20px;")
        hv = QVBoxLayout(hero)
        title = QLabel("▦ Automated Module-by-Module QA")
        title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        sub = QLabel("Service Import • Service Initialization • UI Contract • Module Score • JSON / CSV Reporting")
        sub.setStyleSheet("color:#e0f2fe;font-weight:700;")
        hv.addWidget(title); hv.addWidget(sub); layout.addWidget(hero)

        stats = QHBoxLayout()
        score = QLabel("—"); status = QLabel("Not executed"); passed = QLabel("0 / 0"); modules = QLabel("0"); blocked = QLabel("0")
        for label, value in (("Score", score), ("Status", status), ("Passed", passed), ("Modules", modules), ("Blocked", blocked)):
            card = QFrame(); card.setStyleSheet("background:white;border:1px solid #e6ebf4;border-radius:16px;")
            cv = QVBoxLayout(card); cv.addWidget(QLabel(label)); cv.addWidget(value); stats.addWidget(card)
        layout.addLayout(stats)

        bar = QHBoxLayout()
        run = QPushButton("اجرای QA همه ماژول‌ها")
        export_json = QPushButton("ذخیره JSON"); export_json.setProperty("secondary", True)
        export_csv = QPushButton("ذخیره CSV"); export_csv.setProperty("secondary", True)
        category = QComboBox(); category.addItems(["همه دسته‌ها", "Core", "Security", "Finance", "Commercial", "Operations", "Enterprise"])
        bar.addWidget(run); bar.addWidget(export_json); bar.addWidget(export_csv); bar.addWidget(category); bar.addStretch()
        layout.addLayout(bar)

        tabs = QTabWidget()
        table = QTableWidget(0, 6)
        table.setHorizontalHeaderLabels(["Category", "Module", "Test", "Status", "Details", "ms"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tabs.addTab(table, "جزئیات تست")
        summary = QTableWidget(0, 5)
        summary.setHorizontalHeaderLabels(["Category", "Passed", "Failed", "Blocked", "Total"])
        summary.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tabs.addTab(summary, "خلاصه دسته‌ها")
        layout.addWidget(tabs, 1)
        hint = QLabel("تست‌ها non-destructive هستند و عملیات تجاری جدید ایجاد نمی‌کنند.")
        hint.setStyleSheet("color:#64748b;font-weight:700;")
        layout.addWidget(hint)

        self._module_qa_last_result = None

        def render(result):
            self._module_qa_last_result = result
            score.setText(f"{result['score']}%"); status.setText(result['status'])
            passed.setText(f"{result['passed']} / {result['total']}"); modules.setText(str(result['module_count'])); blocked.setText(str(result.get('blocked', 0)))
            table.setRowCount(0)
            for item in result["checks"]:
                row = table.rowCount(); table.insertRow(row)
                values = [item["category"], item["module"], item["title"], item["status"], item["details"], item["duration_ms"]]
                for col, value in enumerate(values): table.setItem(row, col, QTableWidgetItem(str(value)))
            summary.setRowCount(0)
            for cat, values in sorted(result["category_summary"].items()):
                row = summary.rowCount(); summary.insertRow(row)
                for col, value in enumerate([cat, values["passed"], values["failed"], values.get("blocked", 0), values["total"]]):
                    summary.setItem(row, col, QTableWidgetItem(str(value)))

        def selected_categories():
            value = category.currentText()
            return None if value == "همه دسته‌ها" else [value]

        def run_qa():
            try:
                result = service.run(categories=selected_categories())
                render(result)
                QMessageBox.information(self, "Module QA", f"{result['status']}\nScore: {result['score']}%\nModules: {result['module_count']}")
            except Exception as exc:
                QMessageBox.warning(self, "Module QA", str(exc))

        def save_json():
            try:
                result = self._module_qa_last_result or service.run(categories=selected_categories())
                path, _ = QFileDialog.getSaveFileName(self, "ذخیره گزارش Module QA", "module_qa.json", "JSON (*.json)")
                if not path: return
                service.export_json(result, path); render(result)
                QMessageBox.information(self, "Module QA", "گزارش JSON ذخیره شد.")
            except Exception as exc:
                QMessageBox.warning(self, "Module QA", str(exc))

        def save_csv():
            try:
                result = self._module_qa_last_result or service.run(categories=selected_categories())
                path, _ = QFileDialog.getSaveFileName(self, "ذخیره گزارش Module QA", "module_qa.csv", "CSV (*.csv)")
                if not path: return
                service.export_csv(result, path); render(result)
                QMessageBox.information(self, "Module QA", "گزارش CSV ذخیره شد.")
            except Exception as exc:
                QMessageBox.warning(self, "Module QA", str(exc))

        run.clicked.connect(run_qa); export_json.clicked.connect(save_json); export_csv.clicked.connect(save_csv)

    def sandbox_e2e_page(self, layout):
        service = getattr(self, "sandbox_e2e_service", None) or SandboxE2EService()
        self.sandbox_e2e_service = service
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.5 #7c3aed,stop:1 #06b6d4);border-radius:20px;")
        hv=QVBoxLayout(hero); title=QLabel("🧪 Real Sandbox E2E Transaction Testing"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;"); hv.addWidget(title)
        sub=QLabel("تست واقعی تراکنش‌ها روی یک کپی موقت از دیتابیس؛ دیتابیس اصلی هرگز تغییر نمی‌کند."); sub.setStyleSheet("color:#e0f2fe;font-weight:700;"); hv.addWidget(sub); layout.addWidget(hero)
        bar=QHBoxLayout(); run=QPushButton("اجرای Sandbox E2E"); export=QPushButton("ذخیره JSON"); export.setProperty("secondary",True); bar.addWidget(run); bar.addWidget(export); bar.addStretch(); layout.addLayout(bar)
        status=QLabel("هنوز تستی اجرا نشده است."); status.setStyleSheet("font-weight:900;color:#334155;"); layout.addWidget(status)
        table=QTableWidget(0,3); table.setHorizontalHeaderLabels(["Test","Status","Details"]); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); table.setEditTriggers(QAbstractItemView.NoEditTriggers); layout.addWidget(table,1)
        holder={"result":None}
        def render(r):
            holder["result"]=r; table.setRowCount(0); status.setText(f"{r.get('status','-')} | Score: {r.get('score',0)}% | Passed: {r.get('passed',0)} | Failed: {r.get('failed',0)}")
            for item in r.get("checks",[]):
                row=table.rowCount(); table.insertRow(row); table.setItem(row,0,QTableWidgetItem(str(item.get("name","-")))); table.setItem(row,1,QTableWidgetItem(str(item.get("status","-")))); table.setItem(row,2,QTableWidgetItem(str(item.get("details","-"))))
        def run_qa():
            try:
                r=service.run(); render(r); QMessageBox.information(self,"Sandbox E2E",f"{r.get('status')}\nScore: {r.get('score',0)}%")
            except Exception as exc: QMessageBox.warning(self,"Sandbox E2E",str(exc))
        def export_json():
            try:
                r=holder["result"] or service.run(); path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش Sandbox E2E","sandbox_e2e.json","JSON (*.json)")
                if path: service.export_json(r,path); render(r); QMessageBox.information(self,"Sandbox E2E","گزارش JSON ذخیره شد.")
            except Exception as exc: QMessageBox.warning(self,"Sandbox E2E",str(exc))
        run.clicked.connect(run_qa); export.clicked.connect(export_json)

    def e2e_workflow_qa_page(self, layout):
        service = getattr(self, "e2e_workflow_qa_service", None) or E2EWorkflowService()
        self.e2e_workflow_qa_service = service
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.48 #4338ca,stop:1 #06b6d4);border-radius:20px;")
        hv=QVBoxLayout(hero); title=QLabel("🔗 End-to-End Business Workflow QA"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        sub=QLabel("Cross-Module Contracts • Database Prerequisites • Customer-to-Cash • Procure-to-Pay • Manufacturing • Field Service"); sub.setStyleSheet("color:#e0f2fe;font-weight:700;")
        hv.addWidget(title); hv.addWidget(sub); layout.addWidget(hero)
        stats=QHBoxLayout(); score=QLabel("—"); status=QLabel("Not executed"); workflows=QLabel("0"); passed=QLabel("0"); blocked=QLabel("0")
        for label,value in (("Score",score),("Status",status),("Workflows",workflows),("Passed Steps",passed),("Blocked",blocked)):
            card=QFrame(); card.setStyleSheet("background:white;border:1px solid #e6ebf4;border-radius:16px;"); cv=QVBoxLayout(card); cv.addWidget(QLabel(label)); cv.addWidget(value); stats.addWidget(card)
        layout.addLayout(stats)
        bar=QHBoxLayout(); run=QPushButton("اجرای E2E QA"); export=QPushButton("ذخیره JSON"); export.setProperty("secondary",True); bar.addWidget(run); bar.addWidget(export); bar.addStretch(); layout.addLayout(bar)
        tabs=QTabWidget(); wf_table=QTableWidget(0,4); wf_table.setHorizontalHeaderLabels(["Code","Workflow","Category","Status"]); wf_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); tabs.addTab(wf_table,"Workflowها")
        detail=QTableWidget(0,5); detail.setHorizontalHeaderLabels(["Workflow","Step","Status","Details","ms"]); detail.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); tabs.addTab(detail,"جزئیات"); layout.addWidget(tabs,1)
        hint=QLabel("این QA غیرمخرب است؛ تراکنش تجاری جدید ایجاد، ویرایش یا حذف نمی‌شود و فقط قراردادها و پیش‌نیازهای زنجیره‌ای را بررسی می‌کند."); hint.setStyleSheet("color:#64748b;font-weight:700;"); layout.addWidget(hint)
        self._e2e_workflow_last_result=None
        def render(result):
            self._e2e_workflow_last_result=result; score.setText(f"{result['score']}%"); status.setText(result['status']); workflows.setText(str(result['workflow_count'])); passed.setText(str(result['passed_steps'])); blocked.setText(str(result['blocked_steps']))
            wf_table.setRowCount(0); detail.setRowCount(0)
            for wf in result['workflows']:
                r=wf_table.rowCount(); wf_table.insertRow(r)
                for c,v in enumerate([wf['code'],wf['name'],wf['category'],wf['status']]): wf_table.setItem(r,c,QTableWidgetItem(str(v)))
                for ch in wf['checks']:
                    r=detail.rowCount(); detail.insertRow(r)
                    for c,v in enumerate([wf['code'],ch['label'],ch['status'],ch['details'],ch.get('duration_ms',0)]): detail.setItem(r,c,QTableWidgetItem(str(v)))
        def run_qa():
            try:
                result=service.run(); render(result); QMessageBox.information(self,"E2E Workflow QA",f"{result['status']}\nScore: {result['score']}%\nWorkflows: {result['workflow_count']}")
            except Exception as exc: QMessageBox.warning(self,"E2E Workflow QA",str(exc))
        def save_json():
            try:
                result=self._e2e_workflow_last_result or service.run(); path,_=QFileDialog.getSaveFileName(self,"ذخیره گزارش E2E Workflow","e2e_workflow_qa.json","JSON (*.json)")
                if not path:return
                service.export_json(result,path); render(result); QMessageBox.information(self,"E2E Workflow QA","گزارش JSON ذخیره شد.")
            except Exception as exc: QMessageBox.warning(self,"E2E Workflow QA",str(exc))
        run.clicked.connect(run_qa); export.clicked.connect(save_json)

    def security_performance_page(self, layout):
        service = getattr(self, "security_performance", None) or SecurityPerformanceService()
        self.security_performance = service
        hero=QFrame(); hero.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #111827,stop:.55 #7c3aed,stop:1 #0ea5e9);border-radius:20px;")
        hl=QVBoxLayout(hero); hl.setContentsMargins(24,18,24,18)
        title=QLabel("⚡ Security Testing & Performance Optimization"); title.setStyleSheet("color:white;font-size:25px;font-weight:900;")
        sub=QLabel("RBAC Security • Account Controls • Database Indexing • Slow Operations • SQLite Optimization"); sub.setStyleSheet("color:#e0f2fe;font-weight:700;")
        hl.addWidget(title); hl.addWidget(sub); layout.addWidget(hero)
        toolbar=QHBoxLayout(); scan=QPushButton("اسکن امنیت"); perf=QPushButton("تحلیل Performance"); indexes=QPushButton("بررسی Indexها"); optimize=QPushButton("بهینه‌سازی و Indexها"); snapshot=QPushButton("ثبت Snapshot")
        for w in [scan,perf,indexes,optimize,snapshot]: toolbar.addWidget(w)
        toolbar.addStretch(); layout.addLayout(toolbar)
        grid=QGridLayout(); layout.addLayout(grid)
        cards=[]
        for i,(title_txt,icon) in enumerate([("Security Score","🔐"),("Findings","⚠"),("Slow Ops","⏱"),("Missing Indexes","▦")]):
            card=MetricCard(title_txt,"-",icon); grid.addWidget(card,0,i); cards.append(card)
        tabs=QTabWidget(); layout.addWidget(tabs,1)
        sec=QTableWidget(0,3); sec.setHorizontalHeaderLabels(["Severity","Code","Finding"]); sec.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); tabs.addTab(sec,"Security Findings")
        pt=QTableWidget(0,5); pt.setHorizontalHeaderLabels(["Metric","Count","Avg ms","Max ms","Slow"]); pt.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); tabs.addTab(pt,"Performance")
        it=QTableWidget(0,4); it.setHorizontalHeaderLabels(["Index","Table","Columns","Status"]); it.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); tabs.addTab(it,"Database Indexes")
        summary=QLabel("-"); summary.setWordWrap(True); summary.setStyleSheet("background:white;border-radius:14px;padding:14px;font-weight:800;color:#334155;"); layout.addWidget(summary)
        def set_cards(d):
            vals=[d.get("security_score",0),len(d.get("findings",[])),d.get("slow",0),d.get("missing_indexes",0)]
            for card,val in zip(cards,vals):
                labels=card.findChildren(QLabel)
                if labels: labels[-1].setText(str(val)+("%" if card is cards[0] else ""))
        def refresh_ui():
            d=service.snapshot(self.session.get("username","system")); set_cards(d)
            sec.setRowCount(len(d["findings"]))
            for r,(sev,code,msg) in enumerate(d["findings"]):
                for c,v in enumerate([sev,code,msg]): sec.setItem(r,c,QTableWidgetItem(str(v)))
            pt.setRowCount(len(d["performance"]))
            for r,x in enumerate(d["performance"]):
                for c,v in enumerate([x["metric"],x["count"],x["avg_ms"],x["max_ms"],x["slow"]]): pt.setItem(r,c,QTableWidgetItem(str(v)))
            it.setRowCount(len(d["indexes"]))
            for r,x in enumerate(d["indexes"]):
                for c,v in enumerate([x["name"],x["table"],x["columns"],x["status"]]): it.setItem(r,c,QTableWidgetItem(str(v)))
            summary.setText(f"Security Score: {d['security_score']}%  •  Findings: {len(d['findings'])}  •  Slow operations: {d['slow']}  •  Missing indexes: {d['missing_indexes']}")
        scan.clicked.connect(refresh_ui); perf.clicked.connect(refresh_ui); indexes.clicked.connect(refresh_ui)
        def do_optimize():
            created=service.optimize(self.session.get("username","system")); QMessageBox.information(self,"Optimization",f"تعداد Index ایجادشده: {created}"); refresh_ui()
        def do_snapshot():
            d=service.snapshot(self.session.get("username","system")); QMessageBox.information(self,"Snapshot",f"Security Score: {d['security_score']}%"); refresh_ui()
        optimize.clicked.connect(do_optimize); snapshot.clicked.connect(do_snapshot); refresh_ui()

    def sales_marketing_page(self, layout):
        tabs = QTabWidget(); layout.addWidget(tabs)
        campaign = QWidget(); cl = QVBoxLayout(campaign); f = QGridLayout()
        self.sm_campaign_name=QLineEdit(); self.sm_campaign_name.setPlaceholderText("نام کمپین")
        self.sm_campaign_channel=QComboBox(); self.sm_campaign_channel.addItems(["دیجیتال","ایمیل","شبکه اجتماعی","نمایشگاه","تماس مستقیم","سایر"])
        self.sm_campaign_budget=QLineEdit(); self.sm_campaign_budget.setPlaceholderText("بودجه")
        self.sm_campaign_target=QLineEdit(); self.sm_campaign_target.setPlaceholderText("هدف فروش")
        for i,(lab,w) in enumerate([("کمپین",self.sm_campaign_name),("کانال",self.sm_campaign_channel),("بودجه",self.sm_campaign_budget),("هدف فروش",self.sm_campaign_target)]):
            f.addWidget(QLabel(lab),i//2,(i%2)*2); f.addWidget(w,i//2,(i%2)*2+1)
        cl.addLayout(f); b=QPushButton("ثبت کمپین"); b.clicked.connect(self.sm_add_campaign); cl.addWidget(b)
        self.sm_campaign_table=QTableWidget(0,7); self.sm_campaign_table.setHorizontalHeaderLabels(["شناسه","نام","کانال","بودجه","هدف","سرنخ","فروش"])
        self.sm_campaign_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); cl.addWidget(self.sm_campaign_table,1)
        tabs.addTab(campaign,"کمپین‌های بازاریابی")

        quote=QWidget(); ql=QVBoxLayout(quote); qf=QGridLayout()
        self.sm_quote_title=QLineEdit(); self.sm_quote_title.setPlaceholderText("عنوان پیشنهاد قیمت")
        self.sm_quote_partner=QLineEdit(); self.sm_quote_partner.setPlaceholderText("مشتری / شرکت")
        self.sm_quote_amount=QLineEdit(); self.sm_quote_amount.setPlaceholderText("مبلغ")
        self.sm_quote_status=QComboBox(); self.sm_quote_status.addItems(["پیش‌نویس","ارسال‌شده","در مذاکره","پذیرفته‌شده","ردشده"])
        for i,(lab,w) in enumerate([("عنوان",self.sm_quote_title),("مشتری",self.sm_quote_partner),("مبلغ",self.sm_quote_amount),("وضعیت",self.sm_quote_status)]):
            qf.addWidget(QLabel(lab),i//2,(i%2)*2); qf.addWidget(w,i//2,(i%2)*2+1)
        ql.addLayout(qf); qb=QPushButton("ثبت پیشنهاد قیمت"); qb.clicked.connect(self.sm_add_quote); ql.addWidget(qb)
        self.sm_quote_table=QTableWidget(0,6); self.sm_quote_table.setHorizontalHeaderLabels(["شناسه","عنوان","مشتری","مبلغ","وضعیت","تاریخ"])
        self.sm_quote_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); ql.addWidget(self.sm_quote_table,1)
        tabs.addTab(quote,"پیشنهادهای قیمت")

        forecast=QWidget(); fl=QVBoxLayout(forecast)
        self.sm_forecast_table=QTableWidget(0,6); self.sm_forecast_table.setHorizontalHeaderLabels(["ماه","پیش‌بینی فروش","فروش واقعی","اختلاف","نرخ تحقق","وضعیت"])
        self.sm_forecast_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        fl.addWidget(QLabel("پیش‌بینی فروش بر اساس داده‌های ثبت‌شده در سیستم")); fl.addWidget(self.sm_forecast_table,1)
        refresh=QPushButton("به‌روزرسانی پیش‌بینی"); refresh.clicked.connect(self.refresh_sm_forecast); fl.addWidget(refresh)
        tabs.addTab(forecast,"پیش‌بینی فروش")
        self.refresh_sm_campaigns(); self.refresh_sm_quotes(); self.refresh_sm_forecast()

    def sm_add_campaign(self):
        try: budget=int((self.sm_campaign_budget.text() or "0").replace(",","")); target=int((self.sm_campaign_target.text() or "0").replace(",",""))
        except ValueError: return QMessageBox.warning(self,"فروش","بودجه و هدف فروش باید عددی باشند.")
        ok,msg=self.sales_marketing.create_campaign(self.sm_campaign_name.text(),self.sm_campaign_channel.currentText(),budget,target)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"فروش",msg)
        if ok: self.refresh_sm_campaigns()

    def refresh_sm_campaigns(self):
        if not hasattr(self,"sm_campaign_table"): return
        rows=self.sales_marketing.list_campaigns(); self.sm_campaign_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            for c,v in enumerate([x.id,x.name,x.channel,f"{x.budget:,}",f"{x.target_sales:,}",x.lead_count,x.sales_amount]):
                self.sm_campaign_table.setItem(r,c,QTableWidgetItem(str(v or "")))

    def sm_add_quote(self):
        try: amount=int((self.sm_quote_amount.text() or "0").replace(",",""))
        except ValueError: return QMessageBox.warning(self,"فروش","مبلغ باید عددی باشد.")
        ok,msg=self.sales_marketing.create_quote(self.sm_quote_title.text(),self.sm_quote_partner.text(),amount,self.sm_quote_status.currentText())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"فروش",msg)
        if ok: self.refresh_sm_quotes()

    def refresh_sm_quotes(self):
        if not hasattr(self,"sm_quote_table"): return
        rows=self.sales_marketing.list_quotes(); self.sm_quote_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            for c,v in enumerate([x.id,x.title,x.partner_name,f"{x.amount:,}",x.status,x.created_at]):
                self.sm_quote_table.setItem(r,c,QTableWidgetItem(str(v or "")))

    def refresh_sm_forecast(self):
        if not hasattr(self,"sm_forecast_table"): return
        rows=self.sales_marketing.forecast(); self.sm_forecast_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            for c,v in enumerate([x.month,f"{x.forecast:,}",f"{x.actual:,}",f"{x.variance:,}",f"{x.attainment:.1f}%",x.status]):
                self.sm_forecast_table.setItem(r,c,QTableWidgetItem(str(v)))
    def field_service_page(self, layout):
        stats = self.field_service.summary()
        cards = QHBoxLayout()
        for label, value in [
            ("کل درخواست‌ها", stats["total"]), ("باز / در جریان", stats["open"]),
            ("عبور از SLA", stats["overdue"]), ("Work Order فعال", stats["active_wo"]),
            ("هزینه خدمات (ریال)", f'{stats["cost"]:,}')
        ]:
            card = QFrame(); card.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:8px;")
            box = QVBoxLayout(card); t = QLabel(label); t.setStyleSheet("color:#73809b;")
            v = QLabel(str(value)); v.setStyleSheet("font-size:19px;font-weight:900;color:#273451;")
            box.addWidget(t); box.addWidget(v); cards.addWidget(card)
        layout.addLayout(cards)

        tabs = QTabWidget(); layout.addWidget(tabs, 1)
        req_tab = QWidget(); req_layout = QVBoxLayout(req_tab)
        if self.can("service.manage"):
            form = QFrame(); form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:10px;")
            grid = QGridLayout(form)
            self.fs_customer = QComboBox()
            for c in self.field_service.customers(): self.fs_customer.addItem(f"{c.name} | {c.code}", c.id)
            self.fs_title = QLineEdit(); self.fs_title.setPlaceholderText("عنوان درخواست خدمات")
            self.fs_desc = QLineEdit(); self.fs_desc.setPlaceholderText("شرح مشکل / درخواست مشتری")
            self.fs_priority = QComboBox()
            for label, value in [("کم","Low"),("عادی","Normal"),("زیاد","High"),("بحرانی","Critical")]: self.fs_priority.addItem(label,value)
            self.fs_channel = QComboBox()
            for x in ["Portal","Phone","Email","CRM","In Person"]: self.fs_channel.addItem(x,x)
            self.fs_assigned = QLineEdit(); self.fs_assigned.setPlaceholderText("تکنسین / مسئول")
            self.fs_sla = QLineEdit("72")
            fields=[("مشتری",self.fs_customer),("عنوان",self.fs_title),("شرح",self.fs_desc),("اولویت",self.fs_priority),
                    ("کانال",self.fs_channel),("مسئول",self.fs_assigned),("SLA ساعت",self.fs_sla)]
            for i,(lab,w) in enumerate(fields): grid.addWidget(QLabel(lab),i//4*2,i%4); grid.addWidget(w,i//4*2+1,i%4)
            save=QPushButton("ثبت درخواست خدمات"); save.clicked.connect(self.fs_create_request); grid.addWidget(save,4,0,1,2)
            req_layout.addWidget(form)
        self.fs_req_table=QTableWidget(); self.fs_req_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.fs_req_table.setColumnCount(9); self.fs_req_table.setHorizontalHeaderLabels(["شناسه","شماره","مشتری","عنوان","اولویت","وضعیت","مسئول","سررسید SLA","گارانتی"])
        req_layout.addWidget(self.fs_req_table,1)
        actions=QHBoxLayout()
        if self.can("service.manage"):
            status=QComboBox()
            for x in self.field_service.REQUEST_STATUSES: status.addItem(x,x)
            self.fs_status=status
            upd=QPushButton("تغییر وضعیت"); upd.clicked.connect(self.fs_update_status); actions.addWidget(status); actions.addWidget(upd)
            wo=QPushButton("ایجاد Work Order"); wo.clicked.connect(self.fs_create_work_order); actions.addWidget(wo)
            refresh=QPushButton("تازه‌سازی"); refresh.setProperty("secondary",True); refresh.clicked.connect(self.refresh_field_service); actions.addWidget(refresh)
        req_layout.addLayout(actions); tabs.addTab(req_tab,"درخواست‌های خدمات")

        wo_tab=QWidget(); wo_layout=QVBoxLayout(wo_tab)
        self.fs_wo_table=QTableWidget(); self.fs_wo_table.setSelectionBehavior(QTableWidget.SelectRows); self.fs_wo_table.setColumnCount(9)
        self.fs_wo_table.setHorizontalHeaderLabels(["شناسه","Work Order","درخواست","مشتری","تکنسین","تاریخ","وضعیت","هزینه کار","هزینه قطعات"])
        wo_layout.addWidget(self.fs_wo_table,1)
        if self.can("service.manage"):
            row=QHBoxLayout(); self.fs_part=QLineEdit(); self.fs_part.setPlaceholderText("نام قطعه"); self.fs_qty=QLineEdit("1"); self.fs_unit=QLineEdit("0"); self.fs_labor=QLineEdit("0"); self.fs_resolution=QLineEdit(); self.fs_resolution.setPlaceholderText("نتیجه / شرح حل مشکل")
            addp=QPushButton("ثبت قطعه"); addp.clicked.connect(self.fs_add_part); complete=QPushButton("تکمیل Work Order"); complete.clicked.connect(self.fs_complete_wo)
            for w in [self.fs_part,self.fs_qty,self.fs_unit,self.fs_labor,self.fs_resolution]: row.addWidget(w)
            row.addWidget(addp); row.addWidget(complete); wo_layout.addLayout(row)
        tabs.addTab(wo_tab,"Work Orders و هزینه خدمات")

        warranty_tab=QWidget(); wl=QVBoxLayout(warranty_tab)
        if self.can("service.manage"):
            form=QFrame(); form.setStyleSheet("background:white;border:1px solid #e7ebf4;border-radius:14px;padding:10px;"); grid=QGridLayout(form)
            self.fs_w_customer=QComboBox()
            for c in self.field_service.customers(): self.fs_w_customer.addItem(f"{c.name} | {c.code}", c.id)
            self.fs_w_product=QLineEdit(); self.fs_w_serial=QLineEdit(); self.fs_w_start=QLineEdit(datetime.now().strftime("%Y-%m-%d")); self.fs_w_end=QLineEdit(datetime.now().strftime("%Y-%m-%d")); self.fs_w_coverage=QLineEdit()
            vals=[("مشتری",self.fs_w_customer),("محصول",self.fs_w_product),("سریال",self.fs_w_serial),("شروع",self.fs_w_start),("پایان",self.fs_w_end),("پوشش",self.fs_w_coverage)]
            for i,(lab,w) in enumerate(vals): grid.addWidget(QLabel(lab),i//3*2,i%3); grid.addWidget(w,i//3*2+1,i%3)
            b=QPushButton("ثبت گارانتی"); b.clicked.connect(self.fs_create_warranty); grid.addWidget(b,4,0,1,2); wl.addWidget(form)
        self.fs_w_table=QTableWidget(); self.fs_w_table.setColumnCount(8); self.fs_w_table.setHorizontalHeaderLabels(["شناسه","مشتری","محصول","سریال","شروع","پایان","وضعیت","پوشش"]); wl.addWidget(self.fs_w_table,1)
        tabs.addTab(warranty_tab,"گارانتی")
        self.refresh_field_service()

    def _fs_selected_request_id(self):
        r=self.fs_req_table.currentRow(); return self._fs_req_ids[r] if 0<=r<len(getattr(self,"_fs_req_ids",[])) else None
    def _fs_selected_wo_id(self):
        r=self.fs_wo_table.currentRow(); return self._fs_wo_ids[r] if 0<=r<len(getattr(self,"_fs_wo_ids",[])) else None
    def refresh_field_service(self):
        reqs=self.field_service.requests(); self._fs_req_ids=[x.id for x in reqs]; self.fs_req_table.setRowCount(len(reqs))
        for r,x in enumerate(reqs):
            vals=[x.id,x.request_no,x.customer_name,x.title,x.priority,x.status,x.assigned_to,x.sla_due_at.strftime("%Y-%m-%d %H:%M") if x.sla_due_at else "-", "بله" if x.warranty_id else "خیر"]
            for c,v in enumerate(vals): self.fs_req_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.fs_req_table.resizeColumnsToContents()
        wos=self.field_service.work_orders(); self._fs_wo_ids=[x.id for x in wos]; self.fs_wo_table.setRowCount(len(wos))
        for r,x in enumerate(wos):
            vals=[x.id,x.work_order_no,x.request_no,x.customer_name,x.technician,x.scheduled_date,x.status,f"{int(x.labor_cost or 0):,}",f"{int(x.parts_cost or 0):,}"]
            for c,v in enumerate(vals): self.fs_wo_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.fs_wo_table.resizeColumnsToContents()
        ws=self.field_service.warranties(); self.fs_w_table.setRowCount(len(ws))
        cmap={c.id:c.name for c in self.field_service.customers()}
        for r,x in enumerate(ws):
            vals=[x.id,cmap.get(x.customer_id,x.customer_id),x.product_name,x.serial_no,x.start_date,x.end_date,x.status,x.coverage]
            for c,v in enumerate(vals): self.fs_w_table.setItem(r,c,QTableWidgetItem(str(v)))
        self.fs_w_table.resizeColumnsToContents()

    def fs_create_request(self):
        if self.fs_customer.count()==0: return QMessageBox.warning(self,"خدمات","ابتدا مشتری ثبت کنید.")
        ok,msg=self.field_service.create_request(self.fs_customer.currentData(),self.fs_title.text(),self.fs_desc.text(),self.fs_priority.currentData(),self.fs_channel.currentData(),self.fs_assigned.text(),self.session.get("username","system"),self.fs_sla.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"خدمات پس از فروش",msg); self.refresh_field_service()
    def fs_update_status(self):
        rid=self._fs_selected_request_id()
        if not rid: return QMessageBox.warning(self,"خدمات","یک درخواست را انتخاب کنید.")
        ok,msg=self.field_service.update_request_status(rid,self.fs_status.currentData(),self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"خدمات",msg); self.refresh_field_service()
    def fs_create_work_order(self):
        rid=self._fs_selected_request_id()
        if not rid: return QMessageBox.warning(self,"Work Order","ابتدا درخواست را انتخاب کنید.")
        tech,ok=QInputDialog.getText(self,"Work Order","نام تکنسین:")
        if not ok: return
        date,ok=QInputDialog.getText(self,"Work Order","تاریخ برنامه‌ریزی YYYY-MM-DD:",text=datetime.now().strftime("%Y-%m-%d"))
        if not ok: return
        ok,msg=self.field_service.create_work_order(rid,tech,date,self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"Work Order",msg); self.refresh_field_service()
    def fs_add_part(self):
        wid=self._fs_selected_wo_id()
        if not wid: return QMessageBox.warning(self,"قطعه","یک Work Order را انتخاب کنید.")
        ok,msg=self.field_service.add_part(wid,self.fs_part.text(),self.fs_qty.text(),self.fs_unit.text(),self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"قطعه",msg); self.refresh_field_service()
    def fs_complete_wo(self):
        wid=self._fs_selected_wo_id()
        if not wid: return QMessageBox.warning(self,"Work Order","یک Work Order را انتخاب کنید.")
        ok,msg=self.field_service.complete_work_order(wid,self.fs_resolution.text(),self.fs_labor.text(),self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"Work Order",msg); self.refresh_field_service()
    def fs_create_warranty(self):
        if self.fs_w_customer.count()==0: return QMessageBox.warning(self,"گارانتی","ابتدا مشتری ثبت کنید.")
        ok,msg=self.field_service.create_warranty(self.fs_w_customer.currentData(),self.fs_w_product.text(),self.fs_w_serial.text(),self.fs_w_start.text(),self.fs_w_end.text(),self.fs_w_coverage.text(),self.session.get("username","system")); (QMessageBox.information if ok else QMessageBox.warning)(self,"گارانتی",msg); self.refresh_field_service()

    def crm_page(self, layout):
        tabs = QTabWidget()
        layout.addWidget(tabs)

        dashboard_tab = QWidget()
        dashboard_layout = QVBoxLayout(dashboard_tab)
        intro = QLabel("نمای کلی قیف فروش، پیگیری‌ها و خدمات مشتریان")
        intro.setStyleSheet("color:#65728b;font-size:13px;font-weight:700;padding:8px;")
        dashboard_layout.addWidget(intro)
        self.crm_kpi_table = QTableWidget(1, 7)
        self.crm_kpi_table.setHorizontalHeaderLabels([
            "کل سرنخ‌ها", "قیف فروش (ریال)", "فروش برنده (ریال)",
            "نرخ تبدیل", "سرنخ برنده", "پیگیری معوق", "درخواست باز"])
        self.crm_kpi_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.crm_kpi_table.verticalHeader().setVisible(False)
        dashboard_layout.addWidget(self.crm_kpi_table)
        dashboard_layout.addWidget(QLabel("پیگیری‌های معوق"))
        self.crm_overdue_table = QTableWidget(0, 6)
        self.crm_overdue_table.setHorizontalHeaderLabels(["شناسه", "سرنخ", "نوع", "موضوع", "موعد", "شرح"])
        self.crm_overdue_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        dashboard_layout.addWidget(self.crm_overdue_table, 1)
        refresh_dashboard = QPushButton("به‌روزرسانی داشبورد CRM")
        refresh_dashboard.clicked.connect(self.refresh_crm_dashboard)
        dashboard_layout.addWidget(refresh_dashboard)
        tabs.addTab(dashboard_tab, "داشبورد CRM")

        customer360_tab = QWidget()
        customer360_layout = QVBoxLayout(customer360_tab)
        customer360_layout.addWidget(QLabel("پرونده 360 مشتری؛ ارتباطات، فروش، قراردادها و پروژه‌ها"))
        c360_top = QHBoxLayout()
        self.crm_360_search = QLineEdit()
        self.crm_360_search.setPlaceholderText("نام مشتری، کد، تلفن یا ایمیل...")
        c360_btn = QPushButton("نمایش پرونده 360")
        c360_btn.clicked.connect(self.crm_load_customer_360)
        c360_top.addWidget(self.crm_360_search, 1)
        c360_top.addWidget(c360_btn)
        customer360_layout.addLayout(c360_top)
        self.crm_360_summary = QLabel("برای شروع، یک مشتری یا سرنخ را جستجو کنید.")
        self.crm_360_summary.setStyleSheet("font-weight:700;color:#4b5872;padding:8px;")
        customer360_layout.addWidget(self.crm_360_summary)
        self.crm_360_table = QTableWidget(0, 5)
        self.crm_360_table.setHorizontalHeaderLabels(["نوع", "شناسه", "عنوان / نام", "وضعیت", "مبلغ / موعد"])
        self.crm_360_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        customer360_layout.addWidget(self.crm_360_table, 1)
        tabs.addTab(customer360_tab, "پرونده 360")

        sales_tab = QWidget()
        sales_layout = QVBoxLayout(sales_tab)
        sales_layout.addWidget(QLabel("اتصال مستقیم CRM به چرخه فروش و پیشنهاد قیمت"))
        sales_form = QGridLayout()
        self.crm_sales_title = QLineEdit()
        self.crm_sales_title.setPlaceholderText("عنوان پیشنهاد فروش")
        self.crm_sales_amount = QLineEdit()
        self.crm_sales_amount.setPlaceholderText("مبلغ پیشنهاد (ریال)")
        self.crm_sales_notes = QLineEdit()
        self.crm_sales_notes.setPlaceholderText("توضیحات پیشنهاد")
        sales_form.addWidget(QLabel("عنوان"), 0, 0)
        sales_form.addWidget(self.crm_sales_title, 0, 1)
        sales_form.addWidget(QLabel("مبلغ"), 0, 2)
        sales_form.addWidget(self.crm_sales_amount, 0, 3)
        sales_form.addWidget(QLabel("توضیحات"), 1, 0)
        sales_form.addWidget(self.crm_sales_notes, 1, 1, 1, 3)
        sales_layout.addLayout(sales_form)
        self.crm_sales_summary = QLabel("یک سرنخ انتخاب کنید تا وضعیت فروش آن نمایش داده شود.")
        self.crm_sales_summary.setStyleSheet("font-weight:700;color:#4b5872;padding:8px;")
        sales_layout.addWidget(self.crm_sales_summary)
        sales_actions = QHBoxLayout()
        quote_btn = QPushButton("ایجاد پیشنهاد فروش برای سرنخ")
        quote_btn.setEnabled(self.can("crm.manage"))
        quote_btn.clicked.connect(self.crm_create_sales_quote)
        sales_refresh_btn = QPushButton("به‌روزرسانی وضعیت فروش")
        sales_refresh_btn.clicked.connect(self.refresh_crm_sales_summary)
        sales_actions.addWidget(quote_btn)
        sales_actions.addWidget(sales_refresh_btn)
        sales_layout.addLayout(sales_actions)
        tabs.addTab(sales_tab, "یکپارچگی فروش")

        leads_tab = QWidget()
        leads_layout = QVBoxLayout(leads_tab)
        intro = QLabel("سرنخ‌ها، فرصت‌های فروش و پیگیری ارتباط با مشتریان در یک فضای یکپارچه")
        intro.setStyleSheet("color:#65728b;font-size:13px;font-weight:700;padding:8px;")
        leads_layout.addWidget(intro)

        form = QGridLayout()
        self.crm_name = QLineEdit(); self.crm_name.setPlaceholderText("نام شخص / شرکت")
        self.crm_company = QLineEdit(); self.crm_company.setPlaceholderText("نام سازمان")
        self.crm_phone = QLineEdit(); self.crm_phone.setPlaceholderText("شماره تماس")
        self.crm_email = QLineEdit(); self.crm_email.setPlaceholderText("ایمیل")
        self.crm_source = QComboBox()
        self.crm_source.addItems(["وب‌سایت", "معرفی", "تماس ورودی", "شبکه اجتماعی", "نمایشگاه", "سایر"])
        self.crm_stage = QComboBox()
        self.crm_stage.addItems(["جدید", "تماس اولیه", "نیازسنجی", "پیشنهاد قیمت", "مذاکره", "برنده", "از دست رفته"])
        self.crm_value = QLineEdit(); self.crm_value.setPlaceholderText("ارزش احتمالی (ریال)")
        self.crm_owner = QLineEdit(self.session.get("username", "")); self.crm_owner.setPlaceholderText("مسئول پیگیری")
        self.crm_score = QComboBox(); self.crm_score.addItems(["سرد", "معمولی", "گرم", "داغ"])
        fields = [
            ("نام مخاطب", self.crm_name), ("سازمان", self.crm_company),
            ("تلفن", self.crm_phone), ("ایمیل", self.crm_email),
            ("منبع", self.crm_source), ("مرحله فروش", self.crm_stage),
            ("ارزش احتمالی", self.crm_value), ("مسئول", self.crm_owner),
            ("امتیاز سرنخ", self.crm_score)
        ]
        for idx, (label, widget) in enumerate(fields):
            form.addWidget(QLabel(label), idx // 3 * 2, idx % 3)
            form.addWidget(widget, idx // 3 * 2 + 1, idx % 3)
        leads_layout.addLayout(form)
        add_lead = QPushButton("ثبت سرنخ جدید")
        add_lead.setEnabled(self.can("crm.manage"))
        add_lead.clicked.connect(self.crm_create_lead)
        leads_layout.addWidget(add_lead)

        self.crm_search = QLineEdit(); self.crm_search.setPlaceholderText("جستجو در نام، سازمان، تلفن و مرحله فروش…")
        self.crm_search.textChanged.connect(self.refresh_crm_leads)
        leads_layout.addWidget(self.crm_search)
        self.crm_leads_table = QTableWidget(0, 9)
        self.crm_leads_table.setHorizontalHeaderLabels(
            ["شناسه", "مخاطب", "سازمان", "تلفن", "منبع", "مرحله", "ارزش", "امتیاز", "مسئول"])
        self.crm_leads_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.crm_leads_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.crm_leads_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        leads_layout.addWidget(self.crm_leads_table, 1)
        lead_actions = QHBoxLayout()
        self.crm_next_stage = QComboBox()
        self.crm_next_stage.addItems(["جدید", "تماس اولیه", "نیازسنجی", "پیشنهاد قیمت", "مذاکره", "برنده", "از دست رفته"])
        stage_btn = QPushButton("به‌روزرسانی مرحله")
        stage_btn.setEnabled(self.can("crm.manage"))
        stage_btn.clicked.connect(self.crm_update_stage)
        convert_btn = QPushButton("تبدیل به مشتری")
        convert_btn.setEnabled(self.can("crm.manage"))
        convert_btn.clicked.connect(self.crm_convert_lead)
        score_btn = QPushButton("امتیازدهی خودکار")
        score_btn.setEnabled(self.can("crm.manage"))
        score_btn.clicked.connect(self.crm_auto_score)
        lead_actions.addWidget(self.crm_next_stage); lead_actions.addWidget(stage_btn)
        lead_actions.addWidget(convert_btn); lead_actions.addWidget(score_btn)
        leads_layout.addLayout(lead_actions)
        tabs.addTab(leads_tab, "سرنخ‌ها و فرصت‌های فروش")

        activity_tab = QWidget()
        activity_layout = QVBoxLayout(activity_tab)
        activity_form = QGridLayout()
        self.crm_activity_type = QComboBox()
        self.crm_activity_type.addItems(["تماس تلفنی", "جلسه", "ایمیل", "پیام", "یادداشت"])
        self.crm_activity_subject = QLineEdit(); self.crm_activity_subject.setPlaceholderText("موضوع پیگیری")
        self.crm_activity_due = QLineEdit(); self.crm_activity_due.setPlaceholderText("موعد پیگیری: YYYY-MM-DD")
        self.crm_activity_note = QLineEdit(); self.crm_activity_note.setPlaceholderText("شرح و نتیجه")
        activity_form.addWidget(QLabel("نوع"), 0, 0); activity_form.addWidget(self.crm_activity_type, 0, 1)
        activity_form.addWidget(QLabel("موضوع"), 0, 2); activity_form.addWidget(self.crm_activity_subject, 0, 3)
        activity_form.addWidget(QLabel("موعد"), 1, 0); activity_form.addWidget(self.crm_activity_due, 1, 1)
        activity_form.addWidget(QLabel("شرح"), 1, 2); activity_form.addWidget(self.crm_activity_note, 1, 3)
        activity_layout.addLayout(activity_form)
        add_activity = QPushButton("ثبت پیگیری برای سرنخ انتخاب‌شده")
        add_activity.setEnabled(self.can("crm.manage"))
        add_activity.clicked.connect(self.crm_add_activity)
        activity_layout.addWidget(add_activity)
        self.crm_activities_table = QTableWidget(0, 6)
        self.crm_activities_table.setHorizontalHeaderLabels(["شناسه", "سرنخ", "نوع", "موضوع", "موعد", "شرح"])
        self.crm_activities_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        activity_layout.addWidget(self.crm_activities_table, 1)
        tabs.addTab(activity_tab, "فعالیت‌ها و پیگیری‌ها")

        support_tab = QWidget()
        support_layout = QVBoxLayout(support_tab)
        support_form = QGridLayout()
        self.crm_case_title = QLineEdit(); self.crm_case_title.setPlaceholderText("عنوان درخواست / شکایت")
        self.crm_case_priority = QComboBox(); self.crm_case_priority.addItems(["عادی", "مهم", "فوری", "بحرانی"])
        self.crm_case_status = QComboBox(); self.crm_case_status.addItems(["باز", "در حال بررسی", "منتظر مشتری", "حل‌شده", "بسته"])
        self.crm_case_contact = QLineEdit(); self.crm_case_contact.setPlaceholderText("نام مشتری / مخاطب")
        self.crm_case_desc = QLineEdit(); self.crm_case_desc.setPlaceholderText("شرح درخواست")
        for i, (label, widget) in enumerate([
            ("عنوان", self.crm_case_title), ("اولویت", self.crm_case_priority),
            ("وضعیت", self.crm_case_status), ("مشتری", self.crm_case_contact),
            ("شرح", self.crm_case_desc)
        ]):
            support_form.addWidget(QLabel(label), i // 2, (i % 2) * 2)
            support_form.addWidget(widget, i // 2, (i % 2) * 2 + 1)
        support_layout.addLayout(support_form)
        case_actions = QHBoxLayout()
        self.crm_case_next_status = QComboBox()
        self.crm_case_next_status.addItems(["باز", "در حال بررسی", "منتظر مشتری", "حل‌شده", "بسته"])
        case_update_btn = QPushButton("به‌روزرسانی درخواست انتخاب‌شده")
        case_update_btn.setEnabled(self.can("crm.manage"))
        case_update_btn.clicked.connect(self.crm_update_case)
        case_actions.addWidget(self.crm_case_next_status)
        case_actions.addWidget(case_update_btn)
        support_layout.addLayout(case_actions)
        case_btn = QPushButton("ثبت درخواست پشتیبانی")
        case_btn.setEnabled(self.can("crm.manage"))
        case_btn.clicked.connect(self.crm_create_case)
        support_layout.addWidget(case_btn)
        self.crm_cases_table = QTableWidget(0, 6)
        self.crm_cases_table.setHorizontalHeaderLabels(["شناسه", "عنوان", "مشتری", "اولویت", "وضعیت", "شرح"])
        self.crm_cases_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        support_layout.addWidget(self.crm_cases_table, 1)
        tabs.addTab(support_tab, "خدمات مشتریان و شکایات")

        # Phase 102 — Advanced CRM workspace
        advanced_tab = QWidget()
        advanced_layout = QVBoxLayout(advanced_tab)
        advanced_layout.addWidget(QLabel("مدیریت فرصت‌های فروش، اقدامات بعدی و انتساب کمپین‌ها"))

        opp_form = QGridLayout()
        self.crm_opp_title = QLineEdit(); self.crm_opp_title.setPlaceholderText("عنوان فرصت")
        self.crm_opp_amount = QLineEdit(); self.crm_opp_amount.setPlaceholderText("مبلغ (ریال)")
        self.crm_opp_stage = QComboBox(); self.crm_opp_stage.addItems(["Qualification", "Needs Analysis", "Proposal", "Negotiation", "Won", "Lost"])
        self.crm_opp_probability = QLineEdit("10"); self.crm_opp_probability.setPlaceholderText("احتمال %")
        self.crm_opp_close = QLineEdit(); self.crm_opp_close.setPlaceholderText("تاریخ بسته‌شدن: YYYY-MM-DD")
        self.crm_opp_owner = QLineEdit(self.session.get("username", ""))
        for i,(lab,w) in enumerate([
            ("عنوان",self.crm_opp_title),("مبلغ",self.crm_opp_amount),("مرحله",self.crm_opp_stage),
            ("احتمال",self.crm_opp_probability),("تاریخ هدف",self.crm_opp_close),("مسئول",self.crm_opp_owner)]):
            opp_form.addWidget(QLabel(lab), i//3*2, i%3); opp_form.addWidget(w, i//3*2+1, i%3)
        advanced_layout.addLayout(opp_form)
        opp_actions=QHBoxLayout()
        add_opp=QPushButton("ثبت فرصت فروش"); add_opp.setEnabled(self.can("crm.manage")); add_opp.clicked.connect(self.crm_create_opportunity)
        refresh_opp=QPushButton("به‌روزرسانی Pipeline"); refresh_opp.clicked.connect(self.refresh_crm_opportunities)
        opp_actions.addWidget(add_opp); opp_actions.addWidget(refresh_opp); advanced_layout.addLayout(opp_actions)
        self.crm_opp_table=QTableWidget(0,8)
        self.crm_opp_table.setHorizontalHeaderLabels(["شناسه","عنوان","مرحله","مبلغ","احتمال","ارزش وزنی","تاریخ هدف","مسئول"])
        self.crm_opp_table.setSelectionBehavior(QAbstractItemView.SelectRows); self.crm_opp_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.crm_opp_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); advanced_layout.addWidget(self.crm_opp_table,1)

        task_form=QGridLayout()
        self.crm_task_title=QLineEdit(); self.crm_task_title.setPlaceholderText("اقدام بعدی / Task")
        self.crm_task_due=QLineEdit(); self.crm_task_due.setPlaceholderText("موعد YYYY-MM-DD")
        self.crm_task_priority=QComboBox(); self.crm_task_priority.addItems(["Low","Normal","High","Urgent"])
        self.crm_task_owner=QLineEdit(self.session.get("username", ""))
        for i,(lab,w) in enumerate([("کار",self.crm_task_title),("موعد",self.crm_task_due),("اولویت",self.crm_task_priority),("مسئول",self.crm_task_owner)]):
            task_form.addWidget(QLabel(lab),0,i*2); task_form.addWidget(w,0,i*2+1)
        advanced_layout.addLayout(task_form)
        task_actions=QHBoxLayout(); add_task=QPushButton("ثبت اقدام بعدی"); add_task.setEnabled(self.can("crm.manage")); add_task.clicked.connect(self.crm_create_task)
        finish_task=QPushButton("تکمیل اقدام انتخاب‌شده"); finish_task.setEnabled(self.can("crm.manage")); finish_task.clicked.connect(self.crm_finish_task)
        task_actions.addWidget(add_task); task_actions.addWidget(finish_task); advanced_layout.addLayout(task_actions)
        self.crm_task_table=QTableWidget(0,7); self.crm_task_table.setHorizontalHeaderLabels(["شناسه","کار","اولویت","وضعیت","موعد","مسئول","یادداشت"])
        self.crm_task_table.setSelectionBehavior(QAbstractItemView.SelectRows); self.crm_task_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); advanced_layout.addWidget(self.crm_task_table,1)

        campaign_box=QGroupBox("انتساب کمپین به سرنخ")
        cb=QHBoxLayout(campaign_box)
        self.crm_campaign_combo=QComboBox(); self.crm_campaign_lead=QLineEdit(); self.crm_campaign_lead.setPlaceholderText("شناسه سرنخ")
        self.crm_campaign_value=QLineEdit("0"); self.crm_campaign_value.setPlaceholderText("ارزش انتسابی")
        enroll=QPushButton("افزودن سرنخ به کمپین"); enroll.setEnabled(self.can("crm.manage")); enroll.clicked.connect(self.crm_add_campaign_member)
        cb.addWidget(self.crm_campaign_combo,2); cb.addWidget(self.crm_campaign_lead); cb.addWidget(self.crm_campaign_value); cb.addWidget(enroll)
        advanced_layout.addWidget(campaign_box)
        self.crm_campaign_table=QTableWidget(0,5); self.crm_campaign_table.setHorizontalHeaderLabels(["شناسه","کمپین","سرنخ","وضعیت","ارزش انتسابی"])
        self.crm_campaign_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); advanced_layout.addWidget(self.crm_campaign_table,1)
        tabs.addTab(advanced_tab, "CRM پیشرفته")

        self.refresh_crm_dashboard()
        self.refresh_crm_leads()
        self.refresh_crm_activities()
        self.refresh_crm_cases()
        self.refresh_crm_opportunities()
        self.refresh_crm_tasks()
        self.refresh_crm_campaigns()

    def crm_create_opportunity(self):
        try: amount=int((self.crm_opp_amount.text() or "0").replace(",", "")); probability=int((self.crm_opp_probability.text() or "0").replace(",", ""))
        except ValueError: return QMessageBox.warning(self,"CRM","مبلغ و احتمال باید عددی باشند.")
        ok,msg=self.crm.create_opportunity(self.crm_opp_title.text(),amount,self.crm_opp_stage.currentText(),probability,self.crm_opp_close.text(),self.crm_opp_owner.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"CRM",msg)
        if ok: self.refresh_crm_opportunities(); self.refresh_crm_dashboard()

    def refresh_crm_opportunities(self):
        if not hasattr(self,"crm_opp_table"): return
        rows=self.crm.list_opportunities(); self.crm_opp_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            weighted=int((x.amount or 0)*(x.probability or 0)/100)
            vals=[x.id,x.title,x.stage,f"{int(x.amount or 0):,}",f"{x.probability}%",f"{weighted:,}",x.expected_close,x.owner]
            for c,v in enumerate(vals): self.crm_opp_table.setItem(r,c,QTableWidgetItem(str(v or "")))

    def crm_create_task(self):
        ok,msg=self.crm.create_task(self.crm_task_title.text(),self.crm_task_due.text(),self.crm_task_priority.currentText(),self.crm_task_owner.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self,"CRM",msg)
        if ok: self.crm_task_title.clear(); self.refresh_crm_tasks()

    def _crm_selected_task_id(self):
        row=self.crm_task_table.currentRow()
        if row<0: return None
        item=self.crm_task_table.item(row,0); return int(item.text()) if item else None

    def crm_finish_task(self):
        task_id=self._crm_selected_task_id()
        if not task_id: return QMessageBox.warning(self,"CRM","ابتدا یک اقدام را انتخاب کنید.")
        ok,msg=self.crm.update_task(task_id,"Done")
        (QMessageBox.information if ok else QMessageBox.warning)(self,"CRM",msg)
        if ok: self.refresh_crm_tasks()

    def refresh_crm_tasks(self):
        if not hasattr(self,"crm_task_table"): return
        rows=self.crm.list_tasks(); self.crm_task_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            vals=[x.id,x.title,x.priority,x.status,x.due_date,x.assigned_to,x.notes]
            for c,v in enumerate(vals): self.crm_task_table.setItem(r,c,QTableWidgetItem(str(v or "")))

    def refresh_crm_campaigns(self):
        if not hasattr(self,"crm_campaign_combo"): return
        self.crm_campaign_combo.clear()
        for x in self.sales_marketing.list_campaigns(): self.crm_campaign_combo.addItem(f"{x.name} ({x.channel})", x.id)
        rows=self.crm.campaign_attribution(); self.crm_campaign_table.setRowCount(len(rows))
        for r,x in enumerate(rows):
            vals=[x.id,x.campaign,x.lead,x.status,f"{int(x.attributed_value or 0):,}"]
            for c,v in enumerate(vals): self.crm_campaign_table.setItem(r,c,QTableWidgetItem(str(v or "")))

    def crm_add_campaign_member(self):
        campaign_id=self.crm_campaign_combo.currentData()
        try: lead_id=int(self.crm_campaign_lead.text().strip()); value=int((self.crm_campaign_value.text() or "0").replace(",",""))
        except ValueError: return QMessageBox.warning(self,"CRM","شناسه سرنخ و ارزش انتسابی باید عددی باشند.")
        if not campaign_id: return QMessageBox.warning(self,"CRM","ابتدا یک کمپین انتخاب کنید.")
        ok,msg=self.crm.add_campaign_member(campaign_id,lead_id,"Target",value)
        (QMessageBox.information if ok else QMessageBox.warning)(self,"CRM",msg)
        if ok: self.refresh_crm_campaigns()

    def refresh_crm_dashboard(self):
        if not hasattr(self, "crm_kpi_table"):
            return
        data = self.crm.dashboard()
        values = [data.total_leads, f"{data.pipeline_value:,}", f"{data.won_value:,}",
                  f"{data.conversion:.1f}%", data.won, data.overdue_activities, data.open_cases]
        for c, value in enumerate(values):
            self.crm_kpi_table.setItem(0, c, QTableWidgetItem(str(value)))
        rows = self.crm.overdue_activities()
        self.crm_overdue_table.setRowCount(len(rows))
        for r, x in enumerate(rows):
            for c, value in enumerate([x.id, x.lead_name, x.activity_type, x.subject, x.due_date, x.note]):
                self.crm_overdue_table.setItem(r, c, QTableWidgetItem(str(value or "")))

    def _crm_selected_case_id(self):
        row = self.crm_cases_table.currentRow()
        if row < 0:
            return None
        item = self.crm_cases_table.item(row, 0)
        return int(item.text()) if item else None

    def crm_update_case(self):
        case_id = self._crm_selected_case_id()
        if not case_id:
            return QMessageBox.warning(self, "CRM", "ابتدا یک درخواست مشتری انتخاب کنید.")
        ok, msg = self.crm.update_case(case_id, status=self.crm_case_next_status.currentText())
        (QMessageBox.information if ok else QMessageBox.warning)(self, "CRM", msg)
        if ok:
            self.refresh_crm_cases()
            self.refresh_crm_dashboard()

    def crm_load_customer_360(self):
        term = self.crm_360_search.text().strip()
        if not term:
            return QMessageBox.warning(self, "CRM", "نام، کد، تلفن یا ایمیل را وارد کنید.")
        data = self.crm.customer_360(term)
        if not data:
            self.crm_360_summary.setText("پرونده‌ای برای عبارت واردشده پیدا نشد.")
            self.crm_360_table.setRowCount(0)
            return
        p = data.partner
        self.crm_360_summary.setText(
            f"مشتری: {p.name} | کد: {p.code} | تلفن: {p.phone or '-'} | "
            f"ایمیل: {p.email or '-'} | سرنخ‌ها: {len(data.leads)} | "
            f"پیگیری‌ها: {len(data.activities)} | درخواست‌ها: {len(data.cases)} | "
            f"قراردادها: {len(data.contracts)} | پروژه‌ها: {len(data.projects)}"
        )
        rows = []
        rows += [("سرنخ", x.id, x.name, x.stage, f"{int(x.expected_value or 0):,}") for x in data.leads]
        rows += [("پیگیری", x.id, x.subject, x.activity_type, x.due_date) for x in data.activities]
        rows += [("درخواست", x.id, x.title, x.status, x.priority) for x in data.cases]
        rows += [("پیشنهاد فروش", x.id, x.title, x.status, f"{int(x.amount or 0):,}") for x in data.quotes]
        rows += [("سند فروش", x.id, x.document_no, x.status, f"{int(x.total or 0):,}") for x in data.commercial_docs]
        rows += [("قرارداد", x.id, x.title, x.status, f"{int(x.amount or 0):,}") for x in data.contracts]
        rows += [("پروژه", x.id, x.name, x.status, f"{int(x.budget or 0):,}") for x in data.projects]
        self.crm_360_table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                self.crm_360_table.setItem(r, c, QTableWidgetItem(str(value or "")))

    def crm_auto_score(self):
        lead_id = self._crm_selected_lead_id()
        if not lead_id:
            return QMessageBox.warning(self, "CRM", "ابتدا یک سرنخ انتخاب کنید.")
        ok, score = self.crm.auto_score(lead_id)
        if ok:
            QMessageBox.information(self, "CRM", f"امتیاز سرنخ به «{score}» تغییر کرد.")
            self.refresh_crm_leads()
            self.refresh_crm_dashboard()
        else:
            QMessageBox.warning(self, "CRM", score)

    def refresh_crm_sales_summary(self):
        if not hasattr(self, "crm_sales_summary"):
            return
        lead_id = self._crm_selected_lead_id()
        if not lead_id:
            self.crm_sales_summary.setText("یک سرنخ از تب «سرنخ‌ها و فرصت‌های فروش» انتخاب کنید.")
            return
        data = self.crm.lead_sales_summary(lead_id)
        if not data:
            self.crm_sales_summary.setText("سرنخ پیدا نشد.")
            return
        self.crm_sales_summary.setText(
            f"مشتری: {data.partner_name} | پیشنهادها: {data.quote_count} "
            f"({data.quote_value:,} ریال) | فاکتورها: {data.invoice_count} "
            f"({data.invoice_value:,} ریال) | دریافت‌شده: {data.paid_value:,} ریال "
            f"| مانده: {data.receivable:,} ریال"
        )

    def crm_create_sales_quote(self):
        lead_id = self._crm_selected_lead_id()
        if not lead_id:
            return QMessageBox.warning(self, "CRM", "ابتدا یک سرنخ را در تب سرنخ‌ها انتخاب کنید.")
        try:
            amount = int((self.crm_sales_amount.text() or "0").replace(",", "").strip())
        except ValueError:
            return QMessageBox.warning(self, "CRM", "مبلغ پیشنهاد باید عددی باشد.")
        ok, msg = self.crm.create_sales_quote_from_lead(
            lead_id, self.crm_sales_title.text(), amount,
            self.crm_sales_notes.text(), self.session.get("username", "system")
        )
        (QMessageBox.information if ok else QMessageBox.warning)(self, "یکپارچگی فروش", msg)
        if ok:
            self.crm_sales_title.clear()
            self.crm_sales_amount.clear()
            self.crm_sales_notes.clear()
            self.refresh_crm_leads()
            self.refresh_crm_dashboard()
            self.refresh_crm_sales_summary()

    def _crm_selected_lead_id(self):
        row = self.crm_leads_table.currentRow()
        if row < 0:
            return None
        item = self.crm_leads_table.item(row, 0)
        return int(item.text()) if item else None

    def crm_create_lead(self):
        try:
            value = int((self.crm_value.text() or "0").replace(",", "").strip())
        except ValueError:
            return QMessageBox.warning(self, "CRM", "ارزش احتمالی باید عددی باشد.")
        ok, msg = self.crm.create_lead(
            self.crm_name.text(), self.crm_company.text(), self.crm_phone.text(),
            self.crm_email.text(), self.crm_source.currentText(), self.crm_stage.currentText(),
            value, self.crm_score.currentText(), self.crm_owner.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self, "CRM", msg)
        if ok:
            for widget in (self.crm_name, self.crm_company, self.crm_phone, self.crm_email, self.crm_value):
                widget.clear()
            self.refresh_crm_leads()
            self.refresh_crm_dashboard()

    def refresh_crm_leads(self):
        if not hasattr(self, "crm_leads_table"):
            return
        rows = self.crm.list_leads(getattr(self, "crm_search", None).text() if hasattr(self, "crm_search") else "")
        self.crm_leads_table.setRowCount(len(rows))
        for r, lead in enumerate(rows):
            values = [lead.id, lead.name, lead.company, lead.phone, lead.source, lead.stage,
                      f"{lead.expected_value:,}", lead.score, lead.owner]
            for c, value in enumerate(values):
                self.crm_leads_table.setItem(r, c, QTableWidgetItem(str(value or "")))

    def crm_update_stage(self):
        lead_id = self._crm_selected_lead_id()
        if not lead_id:
            return QMessageBox.warning(self, "CRM", "ابتدا یک سرنخ انتخاب کنید.")
        ok, msg = self.crm.update_stage(lead_id, self.crm_next_stage.currentText())
        (QMessageBox.information if ok else QMessageBox.warning)(self, "CRM", msg)
        self.refresh_crm_leads()
        self.refresh_crm_dashboard()
        self.refresh_crm_sales_summary()

    def crm_convert_lead(self):
        lead_id = self._crm_selected_lead_id()
        if not lead_id:
            return QMessageBox.warning(self, "CRM", "ابتدا یک سرنخ انتخاب کنید.")
        ok, msg = self.crm.convert_to_partner(lead_id)
        (QMessageBox.information if ok else QMessageBox.warning)(self, "CRM", msg)
        self.refresh_crm_leads()
        self.refresh_crm_dashboard()
        self.refresh_crm_sales_summary()

    def crm_add_activity(self):
        lead_id = self._crm_selected_lead_id()
        if not lead_id:
            return QMessageBox.warning(self, "CRM", "ابتدا یک سرنخ انتخاب کنید.")
        ok, msg = self.crm.add_activity(lead_id, self.crm_activity_type.currentText(),
            self.crm_activity_subject.text(), self.crm_activity_due.text(),
            self.crm_activity_note.text(), self.session.get("username", "system"))
        (QMessageBox.information if ok else QMessageBox.warning)(self, "CRM", msg)
        if ok:
            self.refresh_crm_activities()
            self.refresh_crm_dashboard()

    def refresh_crm_activities(self):
        if not hasattr(self, "crm_activities_table"):
            return
        rows = self.crm.list_activities()
        self.crm_activities_table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            vals = [item.id, item.lead_name, item.activity_type, item.subject, item.due_date, item.note]
            for c, value in enumerate(vals):
                self.crm_activities_table.setItem(r, c, QTableWidgetItem(str(value or "")))

    def crm_create_case(self):
        ok, msg = self.crm.create_case(self.crm_case_title.text(), self.crm_case_contact.text(),
            self.crm_case_priority.currentText(), self.crm_case_status.currentText(), self.crm_case_desc.text())
        (QMessageBox.information if ok else QMessageBox.warning)(self, "CRM", msg)
        if ok:
            self.refresh_crm_cases()

    def refresh_crm_cases(self):
        if not hasattr(self, "crm_cases_table"):
            return
        rows = self.crm.list_cases()
        self.crm_cases_table.setRowCount(len(rows))
        for r, case in enumerate(rows):
            vals = [case.id, case.title, case.contact_name, case.priority, case.status, case.description]
            for c, value in enumerate(vals):
                self.crm_cases_table.setItem(r, c, QTableWidgetItem(str(value or "")))

    def logout(self):
        answer = QMessageBox.question(self, "خروج", "آیا می‌خواهید از حساب کاربری خارج شوید؟")
        if answer == QMessageBox.Yes:
            self.logout_requested.emit()
            self.close()

    def fulfillment_page(self, layout):
        layout.addWidget(QLabel("Phase 72 — Fulfillment، Pick & Pack، تحویل و Proof of Delivery"))
        tabs=QTabWidget(); layout.addWidget(tabs)

        order_tab=QWidget(); ol=QVBoxLayout(order_tab); of=QFormLayout()
        sales=QComboBox(); sales.addItem("بدون اتصال به فاکتور فروش",None)
        for d,partner,remaining in self.commerce.documents("SalesInvoice"):
            sales.addItem(f"{d.document_no} — {d.total:,}",d.id)
        wh=QComboBox(); wh.addItem("انتخاب انبار",None)
        for x in self.inventory.warehouses(): wh.addItem(f"{x.code} — {x.name}",x.id)
        priority=QComboBox(); priority.addItems(["Low","Normal","High","Urgent"]); req=QLineEdit(); notes=QLineEdit(); add=QPushButton("ایجاد سفارش Fulfillment")
        for lab,w in [("فاکتور فروش",sales),("انبار",wh),("اولویت",priority),("تاریخ درخواست YYYY-MM-DD",req),("یادداشت",notes)]: of.addRow(lab,w)
        of.addRow(add); ol.addLayout(of); ot=QVBoxLayout(); ol.addLayout(ot)
        def refresh_orders():
            while ot.count(): ot.takeAt(0)
            rows=self.fulfillment.orders(); self.make_table(ot,["شماره","انبار","وضعیت","اولویت","تاریخ درخواست","یادداشت"],[(x.fulfillment_no,w.name if w else "-",x.status,x.priority,x.requested_date,x.notes) for x,w in rows])
        def add_order():
            if not (self.can("trade.manage") or self.can("inventory.manage")): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت Fulfillment ندارید."); return
            ok,msg=self.fulfillment.create_order(sales.currentData(),wh.currentData(),priority.currentText(),req.text(),notes.text(),self.session["username"]); QMessageBox.information(self,"Fulfillment" if ok else "خطا",msg); refresh_orders()
        add.clicked.connect(add_order); refresh_orders(); tabs.addTab(order_tab,"سفارش‌های Fulfillment")

        line_tab=QWidget(); ll=QVBoxLayout(line_tab); lf=QFormLayout(); order=QComboBox();
        def fill_orders():
            order.clear();
            for x,w in self.fulfillment.orders(): order.addItem(f"{x.fulfillment_no} — {x.status}",x.id)
        fill_orders()
        product=QComboBox();
        for x in self.inventory.products(): product.addItem(f"{x.sku} — {x.name}",x.id)
        lwh=QComboBox();
        for x in self.inventory.warehouses(): lwh.addItem(f"{x.code} — {x.name}",x.id)
        qty=QLineEdit("1"); addline=QPushButton("افزودن قلم"); reserve=QPushButton("رزرو قلم انتخاب‌شده")
        for lab,w in [("سفارش",order),("کالا",product),("انبار",lwh),("تعداد",qty)]: lf.addRow(lab,w)
        lf.addRow(addline); lf.addRow(reserve); ll.addLayout(lf); lt=QVBoxLayout(); ll.addLayout(lt)
        def refresh_lines():
            while lt.count(): lt.takeAt(0)
            rows=self.fulfillment.order_lines(order.currentData()) if order.currentData() else []
            self.make_table(lt,["ID","SKU","کالا","انبار","درخواست","برداشت","بسته","تحویل","رزرو"],[(x.id,p.sku,p.name,w.code,x.ordered_quantity,x.picked_quantity,x.packed_quantity,x.delivered_quantity,x.reservation_id or "-") for x,p,w in rows])
        def add_line():
            ok,msg=self.fulfillment.add_line(order.currentData(),product.currentData(),lwh.currentData(),qty.text(),actor=self.session["username"]); QMessageBox.information(self,"قلم" if ok else "خطا",msg); refresh_lines(); fill_orders()
        def reserve_line():
            if not order.currentData(): return
            rows=self.fulfillment.order_lines(order.currentData())
            if not rows: return
            lid=rows[0][0].id
            ok,msg=self.fulfillment.reserve_line(lid,self.session["username"]); QMessageBox.information(self,"رزرو" if ok else "خطا",msg); refresh_lines()
        addline.clicked.connect(add_line); reserve.clicked.connect(reserve_line); order.currentIndexChanged.connect(lambda _: refresh_lines()); refresh_lines(); tabs.addTab(line_tab,"اقلام و رزرو")

        wave_tab=QWidget(); wl=QVBoxLayout(wave_tab); wf=QFormLayout(); wwh=QComboBox();
        for x in self.inventory.warehouses(): wwh.addItem(f"{x.code} — {x.name}",x.id)
        wprio=QComboBox(); wprio.addItems(["Low","Normal","High","Urgent"]); wnotes=QLineEdit(); waveadd=QPushButton("ایجاد Wave برداشت")
        for lab,w in [("انبار",wwh),("اولویت",wprio),("یادداشت",wnotes)]: wf.addRow(lab,w)
        wf.addRow(waveadd); wl.addLayout(wf); wt=QVBoxLayout(); wl.addLayout(wt)
        def refresh_waves():
            while wt.count(): wt.takeAt(0)
            rows=self.fulfillment.waves(); self.make_table(wt,["Wave","انبار","وضعیت","اولویت","یادداشت"],[(x.wave_no,w.name,x.status,x.priority,x.notes) for x,w in rows])
        def add_wave():
            ok,msg=self.fulfillment.create_wave(wwh.currentData(),wprio.currentText(),wnotes.text(),self.session["username"]); QMessageBox.information(self,"Wave" if ok else "خطا",msg); refresh_waves(); refresh_tasks()
        waveadd.clicked.connect(add_wave); refresh_waves(); tabs.addTab(wave_tab,"Wave Picking")

        task_tab=QWidget(); tl=QVBoxLayout(task_tab); tf=QFormLayout(); twave=QComboBox();
        def fill_waves():
            twave.clear();
            for x,w in self.fulfillment.waves(): twave.addItem(f"{x.wave_no} — {w.name}",x.id)
        fill_waves()
        picked=QLineEdit("1"); picker=QLineEdit(); taskid=QLineEdit(); complete=QPushButton("تکمیل برداشت")
        for lab,w in [("Wave",twave),("Task ID",taskid),("مقدار برداشت",picked),("برداشت‌کننده",picker)]: tf.addRow(lab,w)
        tf.addRow(complete); tl.addLayout(tf); tt=QVBoxLayout(); tl.addLayout(tt)
        def refresh_tasks():
            while tt.count(): tt.takeAt(0)
            rows=self.fulfillment.tasks(twave.currentData()) if twave.currentData() else []
            self.make_table(tt,["Task","SKU","کالا","سفارش","تعداد","برداشت","وضعیت","کاربر"],[(t.id,p.sku,p.name,o.fulfillment_no,t.quantity,t.picked_quantity,t.status,t.assigned_to) for t,l,p,o in rows])
        complete.clicked.connect(lambda: (QMessageBox.information(self,"برداشت" if self.fulfillment.complete_pick(taskid.text(),picked.text(),picker.text(),self.session["username"])[0] else "خطا", self.fulfillment.complete_pick(taskid.text(),picked.text(),picker.text(),self.session["username"])[1]) if False else None))
        def do_pick():
            ok,msg=self.fulfillment.complete_pick(taskid.text(),picked.text(),picker.text(),self.session["username"]); QMessageBox.information(self,"برداشت" if ok else "خطا",msg); refresh_tasks()
        complete.clicked.disconnect(); complete.clicked.connect(do_pick); twave.currentIndexChanged.connect(lambda _: refresh_tasks()); refresh_tasks(); tabs.addTab(task_tab,"Pick Tasks")

        pack_tab=QWidget(); pl=QVBoxLayout(pack_tab); pf=QFormLayout(); porder=QComboBox();
        def fill_porders():
            porder.clear();
            for x,w in self.fulfillment.orders(): porder.addItem(f"{x.fulfillment_no} — {x.status}",x.id)
        fill_porders()
        station=QComboBox(); station.addItem("بدون ایستگاه",None)
        for x in self.fulfillment.stations(): station.addItem(f"{x.code} — {x.name}",x.id)
        ptype=QComboBox(); ptype.addItems(["Box","Pallet","Envelope","Crate","Other"]); weight=QLineEdit("0"); pack=QPushButton("بسته‌بندی سفارش")
        for lab,w in [("سفارش",porder),("ایستگاه",station),("نوع بسته",ptype),("وزن kg",weight)]: pf.addRow(lab,w)
        pf.addRow(pack); pl.addLayout(pf); pt=QVBoxLayout(); pl.addLayout(pt)
        def refresh_packages():
            while pt.count(): pt.takeAt(0)
            rows=self.fulfillment.packages(porder.currentData()) if porder.currentData() else []
            self.make_table(pt,["بسته","نوع","وزن","وضعیت","رهگیری"],[(x.package_no,x.package_type,x.weight_kg,x.status,x.tracking_no) for x,s in rows])
        pack.clicked.connect(lambda: None)
        def do_pack():
            ok,msg=self.fulfillment.pack_order(porder.currentData(),station.currentData(),ptype.currentText(),weight.text(),self.session["username"]); QMessageBox.information(self,"بسته‌بندی" if ok else "خطا",msg); refresh_packages(); fill_porders()
        pack.clicked.connect(do_pack); porder.currentIndexChanged.connect(lambda _: refresh_packages()); refresh_packages(); tabs.addTab(pack_tab,"Packing")

        station_tab=QWidget(); sl=QVBoxLayout(station_tab); sf=QFormLayout(); scode=QLineEdit(); sname=QLineEdit(); swh=QComboBox();
        for x in self.inventory.warehouses(): swh.addItem(f"{x.code} — {x.name}",x.id)
        sadd=QPushButton("ثبت ایستگاه بسته‌بندی")
        for lab,w in [("کد",scode),("نام",sname),("انبار",swh)]: sf.addRow(lab,w)
        sf.addRow(sadd); sl.addLayout(sf); st=QVBoxLayout(); sl.addLayout(st)
        def refresh_stations():
            while st.count(): st.takeAt(0)
            self.make_table(st,["کد","نام","انبار","فعال"],[(x.code,x.name,x.warehouse_id,x.is_active) for x in self.fulfillment.stations()])
        sadd.clicked.connect(lambda: (lambda r: (QMessageBox.information(self,"ایستگاه" if r[0] else "خطا",r[1]),refresh_stations(),station.addItem(f"{scode.text().upper()} — {sname.text()}",None)))(self.fulfillment.add_station(scode.text(),sname.text(),swh.currentData(),self.session["username"])))
        refresh_stations(); tabs.addTab(station_tab,"Packing Stations")

        delivery_tab=QWidget(); dl=QVBoxLayout(delivery_tab); df=QFormLayout(); dorder=QComboBox();
        for x,w in self.fulfillment.orders(): dorder.addItem(f"{x.fulfillment_no} — {x.status}",x.id)
        carrier=QComboBox(); carrier.addItem("بدون شرکت حمل",None)
        for x in self.logistics.carriers(True): carrier.addItem(f"{x.code} — {x.name}",x.id)
        driver=QLineEdit(); vehicle=QLineEdit(); recipient=QLineEdit(); phone=QLineEdit(); address=QLineEdit(); dadd=QPushButton("ایجاد Delivery Order")
        for lab,w in [("Fulfillment",dorder),("شرکت حمل",carrier),("راننده",driver),("خودرو",vehicle),("تحویل‌گیرنده",recipient),("تلفن",phone),("آدرس",address)]: df.addRow(lab,w)
        df.addRow(dadd); dl.addLayout(df); dt=QVBoxLayout(); dl.addLayout(dt)
        def refresh_deliveries():
            while dt.count(): dt.takeAt(0)
            rows=self.fulfillment.deliveries(); self.make_table(dt,["Delivery","Fulfillment","حمل","راننده","خودرو","تحویل‌گیرنده","وضعیت"],[(d.delivery_no,o.fulfillment_no,c.name if c else "-",d.driver_name,d.vehicle_no,d.recipient_name,d.status) for d,o,c in rows])
        def add_delivery():
            ok,msg=self.fulfillment.create_delivery(dorder.currentData(),carrier.currentData(),driver.text(),vehicle.text(),recipient.text(),phone.text(),address.text(),self.session["username"]); QMessageBox.information(self,"تحویل" if ok else "خطا",msg); refresh_deliveries()
        dadd.clicked.connect(add_delivery); refresh_deliveries(); tabs.addTab(delivery_tab,"Delivery Orders")

        status_tab=QWidget(); ssl=QVBoxLayout(status_tab); ssf=QFormLayout(); delivery=QComboBox();
        def fill_deliveries():
            delivery.clear();
            for d,o,c in self.fulfillment.deliveries(): delivery.addItem(f"{d.delivery_no} — {d.status}",d.id)
        fill_deliveries()
        ds=QComboBox(); ds.addItems(["Ready","Dispatched","In Transit","Out for Delivery","Delivered","Failed","Cancelled"]); loc=QLineEdit(); change=QPushButton("ثبت وضعیت")
        line_id=QLineEdit(); partial_qty=QLineEdit("0"); partial_btn=QPushButton("ثبت تحویل جزئی")
        for lab,w in [("Delivery",delivery),("وضعیت",ds),("مکان",loc)]: ssf.addRow(lab,w)
        ssf.addRow("Fulfillment Line ID",line_id); ssf.addRow("مقدار تحویل جزئی",partial_qty); ssf.addRow(partial_btn)
        ssf.addRow(change); ssl.addLayout(ssf); sst=QVBoxLayout(); ssl.addLayout(sst)
        def refresh_delivery_events():
            while sst.count(): sst.takeAt(0)
            rows=self.fulfillment.events(delivery.currentData()) if delivery.currentData() else []; self.make_table(sst,["زمان","رویداد","مکان","توضیح"],[(x.event_time,x.event_type,x.location,x.description) for x in rows])
        def change_delivery():
            ok,msg=self.fulfillment.set_delivery_status(delivery.currentData(),ds.currentText(),loc.text(),self.session["username"]); QMessageBox.information(self,"وضعیت" if ok else "خطا",msg); refresh_delivery_events(); fill_deliveries()
        def partial_delivery():
            ok,msg=self.fulfillment.record_partial_delivery(line_id.text(),partial_qty.text(),self.session["username"]); QMessageBox.information(self,"تحویل جزئی" if ok else "خطا",msg); refresh_delivery_events(); fill_deliveries()
        partial_btn.clicked.connect(partial_delivery); change.clicked.connect(change_delivery); delivery.currentIndexChanged.connect(lambda _: refresh_delivery_events()); refresh_delivery_events(); ssl.addWidget(QLabel("Timeline تحویل")); tabs.addTab(status_tab,"Delivery Tracking")

        pod_tab=QWidget(); podl=QVBoxLayout(pod_tab); podf=QFormLayout(); podd=QComboBox();
        for d,o,c in self.fulfillment.deliveries(): podd.addItem(f"{d.delivery_no} — {d.status}",d.id)
        pr=QLineEdit(); sig=QLineEdit(); photo=QLineEdit(); pn=QLineEdit(); podadd=QPushButton("ثبت Proof of Delivery")
        for lab,w in [("Delivery",podd),("تحویل‌گیرنده",pr),("مرجع امضا",sig),("مرجع عکس",photo),("یادداشت",pn)]: podf.addRow(lab,w)
        podf.addRow(podadd); podl.addLayout(podf); podadd.clicked.connect(lambda: (lambda r: QMessageBox.information(self,"POD" if r[0] else "خطا",r[1]))(self.fulfillment.add_pod(podd.currentData(),pr.text(),sig.text(),photo.text(),pn.text(),self.session["username"])))
        podl.addWidget(QLabel("Proof of Delivery می‌تواند به مرجع فایل امضا/عکس یا مسیر سند داخلی اشاره کند.")); tabs.addTab(pod_tab,"Proof of Delivery")

        # Phase 91 — Advanced Wave Picking, Packing & Shipping
        label_tab=QWidget(); lbl=QVBoxLayout(label_tab); lbf=QFormLayout(); lpkg=QComboBox()
        for x,st in self.fulfillment.packages(): lpkg.addItem(f"{x.package_no} — {x.status}",x.id)
        lcarrier=QComboBox(); lcarrier.addItem("بدون شرکت حمل",None)
        for x in self.logistics.carriers(True): lcarrier.addItem(f"{x.code} — {x.name}",x.id)
        lservice=QComboBox(); lservice.addItems(["Standard","Express","Economy","Same Day","Cold Chain"])
        ltrack=QLineEdit(); lformat=QComboBox(); lformat.addItems(["ZPL","PDF","PNG","QR"]); lref=QLineEdit(); lcreate=QPushButton("🏷️ ایجاد Shipping Label")
        for lab,w in [("بسته",lpkg),("شرکت حمل",lcarrier),("Service Level",lservice),("Tracking No",ltrack),("فرمت Label",lformat),("مرجع Label",lref)]: lbf.addRow(lab,w)
        lbf.addRow(lcreate); lbl.addLayout(lbf); lbt=QVBoxLayout(); lbl.addLayout(lbt)
        def refresh_labels():
            while lbt.count(): lbt.takeAt(0)
            rows=self.fulfillment.shipping_labels(lpkg.currentData()) if lpkg.currentData() else []
            self.make_table(lbt,["Label","Package","Carrier","Tracking","Service","Format","Status"],[(x.label_no,p.package_no,c.name if c else "-",x.tracking_no,x.service_level,x.label_format,x.status) for x,p,c in rows])
        def create_label():
            ok,msg=self.fulfillment.create_shipping_label(lpkg.currentData(),lcarrier.currentData(),lservice.currentText(),ltrack.text(),lformat.currentText(),lref.text(),self.session["username"]); QMessageBox.information(self,"Label" if ok else "خطا",msg); refresh_labels()
        lcreate.clicked.connect(create_label); lpkg.currentIndexChanged.connect(lambda _: refresh_labels()); refresh_labels(); tabs.addTab(label_tab,"🏷️ Shipping Labels")

        manifest_tab=QWidget(); ml=QVBoxLayout(manifest_tab); mf=QFormLayout(); mwh=QComboBox()
        for x in self.inventory.warehouses(): mwh.addItem(f"{x.code} — {x.name}",x.id)
        mcarrier=QComboBox(); mcarrier.addItem("بدون شرکت حمل",None)
        for x in self.logistics.carriers(True): mcarrier.addItem(f"{x.code} — {x.name}",x.id)
        mnotes=QLineEdit(); madd=QPushButton("📋 ایجاد Manifest")
        for lab,w in [("انبار",mwh),("شرکت حمل",mcarrier),("یادداشت",mnotes)]: mf.addRow(lab,w)
        mf.addRow(madd); ml.addLayout(mf); mt=QVBoxLayout(); ml.addLayout(mt)
        msel=QComboBox(); dsel=QComboBox(); psel=QComboBox(); addline=QPushButton("➕ افزودن Delivery به Manifest"); finalize=QPushButton("🚚 نهایی‌سازی و Dispatch")
        ml.addWidget(QLabel("عملیات Manifest")); opf=QFormLayout(); opf.addRow("Manifest",msel); opf.addRow("Delivery",dsel); opf.addRow("Package اختیاری",psel); opf.addRow(addline); opf.addRow(finalize); ml.addLayout(opf)
        def fill_manifest_choices():
            msel.clear();
            for x,w,c in self.fulfillment.manifests("Open"): msel.addItem(f"{x.manifest_no} — {w.name}",x.id)
            dsel.clear();
            for d,o,c in self.fulfillment.deliveries("Ready"): dsel.addItem(f"{d.delivery_no} — {o.fulfillment_no}",d.id)
            psel.clear(); psel.addItem("بدون بسته",None)
            for x,st in self.fulfillment.packages(): psel.addItem(f"{x.package_no} — {st}",x.id)
        def refresh_manifests():
            while mt.count(): mt.takeAt(0)
            rows=self.fulfillment.manifests(); self.make_table(mt,["Manifest","Warehouse","Carrier","Status","Dispatch","Packages","Shipments","Notes"],[(x.manifest_no,w.name,c.name if c else "-",x.status,x.dispatch_at,x.total_packages,x.total_shipments,x.notes) for x,w,c in rows]); fill_manifest_choices()
        def create_manifest():
            ok,msg=self.fulfillment.create_manifest(mwh.currentData(),mcarrier.currentData(),mnotes.text(),self.session["username"]); QMessageBox.information(self,"Manifest" if ok else "خطا",msg); refresh_manifests()
        def add_to_manifest():
            ok,msg=self.fulfillment.add_manifest_delivery(msel.currentData(),dsel.currentData(),psel.currentData(),self.session["username"]); QMessageBox.information(self,"Manifest" if ok else "خطا",msg); refresh_manifests()
        def finalize_manifest():
            ok,msg=self.fulfillment.finalize_manifest(msel.currentData(),self.session["username"]); QMessageBox.information(self,"Dispatch" if ok else "خطا",msg); refresh_manifests()
        madd.clicked.connect(create_manifest); addline.clicked.connect(add_to_manifest); finalize.clicked.connect(finalize_manifest); refresh_manifests(); tabs.addTab(manifest_tab,"🚚 Shipment Manifest")

        dash=QWidget(); dlay=QVBoxLayout(dash); summary=QLabel(); summary.setStyleSheet("font-weight:900;padding:16px;"); dlay.addWidget(summary); refresh=QPushButton("به‌روزرسانی داشبورد")
        dlay.addWidget(refresh)
        def refresh_dashboard():
            d=self.fulfillment.dashboard(); sd=self.fulfillment.shipping_dashboard(); summary.setText(f"سفارش‌ها: {d['orders']} | آماده: {d['ready']} | برداشت‌شده: {d['picked']} | بسته‌بندی‌شده: {d['packed']} | Label: {sd['labels']} | Manifest باز: {sd['open_manifests']} | در مسیر: {sd['in_transit']} | تحویل‌شده: {sd['delivered']}")
        refresh.clicked.connect(refresh_dashboard); refresh_dashboard(); tabs.addTab(dash,"داشبورد Fulfillment")

        # Phase 92 — Advanced Sales Order Management & Omnichannel Fulfillment
        omn=QWidget(); ol=QVBoxLayout(omn)
        title=QLabel("Phase 92 — ATP، Allocation، Backorder و Split Shipment")
        title.setStyleSheet("font-size:18px;font-weight:700;"); ol.addWidget(title)
        form=QFormLayout(); of=QComboBox(); of.addItem("انتخاب Fulfillment",None)
        for o,w in self.fulfillment.orders(): of.addItem(f"{o.fulfillment_no} — {o.status}",o.id)
        strategy=QComboBox(); strategy.addItems(["Nearest Available","Balanced Warehouse","Priority Warehouse"])
        allocate=QPushButton("🎯 محاسبه و تخصیص ATP"); form.addRow("Fulfillment",of); form.addRow("Allocation Strategy",strategy); form.addRow(allocate); ol.addLayout(form)
        atpt=QTableWidget(); ol.addWidget(QLabel("Available-to-Promise / Allocation")); ol.addWidget(atpt)
        def refresh_atp():
            oid=of.currentData()
            if not oid: self.make_table(atpt,["کالا","درخواست","تخصیص","ATP","انبارها"],[]); return
            rows=self.order_fulfillment.order_atp(oid)
            self.make_table(atpt,["کالا","درخواست","تخصیص","ATP","انبارها"],[(r["product"].sku,r["ordered"],r["allocated"],r["available"]," | ".join(f"{w.code}:{a}" for w,a in r["warehouses"])) for r in rows])
        allocate.clicked.connect(lambda:(lambda r:(QMessageBox.information(self,"Allocation" if r[0] else "خطا",r[1]),refresh_atp()))(self.order_fulfillment.allocate_order(of.currentData(),strategy.currentText(),self.session["username"])) if of.currentData() else QMessageBox.warning(self,"خطا","یک Fulfillment انتخاب کنید."))
        of.currentIndexChanged.connect(lambda _:refresh_atp()); refresh_atp()
        backs=QTableWidget(); ol.addWidget(QLabel("Open Backorders")); ol.addWidget(backs)
        def refresh_backorders():
            rows=self.order_fulfillment.backorders("Open"); self.make_table(backs,["Product","Qty","Priority","Status","Notes"],[(p.sku,b.quantity,b.priority,b.status,b.notes) for b,l,p in rows])
        refresh_backorders()
        sf=QFormLayout(); sl=QComboBox(); sl.addItem("انتخاب Fulfillment Line",None)
        for o,w in self.fulfillment.orders():
            for line,p,w2 in self.fulfillment.order_lines(o.id): sl.addItem(f"{o.fulfillment_no} / {p.sku} / {line.ordered_quantity}",line.id)
        sw=QComboBox();
        for w in self.inventory.warehouses(): sw.addItem(f"{w.code} — {w.name}",w.id)
        sq=QLineEdit(); st=QComboBox(); st.addItems(["Standard","Partial","Express","Drop Ship"]); carrier=QComboBox(); carrier.addItem("بدون Carrier",None)
        for c in self.logistics.carriers(True): carrier.addItem(f"{c.code} — {c.name}",c.id)
        sn=QLineEdit(); split=QPushButton("📦 ایجاد Split Shipment")
        for lab,w in (("Fulfillment Line",sl),("Warehouse",sw),("Quantity",sq),("Shipment Type",st),("Carrier",carrier),("Notes",sn)): sf.addRow(lab,w)
        sf.addRow(split); ol.addLayout(sf)
        splitt=QTableWidget(); ol.addWidget(splitt)
        def refresh_splits():
            rows=self.order_fulfillment.shipment_splits(); self.make_table(splitt,["Shipment","Product","Warehouse","Qty","Type","Carrier","Status"],[(x.shipment_no,p.sku,w.code,x.quantity,x.shipment_type,c.name if c else "-",x.status) for x,l,w,p,c in rows])
        def create_split():
            if not sl.currentData(): QMessageBox.warning(self,"خطا","یک Fulfillment Line انتخاب کنید."); return
            ok,msg=self.order_fulfillment.create_split_shipment(sl.currentData(),sw.currentData(),sq.text(),st.currentText(),carrier.currentData(),sn.text(),self.session["username"]); QMessageBox.information(self,"Split Shipment" if ok else "خطا",msg); refresh_splits(); refresh_atp()
        split.clicked.connect(create_split); refresh_splits()
        k=QLabel(); ol.addWidget(k)
        def refresh_kpi():
            d=self.order_fulfillment.dashboard(); k.setText(f"سفارش‌ها: {d['orders']}   |   تخصیص‌شده: {d['allocated_orders']}   |   Backorder: {d['open_backorder_qty']}   |   Split Shipment برنامه‌ریزی‌شده: {d['planned_splits']}")
        refresh_kpi()
        tabs.addTab(omn,"🛒 Omnichannel Fulfillment")

    def fleet_page(self, layout):
        tabs=QTabWidget(); layout.addWidget(tabs)

        vtab=QWidget(); vl=QVBoxLayout(vtab); vf=QFormLayout()
        vno=QLineEdit(); plate=QLineEdit(); vtype=QComboBox(); vtype.addItems(["Van","Truck","Pickup","Motorcycle","Trailer"]); cap=QLineEdit(); fuel=QComboBox(); fuel.addItems(["Diesel","Gasoline","CNG","Electric","Hybrid"])
        for lab,w in (("شماره خودرو",vno),("پلاک",plate),("نوع",vtype),("ظرفیت (kg)",cap),("سوخت",fuel)): vf.addRow(lab,w)
        add=QPushButton("ثبت خودرو"); vf.addRow(add); vl.addLayout(vf); vt=QTableWidget(); vl.addWidget(vt)
        def rv():
            rows=self.fleet.vehicles(); self.make_table(vt,["شماره","پلاک","نوع","ظرفیت","کیلومتر","سوخت","وضعیت"],[(x.vehicle_no,x.plate_no,x.vehicle_type,x.capacity_kg,x.odometer_km,x.fuel_type,x.status) for x in rows])
        add.clicked.connect(lambda: (lambda r:(QMessageBox.information(self,"خودرو" if r[0] else "خطا",r[1]),rv()))(self.fleet.add_vehicle(vno.text(),plate.text(),vtype.currentText(),cap.text(),fuel.currentText(),self.session["username"])))
        rv(); tabs.addTab(vtab,"🚛 خودروها")

        dtab=QWidget(); dl=QVBoxLayout(dtab); df=QFormLayout(); dc=QLineEdit(); dn=QLineEdit(); dp=QLineEdit(); lic=QLineEdit(); lex=QLineEdit(); [df.addRow(a,b) for a,b in (("کد راننده",dc),("نام",dn),("تلفن",dp),("گواهینامه",lic),("انقضا (YYYY-MM-DD)",lex))]; da=QPushButton("ثبت راننده"); df.addRow(da); dl.addLayout(df); dt=QTableWidget(); dl.addWidget(dt)
        def rd():
            rows=self.fleet.drivers(); self.make_table(dt,["کد","نام","تلفن","گواهینامه","انقضا","وضعیت"],[(x.driver_code,x.full_name,x.phone,x.license_no,x.license_expiry,x.status) for x in rows])
        da.clicked.connect(lambda:(lambda r:(QMessageBox.information(self,"راننده" if r[0] else "خطا",r[1]),rd()))(self.fleet.add_driver(dc.text(),dn.text(),dp.text(),lic.text(),lex.text(),self.session["username"]))); rd(); tabs.addTab(dtab,"👤 رانندگان")

        ttab=QWidget(); tl=QVBoxLayout(ttab); tf=QFormLayout(); delivery=QComboBox(); delivery.addItem("بدون Delivery",None); [delivery.addItem(f"{d.delivery_no} — {d.status}",d.id) for d,o,c in self.fulfillment.deliveries()]; vehicle=QComboBox(); [vehicle.addItem(f"{x.vehicle_no} — {x.plate_no}",x.id) for x in self.fleet.vehicles("Available")]; driver=QComboBox(); [driver.addItem(f"{x.driver_code} — {x.full_name}",x.id) for x in self.fleet.drivers("Available")]; origin=QLineEdit(); dest=QLineEdit(); dist=QLineEdit(); load=QLineEdit(); dep=QLineEdit(); arr=QLineEdit()
        for lab,w in (("سفارش تحویل",delivery),("خودرو",vehicle),("راننده",driver),("مبدأ",origin),("مقصد",dest),("مسافت (km)",dist),("بار (kg)",load),("حرکت (YYYY-MM-DD HH:MM)",dep),("رسیدن (YYYY-MM-DD HH:MM)",arr)): tf.addRow(lab,w)
        ta=QPushButton("ایجاد Trip"); tf.addRow(ta); tl.addLayout(tf); tt=QTableWidget(); tl.addWidget(tt)
        def rt():
            rows=self.fleet.trips(); self.make_table(tt,["Trip","تحویل","خودرو","راننده","مبدأ","مقصد","بار","وضعیت","مسافت"],[(t.trip_no,d.delivery_no if d else "-",v.vehicle_no,dr.full_name,t.origin,t.destination,t.load_kg,t.status,t.actual_distance_km or t.planned_distance_km) for t,v,dr,d in rows])
        ta.clicked.connect(lambda:(lambda r:(QMessageBox.information(self,"Trip" if r[0] else "خطا",r[1]),rt()))(self.fleet.create_trip(delivery.currentData(),vehicle.currentData(),driver.currentData(),origin.text(),dest.text(),dist.text(),load.text(),dep.text(),arr.text(),self.session["username"]))); rt(); tabs.addTab(ttab,"🛣️ سفرها")

        ftab=QWidget(); fl=QVBoxLayout(ftab); ff=QFormLayout(); fv=QComboBox(); [fv.addItem(f"{x.vehicle_no} — {x.plate_no}",x.id) for x in self.fleet.vehicles()]; ft=QComboBox(); ft.addItem("بدون Trip",None); [ft.addItem(f"{x.trip_no} — {x.status}",x.id) for x,_,_,_ in self.fleet.trips()]; liters=QLineEdit(); amount=QLineEdit(); odo=QLineEdit()
        for lab,w in (("خودرو",fv),("Trip",ft),("لیتر",liters),("مبلغ",amount),("کیلومترشمار",odo)): ff.addRow(lab,w)
        fa=QPushButton("ثبت سوخت"); ff.addRow(fa); fl.addLayout(ff); ftable=QTableWidget(); fl.addWidget(ftable)
        def rf():
            rows=self.fleet.fuel_logs(); self.make_table(ftable,["خودرو","لیتر","مبلغ","ارز","کیلومتر","تاریخ"],[(v.vehicle_no,x.quantity_liters,x.amount,x.currency,x.odometer_km,x.fuel_date) for x,v in rows])
        fa.clicked.connect(lambda:(lambda r:(QMessageBox.information(self,"سوخت" if r[0] else "خطا",r[1]),rf()))(self.fleet.add_fuel(fv.currentData(),ft.currentData(),liters.text(),amount.text(),"IRR",odo.text(),self.session["username"]))); rf(); tabs.addTab(ftab,"⛽ سوخت")

        mtab=QWidget(); ml=QVBoxLayout(mtab); mf=QFormLayout(); mv=QComboBox(); [mv.addItem(f"{x.vehicle_no} — {x.plate_no}",x.id) for x in self.fleet.vehicles()]; mtype=QComboBox(); mtype.addItems(["Service","Repair","Inspection","Tire","Oil Change"]); mdate=QLineEdit(); modo=QLineEdit(); mnxt=QLineEdit(); mcost=QLineEdit(); mstatus=QComboBox(); mstatus.addItems(["Scheduled","Completed","In Service"])
        for lab,w in (("خودرو",mv),("نوع",mtype),("تاریخ (YYYY-MM-DD)",mdate),("کیلومتر",modo),("سرویس بعدی",mnxt),("هزینه",mcost),("وضعیت",mstatus)): mf.addRow(lab,w)
        ma=QPushButton("ثبت سرویس"); mf.addRow(ma); ml.addLayout(mf); mt=QTableWidget(); ml.addWidget(mt)
        def rm():
            rows=self.fleet.maintenance(); self.make_table(mt,["خودرو","نوع","تاریخ","کیلومتر","سرویس بعدی","هزینه","وضعیت"],[(v.vehicle_no,x.maintenance_type,x.service_date,x.odometer_km,x.next_service_km,x.cost,x.status) for x,v in rows])
        ma.clicked.connect(lambda:(lambda r:(QMessageBox.information(self,"سرویس" if r[0] else "خطا",r[1]),rm()))(self.fleet.add_maintenance(mv.currentData(),mtype.currentText(),mdate.text(),modo.text(),mnxt.text(),mcost.text(),"IRR",mstatus.currentText(),self.session["username"]))); rm(); tabs.addTab(mtab,"🔧 نگهداری")

        gtab=QWidget(); gl=QVBoxLayout(gtab); gf=QFormLayout(); gtrip=QComboBox(); [gtrip.addItem(f"{x.trip_no} — {x.status}",x.id) for x,_,_,_ in self.fleet.trips()]; ge=QComboBox(); ge.addItems(["GPS","Departed","Checkpoint","Arrived","Delay","Delivered"]); loc=QLineEdit(); lat=QLineEdit(); lon=QLineEdit(); speed=QLineEdit(); gd=QLineEdit(); [gf.addRow(a,b) for a,b in (("Trip",gtrip),("رویداد",ge),("مکان",loc),("Latitude",lat),("Longitude",lon),("سرعت km/h",speed),("توضیح",gd))]; ga=QPushButton("ثبت Tracking"); gf.addRow(ga); gl.addLayout(gf); gt=QTableWidget(); gl.addWidget(gt)
        def rg():
            tid=gtrip.currentData(); rows=self.fleet.tracking(tid) if tid else []; self.make_table(gt,["زمان","رویداد","مکان","مختصات","سرعت","توضیح"],[(x.event_time,x.event_type,x.location,f"{x.latitude},{x.longitude}",x.speed_kmh,x.description) for x in rows])
        ga.clicked.connect(lambda:(lambda r:(QMessageBox.information(self,"رهگیری" if r[0] else "خطا",r[1]),rg()))(self.fleet.add_tracking(gtrip.currentData(),ge.currentText(),loc.text(),lat.text(),lon.text(),"",speed.text(),gd.text(),self.session["username"]))); rg(); tabs.addTab(gtab,"📍 Tracking")

        rtab=QWidget(); rl=QVBoxLayout(rtab); rform=QFormLayout()
        rvehicle=QComboBox(); rvehicle.addItem("بدون خودرو",None); [rvehicle.addItem(f"{x.vehicle_no} — {x.plate_no} ({x.capacity_kg}kg)",x.id) for x in self.fleet.vehicles()]
        rdriver=QComboBox(); rdriver.addItem("بدون راننده",None); [rdriver.addItem(f"{x.driver_code} — {x.full_name}",x.id) for x in self.fleet.drivers()]
        rorg=QLineEdit(); rdst=QLineEdit(); rdate=QLineEdit(); rlat=QLineEdit(); rlon=QLineEdit(); rendlat=QLineEdit(); rendlon=QLineEdit()
        for lab,w in (("خودرو",rvehicle),("راننده",rdriver),("مبدأ",rorg),("مقصد",rdst),("تاریخ YYYY-MM-DD",rdate),("Origin Latitude",rlat),("Origin Longitude",rlon),("Destination Latitude",rendlat),("Destination Longitude",rendlon)): rform.addRow(lab,w)
        rcreate=QPushButton("ایجاد برنامه مسیر"); rform.addRow(rcreate); rl.addLayout(rform)
        rplan=QComboBox(); rrefresh=QPushButton("بازخوانی برنامه‌ها"); ropt=QPushButton("بهینه‌سازی مسیر")
        rstatus=QComboBox(); rstatus.addItems(["Draft","Optimized","Dispatched","In Progress","Completed","Cancelled"]); rset=QPushButton("ثبت وضعیت")
        rowf=QFormLayout(); rowf.addRow("برنامه مسیر",rplan); rowf.addRow(rrefresh); rowf.addRow("وضعیت",rstatus); rowf.addRow(rset); rowf.addRow(ropt); rl.addLayout(rowf)
        stopform=QFormLayout(); delivery2=QComboBox(); [delivery2.addItem(f"{d.delivery_no} — {d.status}",d.id) for d,o,c in self.fulfillment.deliveries() if d.status not in ("Delivered","Cancelled")]
        pri=QComboBox(); pri.addItems(["Urgent","High","Normal","Low"]); addr2=QLineEdit(); lat2=QLineEdit(); lon2=QLineEdit(); load2=QLineEdit("0"); service2=QLineEdit("10"); addstop=QPushButton("افزودن توقف")
        for lab,w in (("Delivery",delivery2),("اولویت",pri),("آدرس",addr2),("Latitude",lat2),("Longitude",lon2),("بار kg",load2),("زمان سرویس دقیقه",service2)): stopform.addRow(lab,w)
        stopform.addRow(addstop); rl.addLayout(stopform)
        rt=QTableWidget(); rl.addWidget(rt)
        def refresh_route_plans():
            rplan.blockSignals(True); rplan.clear(); rows=self.fleet.route_plans();
            for x,v,d in rows: rplan.addItem(f"{x.plan_no} — {x.status} — {x.total_distance_km} km — Score {x.route_score}",x.id)
            rplan.blockSignals(False); refresh_stops()
        def refresh_stops():
            pid=rplan.currentData(); rows=self.fleet.route_stops(pid) if pid else []; self.make_table(rt,["ردیف","Delivery","اولویت","آدرس","بار","فاصله قبلی","ETA دقیقه","وضعیت"],[(x.sequence_no,d.delivery_no,x.priority,x.address,x.load_kg,x.distance_from_prev_km,x.eta_minutes,x.status) for x,d in rows])
        def create_route():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مسیر ندارید."); return
            ok,msg=self.fleet.create_route_plan(rvehicle.currentData(),rdriver.currentData(),rorg.text(),rdst.text(),rlat.text(),rlon.text(),rendlat.text(),rendlon.text(),rdate.text(),self.session["username"]); QMessageBox.information(self,"برنامه مسیر" if ok else "خطا",msg); refresh_route_plans()
        def add_stop():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت مسیر ندارید."); return
            ok,msg=self.fleet.add_route_stop(rplan.currentData(),delivery2.currentData(),pri.currentText(),addr2.text(),lat2.text(),lon2.text(),load2.text(),service2.text(),self.session["username"]); QMessageBox.information(self,"توقف" if ok else "خطا",msg); refresh_stops(); refresh_route_plans()
        def optimize_route():
            ok,msg=self.fleet.optimize_route(rplan.currentData(),self.session["username"]); QMessageBox.information(self,"بهینه‌سازی" if ok else "خطا",msg); refresh_route_plans()
        def set_route_status():
            ok,msg=self.fleet.set_route_plan_status(rplan.currentData(),rstatus.currentText(),self.session["username"]); QMessageBox.information(self,"وضعیت" if ok else "خطا",msg); refresh_route_plans()
        rcreate.clicked.connect(create_route); addstop.clicked.connect(add_stop); ropt.clicked.connect(optimize_route); rset.clicked.connect(set_route_status); rrefresh.clicked.connect(refresh_route_plans); rplan.currentIndexChanged.connect(lambda _: refresh_stops()); refresh_route_plans(); tabs.addTab(rtab,"🗺️ Route Planning")

        live_tab=QWidget(); ll=QVBoxLayout(live_tab)
        live_form=QFormLayout(); live_delivery=QComboBox()
        [live_delivery.addItem(f"{d.delivery_no} — {d.status} — {d.recipient_name or '-'}",d.id) for d,o,c in self.fulfillment.deliveries() if d.status not in ("Delivered","Cancelled")]
        live_eta=QLabel("-"); live_distance=QLabel("-"); live_conf=QLabel("-"); live_stop=QLabel("-"); live_location=QLabel("-")
        for lab,w in (("تحویل",live_delivery),("ETA",live_eta),("فاصله باقی‌مانده",live_distance),("اعتماد ETA",live_conf),("توقف فعلی",live_stop),("آخرین مکان",live_location)): live_form.addRow(lab,w)
        live_refresh=QPushButton("🔄 محاسبه ETA و Refresh"); live_form.addRow(live_refresh); ll.addLayout(live_form)

        token_days=QLineEdit("30"); token_value=QLineEdit(); token_value.setReadOnly(True); token_create=QPushButton("ساخت لینک رهگیری مشتری"); token_revoke=QPushButton("غیرفعال‌سازی توکن")
        token_row=QHBoxLayout(); token_row.addWidget(token_create); token_row.addWidget(token_revoke); token_row.addWidget(token_days); token_row.addWidget(token_value); ll.addLayout(token_row)

        sla_time=QLineEdit(); sla_set=QPushButton("ثبت SLA وعده داده‌شده"); sla_status=QLabel("-"); sla_row=QHBoxLayout(); sla_row.addWidget(QLabel("SLA YYYY-MM-DD HH:MM")); sla_row.addWidget(sla_time); sla_row.addWidget(sla_set); sla_row.addWidget(sla_status); ll.addLayout(sla_row)

        notif_channel=QComboBox(); notif_channel.addItems(["InApp","SMS","Email","WhatsApp"]); notif_message=QLineEdit(); notif_add=QPushButton("ثبت اعلان در صف"); notif_sent=QPushButton("علامت ارسال‌شده"); notif_row=QHBoxLayout(); notif_row.addWidget(notif_channel); notif_row.addWidget(notif_message); notif_row.addWidget(notif_add); notif_row.addWidget(notif_sent); ll.addLayout(notif_row)

        live_table=QTableWidget(); ll.addWidget(live_table); tabs.addTab(live_tab,"📍 Live Tracking & ETA")
        live_last_notification=None
        def refresh_live():
            did=live_delivery.currentData()
            if not did: return
            ok,data=self.fleet.calculate_delivery_eta(did,self.session["username"])
            if ok:
                live_eta.setText(f"{data['eta_minutes']} دقیقه")
                live_distance.setText(f"{data['distance_remaining_km']} km")
                live_conf.setText(f"{data['confidence']}%")
                live_stop.setText(str(data.get('current_stop_id') or '-'))
                live_location.setText((data.get('last_event').location if data.get('last_event') else '-') or '-')
            rows=self.fleet.eta_history(did)
            self.make_table(live_table,["زمان","ETA","فاصله","اعتماد","منبع"],[(x.estimated_at,x.eta_minutes,x.distance_remaining_km,f"{x.confidence}%",x.source) for x,d in rows[:20]])
            self.fleet.refresh_sla(did,self.session["username"])
            slas=self.fleet.sla_report(); match=next((x for x,d in slas if d.id==did),None)
            sla_status.setText(f"{match.status} | {match.breach_minutes} دقیقه") if match else sla_status.setText("SLA ثبت نشده")
        def create_token():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت رهگیری ندارید."); return
            ok,msg=self.fleet.create_tracking_token(live_delivery.currentData(),token_days.text(),self.session["username"])
            token_value.setText(msg if ok else ""); QMessageBox.information(self,"رهگیری مشتری" if ok else "خطا",("توکن ساخته شد. برای لینک خارجی باید آن را در لایه وب/API خود استفاده کنید." if ok else msg))
        def revoke_token():
            tok=token_value.text().strip()
            if not tok: QMessageBox.warning(self,"رهگیری","توکن فعالی برای غیرفعال‌سازی ندارید."); return
            ok,msg=self.fleet.revoke_tracking_token(tok,self.session["username"]); QMessageBox.information(self,"توکن" if ok else "خطا",msg);
        def set_sla():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت SLA ندارید."); return
            ok,msg=self.fleet.set_delivery_sla(live_delivery.currentData(),sla_time.text(),self.session["username"]); QMessageBox.information(self,"SLA" if ok else "خطا",msg); refresh_live()
        def add_notification():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز اعلان ندارید."); return
            ok,msg=self.fleet.queue_status_notification(live_delivery.currentData(),notif_channel.currentText(),"Status", "", notif_message.text(),self.session["username"]); QMessageBox.information(self,"اعلان" if ok else "خطا",msg); refresh_live()
        def mark_sent():
            rows=self.fleet.notifications(live_delivery.currentData()) if live_delivery.currentData() else []
            if not rows: QMessageBox.warning(self,"اعلان","اعلان صف‌شده‌ای وجود ندارد."); return
            ok,msg=self.fleet.mark_notification_sent(rows[0][0].id,"MANUAL-SEND",self.session["username"]); QMessageBox.information(self,"اعلان" if ok else "خطا",msg)
        live_refresh.clicked.connect(refresh_live); live_delivery.currentIndexChanged.connect(lambda _: refresh_live()); token_create.clicked.connect(create_token); token_revoke.clicked.connect(revoke_token); sla_set.clicked.connect(set_sla); notif_add.clicked.connect(add_notification); notif_sent.clicked.connect(mark_sent); refresh_live()

        ex_tab=QWidget(); el=QVBoxLayout(ex_tab)
        ef=QFormLayout(); ex_delivery=QComboBox(); [ex_delivery.addItem(f"{x.delivery_no} — {x.status}",x.id) for x in self.fleet.deliveries()]
        ex_category=QComboBox(); ex_category.addItems(["Delay","Vehicle","Driver","Customer","Address","Weather","Capacity","Traffic","Other"])
        ex_severity=QComboBox(); ex_severity.addItems(["Low","Medium","High","Critical"])
        ex_reason=QLineEdit(); ex_impact=QLineEdit("0"); ex_owner=QLineEdit(); ex_add=QPushButton("ثبت Exception")
        for lab,w in [("تحویل",ex_delivery),("دسته‌بندی",ex_category),("شدت",ex_severity),("علت",ex_reason),("اثر زمانی (دقیقه)",ex_impact),("مسئول",ex_owner)]: ef.addRow(lab,w)
        ef.addRow(ex_add); el.addLayout(ef)
        rf=QFormLayout(); ex_id=QLineEdit(); ex_resolution=QLineEdit(); ex_resolve=QPushButton("بستن Exception"); rf.addRow("شناسه Exception",ex_id); rf.addRow("راهکار / توضیح حل",ex_resolution); rf.addRow(ex_resolve); el.addLayout(rf)
        af=QFormLayout(); esc_id=QLineEdit(); esc_level=QComboBox(); esc_level.addItems(["1","2","3","4","5"]); esc_target=QLineEdit(); esc_msg=QLineEdit(); esc_add=QPushButton("Escalate"); esc_ack=QPushButton("تأیید Escalation"); ack_id=QLineEdit();
        for lab,w in [("Exception ID",esc_id),("سطح",esc_level),("مخاطب",esc_target),("پیام",esc_msg),("Escalation ID برای تأیید",ack_id)]: af.addRow(lab,w)
        row=QHBoxLayout(); row.addWidget(esc_add); row.addWidget(esc_ack); af.addRow(row); el.addLayout(af)
        ex_summary=QLabel("-"); ex_summary.setStyleSheet("font-weight:900;padding:12px;background:white;border-radius:12px;"); el.addWidget(ex_summary)
        ex_table=QTableWidget(); el.addWidget(ex_table)
        def refresh_exceptions():
            rows=self.fleet.delivery_exceptions(ex_delivery.currentData()) if ex_delivery.currentData() else []
            self.make_table(ex_table,["ID","تحویل","دسته","شدت","وضعیت","علت","اثر","ثبت"],[(x.id,d.delivery_no,x.category,x.severity,x.status,x.reason,x.impact_minutes,x.detected_at) for x,d in rows])
            d=self.fleet.exception_dashboard(); ex_summary.setText(f"کل: {d['total']} | باز: {d['open']} | Escalated: {d['escalated']} | بسته: {d['resolved']} | بحرانی: {d['critical']} | اثر زمانی: {d['impact_minutes']} دقیقه | Escalation معلق: {d['pending_escalations']}")
        def add_exception():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت Exception ندارید."); return
            ok,msg=self.fleet.create_delivery_exception(ex_delivery.currentData(),ex_category.currentText(),ex_severity.currentText(),ex_reason.text(),ex_impact.text(),ex_owner.text(),self.session["username"]); QMessageBox.information(self,"Exception" if ok else "خطا",msg); refresh_exceptions()
        def resolve_exception():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت Exception ندارید."); return
            ok,msg=self.fleet.resolve_delivery_exception(ex_id.text(),ex_resolution.text(),self.session["username"]); QMessageBox.information(self,"Exception" if ok else "خطا",msg); refresh_exceptions()
        def escalate():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز Escalation ندارید."); return
            ok,msg=self.fleet.escalate_delivery_exception(esc_id.text(),esc_level.currentText(),esc_target.text(),esc_msg.text(),self.session["username"]); QMessageBox.information(self,"Escalation" if ok else "خطا",msg); refresh_exceptions()
        def acknowledge():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز تأیید Escalation ندارید."); return
            ok,msg=self.fleet.acknowledge_escalation(ack_id.text(),self.session["username"]); QMessageBox.information(self,"Escalation" if ok else "خطا",msg); refresh_exceptions()
        ex_add.clicked.connect(add_exception); ex_resolve.clicked.connect(resolve_exception); esc_add.clicked.connect(escalate); esc_ack.clicked.connect(acknowledge); ex_delivery.currentIndexChanged.connect(lambda _: refresh_exceptions()); refresh_exceptions(); tabs.addTab(ex_tab,"⚠️ Exceptions & SLA")

        perf_tab=QWidget(); pl=QVBoxLayout(perf_tab)
        pf=QHBoxLayout(); period=QLineEdit("30"); period.setMaximumWidth(90); prefresh=QPushButton("🔄 به‌روزرسانی KPI"); pexport_hint=QLabel("بازه روزانه"); pf.addWidget(QLabel("بازه (روز):")); pf.addWidget(period); pf.addWidget(pexport_hint); pf.addWidget(prefresh); pf.addStretch(); pl.addLayout(pf)
        kpi=QLabel(); kpi.setStyleSheet("font-size:15px;font-weight:900;background:white;padding:18px;border-radius:14px;"); pl.addWidget(kpi)
        ptable=QTableWidget(); pl.addWidget(ptable)
        dtable=QTableWidget(); pl.addWidget(dtable)
        vtable=QTableWidget(); pl.addWidget(vtable)
        def refresh_performance():
            try: days=max(1,int(period.text() or 30))
            except ValueError: days=30
            m=self.fleet.delivery_performance_dashboard(days)
            kpi.setText(f"تحویل کل: {m['total_deliveries']}  |  تحویل‌شده: {m['delivered']}  |  فعال: {m['active_deliveries']}  |  On-Time: {m['on_time_rate']}%  |  SLA: {m['sla_compliance_rate']}%  |  میانگین زمان: {m['avg_delivery_minutes']} دقیقه  |  میانگین تأخیر: {m['avg_delay_minutes']} دقیقه  |  Exception Rate: {m['exception_rate']}%  |  بحرانی: {m['critical_exceptions']}  |  مسافت: {m['total_distance_km']:,} km")
            drivers=self.fleet.driver_performance(days); self.make_table(dtable,["کد","راننده","سفر","تکمیل","مسافت","Route Score","تحویل","On-Time","Late","On-Time Rate"],[(x['code'],x['name'],x['trips'],x['completed'],x['distance_km'],x['avg_route_score'],x['deliveries'],x['on_time'],x['late'],f"{x['on_time_rate']}%") for x in drivers[:30]])
            vehicles=self.fleet.vehicle_performance(days); self.make_table(vtable,["خودرو","پلاک","نوع","سفر","تکمیل","مسافت","Route Score","بار تجمعی"],[(x['vehicle_no'],x['plate_no'],x['type'],x['trips'],x['completed'],x['distance_km'],x['avg_route_score'],x['load_kg']) for x in vehicles[:30]])
            trend=self.fleet.delivery_performance_trend(days); self.make_table(ptable,["تاریخ","تحویل","تکمیل","Late","Delay دقیقه"],[(x['date'],x['deliveries'],x['delivered'],x['late'],x['delay_minutes']) for x in trend[-60:]])
        pf.addStretch() if False else None
        prefresh.clicked.connect(refresh_performance); refresh_performance(); tabs.addTab(perf_tab,"📈 Performance & SLA Analytics")

        cost_tab=QWidget(); col=QVBoxLayout(cost_tab)
        cf=QFormLayout(); cost_delivery=QComboBox(); [cost_delivery.addItem(f"{x.delivery_no} — {x.status}",x.id) for x in self.fleet.deliveries()]
        cost_type=QComboBox(); cost_type.addItems(["Fuel","Driver","Toll","Maintenance","Carrier","Other"])
        cost_amount=QLineEdit("0"); cost_qty=QLineEdit("1"); cost_unit=QLineEdit("unit"); cost_ref=QLineEdit(); cost_notes=QLineEdit(); add_cost=QPushButton("ثبت هزینه")
        for lab,w in [("تحویل",cost_delivery),("نوع هزینه",cost_type),("مبلغ",cost_amount),("تعداد",cost_qty),("واحد",cost_unit),("مرجع",cost_ref),("توضیحات",cost_notes)]: cf.addRow(lab,w)
        cf.addRow(add_cost); col.addLayout(cf)
        rev_amount=QLineEdit("0"); rev_type=QComboBox(); rev_type.addItems(["Delivery","Freight","Service","Other"]); rev_ref=QLineEdit(); add_rev=QPushButton("ثبت درآمد")
        rf=QFormLayout(); rf.addRow("مبلغ درآمد",rev_amount); rf.addRow("نوع درآمد",rev_type); rf.addRow("مرجع",rev_ref); rf.addRow(add_rev); col.addLayout(rf)
        cost_days=QLineEdit("30"); cost_refresh=QPushButton("🔄 محاسبه سودآوری"); cost_summary=QLabel(); cost_summary.setStyleSheet("font-size:15px;font-weight:900;background:white;padding:16px;border-radius:14px;");
        rr=QHBoxLayout(); rr.addWidget(QLabel("بازه روز:")); rr.addWidget(cost_days); rr.addWidget(cost_refresh); rr.addStretch(); col.addLayout(rr); col.addWidget(cost_summary)
        cost_table=QTableWidget(); col.addWidget(cost_table)
        def refresh_profitability():
            try: days=max(1,int(cost_days.text() or 30))
            except ValueError: days=30
            m=self.fleet.delivery_profitability_dashboard(days); cost_summary.setText(f"تحویل: {m['deliveries']} | درآمد: {m['revenue']:,} | هزینه: {m['cost']:,} | سود/زیان: {m['margin']:,} | Margin: {m['margin_pct']}% | مسافت: {m['distance_km']:,} km | هزینه/km: {m['cost_per_km']:,} | سودده: {m['profitable']} | زیان‌ده: {m['loss_making']}")
            rows=self.fleet.delivery_profitability(period_days=days); self.make_table(cost_table,["تحویل","وضعیت","درآمد","هزینه","سود/زیان","Margin","سوخت","راننده","عوارض","تعمیرات","سایر","مسافت","هزینه/km"],[(x['delivery_no'],x['status'],f"{x['revenue']:,}",f"{x['cost']:,}",f"{x['margin']:,}",f"{x['margin_pct']}%",f"{x['fuel']:,}",f"{x['driver_cost']:,}",f"{x['toll']:,}",f"{x['maintenance']:,}",f"{x['other_cost']:,}",x['distance_km'],f"{x['cost_per_km']:,}") for x in rows[:100]])
        def add_delivery_cost():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت هزینه تحویل ندارید."); return
            ok,msg=self.fleet.add_delivery_cost(cost_delivery.currentData(),cost_type.currentText(),cost_amount.text(),"IRR",cost_qty.text(),cost_unit.text(),cost_ref.text(),cost_notes.text(),None,self.session["username"]); QMessageBox.information(self,"هزینه" if ok else "خطا",msg); refresh_profitability()
        def add_revenue():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت درآمد تحویل ندارید."); return
            ok,msg=self.fleet.add_delivery_revenue(cost_delivery.currentData(),rev_amount.text(),"IRR",rev_type.currentText(),rev_ref.text(),"",self.session["username"]); QMessageBox.information(self,"درآمد" if ok else "خطا",msg); refresh_profitability()
        add_cost.clicked.connect(add_delivery_cost); add_rev.clicked.connect(add_revenue); cost_refresh.clicked.connect(refresh_profitability); refresh_profitability(); tabs.addTab(cost_tab,"💰 Delivery Cost & Profitability")

        vp=QWidget(); vl=QVBoxLayout(vp); vform=QFormLayout(); vvehicle=QComboBox(); [vvehicle.addItem(f"{x.vehicle_no} — {x.plate_no}",x.id) for x in self.fleet.vehicles()]; vtype=QComboBox(); vtype.addItems(["Fuel","Maintenance","Driver","Insurance","Depreciation","Toll","Overhead","Other"]); vamount=QLineEdit("0"); vqty=QLineEdit("1"); vtrip=QLineEdit(); vref=QLineEdit(); vnotes=QLineEdit(); addvc=QPushButton("ثبت هزینه خودرو")
        for lab,w in [("خودرو",vvehicle),("نوع هزینه",vtype),("مبلغ",vamount),("تعداد",vqty),("Trip ID اختیاری",vtrip),("مرجع",vref),("یادداشت",vnotes)]: vform.addRow(lab,w)
        vform.addRow(addvc); vl.addLayout(vform); vsummary=QLabel(); vsummary.setStyleSheet("font-size:15px;font-weight:800;background:white;padding:18px;border-radius:14px;"); vl.addWidget(vsummary); vrefresh=QPushButton("به‌روزرسانی تحلیل"); vl.addWidget(vrefresh); vtable=QVBoxLayout(); vl.addLayout(vtable)
        def refresh_vehicle_profit():
            while vtable.count(): vtable.takeAt(0)
            days=365; m=self.fleet.vehicle_profitability_dashboard(days); vsummary.setText(f"خودرو: {m['vehicles']} | درآمد: {m['revenue']:,} | هزینه: {m['cost']:,} | سود/زیان: {m['margin']:,} | Margin: {m['margin_pct']}% | مسافت: {m['distance_km']:,} km | هزینه/km: {m['cost_per_km']:,} | سودده: {m['profitable']} | زیان‌ده: {m['loss_making']}")
            rows=self.fleet.vehicle_profitability(period_days=days); self.make_table(vtable,["خودرو","پلاک","سفر","تکمیل","مسافت","درآمد","هزینه","سود/زیان","Margin","Fuel","Maintenance","Driver","Toll","هزینه/km","km/L"],[(x['vehicle_no'],x['plate_no'],x['trips'],x['completed'],x['distance_km'],f"{x['revenue']:,}",f"{x['cost']:,}",f"{x['margin']:,}",f"{x['margin_pct']}%",f"{x['fuel_cost']:,}",f"{x['maintenance_cost']:,}",f"{x['driver_cost']:,}",f"{x['toll_cost']:,}",f"{x['cost_per_km']:,}",x['fuel_efficiency']) for x in rows[:100]])
        def add_vehicle_cost():
            if not self.can("fleet.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت هزینه ناوگان ندارید."); return
            ok,msg=self.fleet.add_vehicle_cost(vvehicle.currentData(),vtype.currentText(),vamount.text(),"IRR",vqty.text(),vtrip.text(),vref.text(),vnotes.text(),self.session["username"]); QMessageBox.information(self,"هزینه خودرو" if ok else "خطا",msg); refresh_vehicle_profit()
        addvc.clicked.connect(add_vehicle_cost); vrefresh.clicked.connect(refresh_vehicle_profit); refresh_vehicle_profit(); tabs.addTab(vp,"🚚 Vehicle Profitability")

        rp=QWidget(); rpl=QVBoxLayout(rp); rpf=QFormLayout(); rpvehicle=QComboBox(); [rpvehicle.addItem(f"{x.vehicle_no} — {x.plate_no}",x.id) for x in self.fleet.vehicles()]; rptarget=QLineEdit(datetime.utcnow().strftime('%Y-%m-%d')); rpstatus=QComboBox(); rpstatus.addItems(["Planned","Approved","In Progress","Completed","Cancelled"]); rppriority=QComboBox(); rppriority.addItems(["Low","Medium","High","Critical"]); rppurchase=QLineEdit('0'); rpsale=QLineEdit('0'); rpsavings=QLineEdit('0'); rpkeep=QLineEdit('0'); rpreplace=QLineEdit('0'); rphorizon=QLineEdit('36'); rpnotes=QLineEdit(); rpsave=QPushButton('ذخیره برنامه نوسازی')
        for lab,w in [("خودرو",rpvehicle),("تاریخ هدف (YYYY-MM-DD)",rptarget),("وضعیت",rpstatus),("اولویت",rppriority),("هزینه خرید جایگزین",rppurchase),("ارزش فروش خودرو فعلی",rpsale),("صرفه‌جویی سالانه پیش‌بینی‌شده",rpsavings),("هزینه سالانه ادامه بهره‌برداری",rpkeep),("هزینه سالانه خودرو جایگزین",rpreplace),("افق تحلیل (ماه)",rphorizon),("یادداشت",rpnotes)]: rpf.addRow(lab,w)
        rpf.addRow(rpsave); rpl.addLayout(rpf); rpsum=QLabel(); rpsum.setStyleSheet('font-size:15px;font-weight:800;background:white;padding:18px;border-radius:14px;'); rpl.addWidget(rpsum); rpref=QPushButton('🔄 تحلیل Keep vs Replace'); rpl.addWidget(rpref); rpt=QVBoxLayout(); rpl.addLayout(rpt)
        def refresh_replacement():
            while rpt.count(): rpt.takeAt(0)
            d=self.fleet.fleet_replacement_dashboard(); rpsum.setText(f"خودرو: {d['vehicles']} | تعویض فوری: {d['replace_now']} | برنامه‌ریزی تعویض: {d['plan_replacement']} | بودجه خالص: {d['budget']:,} | منفعت سالانه: {d['annual_benefit']:,} | خالص منفعت ۳ ساله: {d['net_3y']:,}")
            rows=self.fleet.fleet_replacement_analysis(); self.make_table(rpt,['خودرو','پلاک','سن ماه','سن %','km %','امتیاز تصمیم','اولویت','هزینه سالانه','هزینه/km','سرمایه خالص','منفعت سالانه','Payback سال','تاریخ هدف','پیشنهاد'],[(x['vehicle_no'],x['plate_no'],x['age_months'],f"{x['age_pct']}%",f"{x['km_pct']}%",f"{x['replacement_score']}%",x['priority'],f"{x['annual_operating_cost']:,}",f"{x['cost_per_km']:,}",f"{x['net_investment']:,}",f"{x['annual_benefit']:,}",x['payback_years'] if x['payback_years'] is not None else '—',x['target_date'],x['recommendation']) for x in rows[:100]])
        def save_replacement():
            if not self.can('fleet.manage'): QMessageBox.warning(self,'عدم دسترسی','مجوز مدیریت نوسازی ناوگان ندارید.'); return
            try: target=datetime.strptime(rptarget.text().strip(),'%Y-%m-%d') if rptarget.text().strip() else None
            except ValueError: QMessageBox.warning(self,'خطا','تاریخ هدف باید به صورت YYYY-MM-DD باشد.'); return
            ok,msg=self.fleet.upsert_replacement_plan(rpvehicle.currentData(),target,rpstatus.currentText(),rppriority.currentText(),rppurchase.text(),rpsale.text(),rpsavings.text(),rpkeep.text(),rpreplace.text(),rphorizon.text(),rpnotes.text(),self.session['username']); QMessageBox.information(self,'نوسازی' if ok else 'خطا',msg); refresh_replacement()
        rpsave.clicked.connect(save_replacement); rpref.clicked.connect(refresh_replacement); refresh_replacement(); tabs.addTab(rp,'🔄 Fleet Replacement Planning')

        life=QWidget(); ll=QVBoxLayout(life); lf=QFormLayout(); lvehicle=QComboBox(); [lvehicle.addItem(f"{x.vehicle_no} — {x.plate_no}",x.id) for x in self.fleet.vehicles()]; lacqdate=QLineEdit(datetime.utcnow().strftime('%Y-%m-%d')); lacq=QLineEdit('0'); lres=QLineEdit('0'); lmonths=QLineEdit('60'); lkm=QLineEdit('250000'); lthreshold=QLineEdit('80'); lnotes=QLineEdit(); save_life=QPushButton('ذخیره اطلاعات چرخه عمر')
        for lab,w in [('خودرو',lvehicle),('تاریخ خرید (YYYY-MM-DD)',lacqdate),('هزینه خرید',lacq),('ارزش اسقاط',lres),('عمر مفید (ماه)',lmonths),('عمر مفید (km)',lkm),('آستانه تعویض %',lthreshold),('یادداشت',lnotes)]: lf.addRow(lab,w)
        lf.addRow(save_life); ll.addLayout(lf)
        lsummary=QLabel(); lsummary.setStyleSheet('font-size:15px;font-weight:800;background:white;padding:18px;border-radius:14px;'); ll.addWidget(lsummary); lrefresh=QPushButton('🔄 محاسبه TCO و پیشنهاد تعویض'); ll.addWidget(lrefresh); ltable=QVBoxLayout(); ll.addLayout(ltable)
        def refresh_lifecycle():
            while ltable.count(): ltable.takeAt(0)
            d=self.fleet.vehicle_lifecycle_dashboard(); lsummary.setText(f"خودرو: {d['vehicles']} | سرمایه خرید: {d['acquisition_cost']:,} | استهلاک: {d['depreciation']:,} | ارزش دفتری: {d['book_value']:,} | هزینه عملیاتی: {d['operating_cost']:,} | Lifecycle Cost: {d['lifecycle_cost']:,} | کاندید تعویض: {d['replacement_candidates']}")
            rows=self.fleet.vehicle_lifecycle(); self.make_table(ltable,['خودرو','پلاک','سن ماه','سن %','مسافت','مصرف عمر km %','امتیاز تعویض','خرید','استهلاک','ارزش دفتری','هزینه عملیاتی','Lifecycle Cost','باقی‌مانده ماه','باقی‌مانده km','پیشنهاد'],[(x['vehicle_no'],x['plate_no'],x['age_months'],f"{x['age_pct']}%",f"{x['distance_km']:,}",f"{x['km_pct']}%",f"{x['replacement_score']}%",f"{x['acquisition_cost']:,}",f"{x['accumulated_depreciation']:,}",f"{x['book_value']:,}",f"{x['operating_cost']:,}",f"{x['lifecycle_cost']:,}",x['remaining_months'],f"{x['remaining_km']:,}",'تعویض' if x['replace_recommended'] else 'ادامه بهره‌برداری') for x in rows[:100]])
        def save_lifecycle():
            if not self.can('fleet.manage'): QMessageBox.warning(self,'عدم دسترسی','مجوز مدیریت چرخه عمر ناوگان ندارید.'); return
            try: acq_date=datetime.strptime(lacqdate.text().strip(),'%Y-%m-%d')
            except ValueError: QMessageBox.warning(self,'خطا','تاریخ خرید باید به صورت YYYY-MM-DD باشد.'); return
            ok,msg=self.fleet.upsert_vehicle_lifecycle(lvehicle.currentData(),acq_date,lacq.text(),lres.text(),lmonths.text(),lkm.text(),lthreshold.text(),'IRR',lnotes.text(),self.session['username']); QMessageBox.information(self,'چرخه عمر' if ok else 'خطا',msg); refresh_lifecycle()
        save_life.clicked.connect(save_lifecycle); lrefresh.clicked.connect(refresh_lifecycle); refresh_lifecycle(); tabs.addTab(life,'♻️ TCO & Lifecycle')

        # Phase82 — Fleet Asset Acquisition & Renewal Procurement
        proc=QWidget(); pl=QVBoxLayout(proc); pf=QFormLayout()
        preq=QComboBox(); preq.addItem('درخواست جدید',None); [preq.addItem(f"{x.request_no} — {x.vehicle_type} × {x.quantity} — {x.status}",x.id) for x in self.fleet.acquisition_requests()]
        ptype=QComboBox(); ptype.addItems(['Van','Truck','Pickup','Trailer','Motorcycle','Other'])
        pfuel=QComboBox(); pfuel.addItems(['Diesel','Gasoline','Hybrid','Electric','CNG','Other'])
        pqty=QLineEdit('1'); pbudget=QLineEdit('0'); preqdate=QLineEdit(datetime.utcnow().strftime('%Y-%m-%d')); pnotes=QLineEdit(); psave=QPushButton('ثبت درخواست خرید ناوگان')
        for lab,w in [('درخواست موجود',preq),('نوع خودرو',ptype),('نوع سوخت',pfuel),('تعداد',pqty),('بودجه هدف',pbudget),('تاریخ نیاز (YYYY-MM-DD)',preqdate),('یادداشت',pnotes)]: pf.addRow(lab,w)
        pf.addRow(psave); pl.addLayout(pf)
        of=QFormLayout(); psupplier=QComboBox(); [psupplier.addItem(f"{x.name} ({x.code})",x.id) for x in self.commerce.partners('Supplier')]
        pmodel=QLineEdit(); pprice=QLineEdit('0'); pdel=QLineEdit('0'); pwarranty=QLineEdit('0'); pfinance=QLineEdit('0'); pnotes2=QLineEdit(); osave=QPushButton('ثبت پیشنهاد تأمین‌کننده')
        for lab,w in [('تأمین‌کننده',psupplier),('مدل پیشنهادی',pmodel),('قیمت واحد',pprice),('تحویل (روز)',pdel),('گارانتی (ماه)',pwarranty),('هزینه تأمین مالی',pfinance),('یادداشت',pnotes2)]: of.addRow(lab,w)
        of.addRow(osave); pl.addLayout(of)
        psummary=QLabel(); psummary.setStyleSheet('font-size:15px;font-weight:800;background:white;padding:18px;border-radius:14px;'); pl.addWidget(psummary)
        pbtns=QHBoxLayout(); pref=QPushButton('🔄 مقایسه پیشنهادها'); pselect=QPushButton('🏆 انتخاب پیشنهاد'); ppo=QPushButton('🧾 ایجاد Purchase Order'); pbtns.addWidget(pref); pbtns.addWidget(pselect); pbtns.addWidget(ppo); pl.addLayout(pbtns)
        ptable=QVBoxLayout(); pl.addLayout(ptable)
        def refresh_proc():
            while ptable.count(): ptable.takeAt(0)
            d=self.fleet.fleet_procurement_dashboard(); psummary.setText(f"درخواست‌ها: {d['requests']} | باز/در حال بررسی: {d['open']} | سفارش‌شده: {d['ordered']} | بودجه هدف: {d['budget']:,} | ارزش انتخاب‌شده: {d['selected_value']:,} | پیشنهادها: {d['offers']}")
            rid=preq.currentData()
            if rid:
                rows=self.fleet.fleet_offer_comparison(rid); self.make_table(ptable,['تأمین‌کننده','مدل','تعداد','قیمت واحد','هزینه کل','تحویل روز','گارانتی ماه','امتیاز','وضعیت'],[(x['supplier'].name if x['supplier'] else '—',x['offer'].model_name,x['offer'].quantity,f"{x['offer'].unit_price:,}",f"{x['offer'].total_cost:,}",x['offer'].delivery_days,x['offer'].warranty_months,x['score'],x['offer'].status) for x in rows])
        def save_request():
            if not self.can('fleet.manage'): QMessageBox.warning(self,'عدم دسترسی','مجوز مدیریت خرید ناوگان ندارید.'); return
            try: required=datetime.strptime(preqdate.text().strip(),'%Y-%m-%d') if preqdate.text().strip() else None
            except ValueError: QMessageBox.warning(self,'خطا','تاریخ نیاز باید YYYY-MM-DD باشد.'); return
            ok,msg=self.fleet.create_acquisition_request(ptype.currentText(),pfuel.currentText(),pqty.text(),pbudget.text(),'IRR',required,None,pnotes.text(),self.session['username']); QMessageBox.information(self,'خرید ناوگان' if ok else 'خطا',msg); preq.clear(); preq.addItem('درخواست جدید',None); [preq.addItem(f"{x.request_no} — {x.vehicle_type} × {x.quantity} — {x.status}",x.id) for x in self.fleet.acquisition_requests()]; refresh_proc()
        def save_offer():
            if not self.can('fleet.manage'): QMessageBox.warning(self,'عدم دسترسی','مجوز مدیریت خرید ناوگان ندارید.'); return
            rid=preq.currentData()
            if not rid: QMessageBox.warning(self,'خطا','ابتدا یک درخواست خرید را انتخاب کنید.'); return
            ok,msg=self.fleet.add_fleet_supplier_offer(rid,psupplier.currentData(),pmodel.text(),pprice.text(),None,pdel.text(),pwarranty.text(),pfinance.text(),'IRR',pnotes2.text(),self.session['username']); QMessageBox.information(self,'پیشنهاد' if ok else 'خطا',msg); refresh_proc()
        def select_offer():
            if not self.can('fleet.manage'): QMessageBox.warning(self,'عدم دسترسی','مجوز مدیریت خرید ناوگان ندارید.'); return
            rid=preq.currentData(); rows=self.fleet.fleet_offer_comparison(rid) if rid else []
            if not rows: QMessageBox.warning(self,'خطا','پیشنهادی برای انتخاب وجود ندارد.'); return
            items=[f"{x['offer'].id} — {x['supplier'].name if x['supplier'] else '—'} — {x['offer'].model_name} — {x['offer'].total_cost:,}" for x in rows]
            choice,ok=QInputDialog.getItem(self,'انتخاب پیشنهاد','پیشنهاد:',items,0,False)
            if ok:
                oid=int(choice.split(' — ',1)[0]); good,msg=self.fleet.select_fleet_offer(oid,self.session['username']); QMessageBox.information(self,'انتخاب پیشنهاد' if good else 'خطا',msg); refresh_proc()
        def create_po():
            if not self.can('fleet.manage'): QMessageBox.warning(self,'عدم دسترسی','مجوز مدیریت خرید ناوگان ندارید.'); return
            rid=preq.currentData(); rows=self.fleet.fleet_offer_comparison(rid) if rid else []; selected=[x for x in rows if x['offer'].status=='Selected']
            if not selected: QMessageBox.warning(self,'خطا','ابتدا یک پیشنهاد را انتخاب کنید.'); return
            good,msg=self.fleet.create_fleet_purchase_order(selected[0]['offer'].id,self.session['username']); QMessageBox.information(self,'Purchase Order' if good else 'خطا',msg); refresh_proc()
        psave.clicked.connect(save_request); osave.clicked.connect(save_offer); pref.clicked.connect(refresh_proc); pselect.clicked.connect(select_offer); ppo.clicked.connect(create_po); preq.currentIndexChanged.connect(refresh_proc); refresh_proc(); tabs.addTab(proc,'🛒 Fleet Procurement')

        stab=QWidget(); sl=QVBoxLayout(stab); summary=QLabel(); summary.setStyleSheet("font-size:15px;font-weight:800;background:white;padding:18px;border-radius:14px;"); sl.addWidget(summary); refresh=QPushButton("به‌روزرسانی داشبورد"); sl.addWidget(refresh)
        def rs():
            d=self.fleet.dashboard(); summary.setText(f"خودرو: {d['vehicles']} | آماده: {d['available_vehicles']} | راننده: {d['drivers']} | سفر فعال: {d['active_trips']} | تحویل‌شده: {d['delivered']} | مسافت: {d['distance']:,} km | سوخت: {d['fuel_cost']:,} | تعمیرات: {d['maintenance_cost']:,} | مدارک خودرو منقضی: {d['expired_vehicle_docs']} | گواهینامه منقضی: {d['expired_driver_docs']}")
        refresh.clicked.connect(rs); rs(); tabs.addTab(stab,"📊 داشبورد")

    def logistics_page(self, layout):
        layout.addWidget(QLabel("Phase 71 — زنجیره تأمین، حمل‌ونقل و رهگیری لجستیک"))
        tabs=QTabWidget(); layout.addWidget(tabs)

        carriers_tab=QWidget(); cl=QVBoxLayout(carriers_tab); cf=QFormLayout()
        ccode=QLineEdit(); cname=QLineEdit(); cmode=QComboBox(); cmode.addItems(["Road","Sea","Air","Rail","Courier"]); ccontact=QLineEdit(); cphone=QLineEdit(); addc=QPushButton("ثبت شرکت حمل")
        for lab,w in [("کد",ccode),("نام",cname),("روش حمل",cmode),("تماس",ccontact),("تلفن",cphone)]: cf.addRow(lab,w)
        cf.addRow(addc); cl.addLayout(cf); ctable=QVBoxLayout(); cl.addLayout(ctable)
        def refresh_carriers():
            while ctable.count(): ctable.takeAt(0)
            self.make_table(ctable,["کد","نام","روش حمل","تماس","تلفن"],[(x.code,x.name,x.mode,x.contact,x.phone) for x in self.logistics.carriers()])
        def add_carrier():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.add_carrier(ccode.text(),cname.text(),cmode.currentText(),ccontact.text(),cphone.text(),self.session["username"]); QMessageBox.information(self,"شرکت حمل" if ok else "خطا",msg); refresh_carriers()
        addc.clicked.connect(add_carrier); refresh_carriers(); tabs.addTab(carriers_tab,"شرکت‌های حمل")

        routes_tab=QWidget(); rl=QVBoxLayout(routes_tab); rf=QFormLayout(); rcode=QLineEdit(); rorg=QLineEdit(); rdst=QLineEdit(); rmode=QComboBox(); rmode.addItems(["Road","Sea","Air","Rail"]); rdist=QLineEdit("0"); rdays=QLineEdit("0"); addr=QPushButton("ثبت مسیر")
        for lab,w in [("کد مسیر",rcode),("مبدأ",rorg),("مقصد",rdst),("روش حمل",rmode),("مسافت km",rdist),("مدت استاندارد روز",rdays)]: rf.addRow(lab,w)
        rf.addRow(addr); rl.addLayout(rf); rtable=QVBoxLayout(); rl.addLayout(rtable)
        def refresh_routes():
            while rtable.count(): rtable.takeAt(0)
            self.make_table(rtable,["کد","مبدأ","مقصد","حمل","مسافت","روز"],[(x.code,x.origin,x.destination,x.mode,x.distance_km,x.standard_days) for x in self.logistics.routes()])
        def add_route():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.add_route(rcode.text(),rorg.text(),rdst.text(),rmode.currentText(),rdist.text(),rdays.text(),self.session["username"]); QMessageBox.information(self,"مسیر" if ok else "خطا",msg); refresh_routes()
        addr.clicked.connect(add_route); refresh_routes(); tabs.addTab(routes_tab,"مسیرها")

        shipment_tab=QWidget(); sl=QVBoxLayout(shipment_tab); sf=QFormLayout(); trade=QComboBox(); trade.addItem("بدون اتصال به تجارت خارجی",None)
        for x,p in self.international_trade.shipments(): trade.addItem(f"{x.trade_no} — {p.name}",x.id)
        carrier=QComboBox(); carrier.addItem("بدون شرکت حمل",None); [carrier.addItem(f"{x.code} — {x.name}",x.id) for x in self.logistics.carriers(True)]
        route=QComboBox(); route.addItem("بدون مسیر",None); [route.addItem(f"{x.code} — {x.origin} → {x.destination}",x.id) for x in self.logistics.routes(True)]
        mode=QComboBox(); mode.addItems(["Road","Sea","Air","Rail","Courier"]); origin=QLineEdit(); dest=QLineEdit(); dep=QLineEdit(); arr=QLineEdit(); track=QLineEdit(); cur=QComboBox(); [cur.addItem(x.code,x.code) for x in self.fx.currencies(True)]; freight=QLineEdit("0"); addship=QPushButton("ایجاد محموله لجستیکی")
        for lab,w in [("محموله تجارت خارجی",trade),("شرکت حمل",carrier),("مسیر",route),("روش حمل",mode),("مبدأ",origin),("مقصد",dest),("تاریخ حرکت",dep),("تاریخ ورود",arr),("شماره رهگیری",track),("ارز",cur),("هزینه حمل",freight)]: sf.addRow(lab,w)
        sf.addRow(addship); sl.addLayout(sf); stable=QVBoxLayout(); sl.addLayout(stable)
        def refresh_shipments():
            while stable.count(): stable.takeAt(0)
            rows=self.logistics.shipments(); self.make_table(stable,["شماره","حمل","مبدأ","مقصد","رهگیری","حرکت","ETA","وضعیت","هزینه"],[(x.logistics_no,x.mode,x.origin,x.destination,x.tracking_no,x.planned_departure,x.estimated_arrival,x.status,f"{x.freight_cost:,} {x.currency}") for x,c,r in rows])
        def add_shipment():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.create_shipment(trade.currentData(),carrier.currentData(),route.currentData(),mode.currentText(),origin.text(),dest.text(),dep.text(),arr.text(),track.text(),cur.currentData(),freight.text(),self.session["username"]); QMessageBox.information(self,"محموله" if ok else "خطا",msg); refresh_shipments()
        addship.clicked.connect(add_shipment); refresh_shipments(); tabs.addTab(shipment_tab,"محموله‌ها")

        track_tab=QWidget(); tl=QVBoxLayout(track_tab); tf=QFormLayout(); selected=QComboBox(); [selected.addItem(f"{x.logistics_no} — {x.origin} → {x.destination} — {x.status}",x.id) for x,c,r in self.logistics.shipments()]; status=QComboBox(); status.addItems(["Planned","Booked","Picked Up","In Transit","Delayed","Arrived","Delivered","Cancelled"]); eta=QLineEdit(); event=QComboBox(); event.addItems(["Booked","Picked Up","Departed","In Transit","Customs","Arrived at Hub","Delivered","Delay"]); loc=QLineEdit(); etime=QLineEdit(); desc=QLineEdit(); change=QPushButton("به‌روزرسانی وضعیت"); add_event=QPushButton("ثبت رویداد رهگیری")
        tf.addRow("محموله",selected); tf.addRow("وضعیت",status); tf.addRow("ETA جدید",eta); tf.addRow(change); tf.addRow("رویداد",event); tf.addRow("مکان",loc); tf.addRow("زمان YYYY-MM-DD HH:MM",etime); tf.addRow("توضیح",desc); tf.addRow(add_event); tl.addLayout(tf); ttable=QVBoxLayout(); tl.addLayout(ttable)
        def refresh_tracking():
            while ttable.count(): ttable.takeAt(0)
            self.make_table(ttable,["زمان","رویداد","مکان","توضیح"],[(x.event_time,x.event_type,x.location,x.description) for x in self.logistics.tracking(selected.currentData())] if selected.currentData() else [])
        def change_status():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.set_status(selected.currentData(),status.currentText(),eta.text(),self.session["username"]); QMessageBox.information(self,"وضعیت" if ok else "خطا",msg); refresh_tracking()
        def add_tracking():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.add_tracking_event(selected.currentData(),event.currentText(),loc.text(),etime.text(),desc.text(),self.session["username"]); QMessageBox.information(self,"رهگیری" if ok else "خطا",msg); refresh_tracking()
        change.clicked.connect(change_status); add_event.clicked.connect(add_tracking); selected.currentIndexChanged.connect(lambda _: refresh_tracking()); refresh_tracking(); tabs.addTab(track_tab,"رهگیری و ETA")

        cost_tab=QWidget(); kl=QVBoxLayout(cost_tab); kf=QFormLayout(); kc=QComboBox(); [kc.addItem(f"{x.logistics_no} — {x.origin} → {x.destination}",x.id) for x,c,r in self.logistics.shipments()]; kt=QComboBox(); kt.addItems(["Freight","Fuel","Handling","Storage","Insurance","Toll","Demurrage","Other"]); ka=QLineEdit(); kcur=QComboBox(); [kcur.addItem(x.code,x.code) for x in self.fx.currencies(True)]; kr=QLineEdit("1"); kref=QLineEdit(); kadd=QPushButton("ثبت هزینه")
        for lab,w in [("محموله",kc),("نوع هزینه",kt),("مبلغ",ka),("ارز",kcur),("نرخ",kr),("مرجع",kref)]: kf.addRow(lab,w)
        kf.addRow(kadd); kl.addLayout(kf); ktable=QVBoxLayout(); kl.addLayout(ktable)
        def refresh_costs():
            while ktable.count(): ktable.takeAt(0)
            rows=self.logistics.costs(kc.currentData()) if kc.currentData() else []; self.make_table(ktable,["نوع","مبلغ","ارز","نرخ","مبلغ پایه","مرجع"],[(x.cost_type,f"{x.amount:,}",x.currency,x.exchange_rate,f"{x.base_amount:,}",x.reference) for x in rows])
        def add_cost():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.add_cost(kc.currentData(),kt.currentText(),ka.text(),kcur.currentData(),kr.text(),kref.text(),self.session["username"]); QMessageBox.information(self,"هزینه" if ok else "خطا",msg); refresh_costs()
        kadd.clicked.connect(add_cost); kc.currentIndexChanged.connect(lambda _: refresh_costs()); refresh_costs(); tabs.addTab(cost_tab,"هزینه حمل")

        container_tab=QWidget(); nl=QVBoxLayout(container_tab); nf=QFormLayout(); nno=QLineEdit(); ntype=QComboBox(); ntype.addItems(["20GP","40GP","40HC","45HC","Reefer","Other"]); nseal=QLineEdit(); nship=QComboBox(); nship.addItem("بدون اتصال",None); [nship.addItem(f"{x.logistics_no}",x.id) for x,c,r in self.logistics.shipments()]; nadd=QPushButton("ثبت کانتینر")
        for lab,w in [("شماره کانتینر",nno),("نوع",ntype),("شماره پلمب",nseal),("محموله",nship)]: nf.addRow(lab,w)
        nf.addRow(nadd); nl.addLayout(nf); ntab=QVBoxLayout(); nl.addLayout(ntab)
        def refresh_containers():
            while ntab.count(): ntab.takeAt(0)
            self.make_table(ntab,["کانتینر","نوع","پلمب","وضعیت","محموله"],[(x.container_no,x.container_type,x.seal_no,x.status,x.shipment_id) for x in self.logistics.containers()])
        def add_container():
            if not self.can("trade.manage"): QMessageBox.warning(self,"عدم دسترسی","مجوز مدیریت لجستیک ندارید."); return
            ok,msg=self.logistics.add_container(nno.text(),ntype.currentText(),nseal.text(),nship.currentData(),self.session["username"]); QMessageBox.information(self,"کانتینر" if ok else "خطا",msg); refresh_containers()
        nadd.clicked.connect(add_container); refresh_containers(); tabs.addTab(container_tab,"کانتینرها")

        dash_tab=QWidget(); dl=QVBoxLayout(dash_tab); dsummary=QLabel("-"); dsummary.setStyleSheet("font-weight:900;padding:14px;"); dl.addWidget(dsummary); refresh=QPushButton("به‌روزرسانی داشبورد"); dl.addWidget(refresh)
        def refresh_dash():
            d=self.logistics.dashboard(); dsummary.setText(f"کل محموله: {d['shipments']} | فعال: {d['active']} | تأخیر: {d['delayed']} | ETA گذشته: {d['overdue_eta']} | هزینه لجستیک: {d['cost']:,}")
        refresh.clicked.connect(refresh_dash); refresh_dash(); tabs.addTab(dash_tab,"داشبورد لجستیک")

    def procurement_planning_page(self, layout):
        can_manage=self.can("planning.manage")
        dash=self.procurement_planning.dashboard()
        summary=QLabel(f"درخواست خرید: {dash['requisitions']} | RFQ: {dash['rfqs']} | پیشنهادها: {dash['quotes']} | Purchase Order خودکار: {dash['purchase_orders']}")
        summary.setStyleSheet("font-weight:900;padding:12px;"); layout.addWidget(summary)
        tabs=QTabWidget(); layout.addWidget(tabs,1)

        reqtab=QWidget(); rl=QVBoxLayout(reqtab); rb=QPushButton("ایجاد درخواست از Supply Plan"); rb.setEnabled(can_manage); rl.addWidget(rb)
        table=QTableWidget(0,7); table.setHorizontalHeaderLabels(["ID","شماره","کالا","انبار","مقدار","اولویت","وضعیت"]); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); rl.addWidget(table,1)
        reqs=self.procurement_planning.requisitions()
        for r,p,w,sup in reqs:
            row=table.rowCount(); table.insertRow(row)
            vals=[r.id,r.request_no,p.name if p else "-",w.name if w else "-",r.quantity,r.priority,r.status]
            for c,v in enumerate(vals): table.setItem(row,c,QTableWidgetItem(str(v)))
        def create_req():
            with DBSessionLocal() as ss:
                candidates=ss.query(SupplyPlan).filter(SupplyPlan.suggested_purchase_qty>0, SupplyPlan.status.notin_(["Purchase Requested","Converted"])).order_by(SupplyPlan.id.desc()).limit(100).all()
                products={p.id:p.name for p in self.procurement_planning.products()}
            if not candidates: QMessageBox.information(self,"Procurement","هیچ Supply Plan ذخیره‌شده با نیاز خرید وجود ندارد."); return
            labels=[f"{x.plan_no} | {products.get(x.product_id,'-')} | خرید {x.suggested_purchase_qty}" for x in candidates]
            choice,ok=QInputDialog.getItem(self,"انتخاب Supply Plan","نیاز خرید",labels,0,False)
            if not ok:return
            idx=labels.index(choice); sid=candidates[idx].id
            ok,msg=self.procurement_planning.create_requisition_from_supply(sid,self.session.get("username","system")); QMessageBox.information(self,"Procurement",msg) if ok else QMessageBox.warning(self,"Procurement",msg)
        rb.clicked.connect(create_req); tabs.addTab(reqtab,"Purchase Requisition")

        rfqtab=QWidget(); ql=QVBoxLayout(rfqtab); form=QFormLayout(); reqbox=QComboBox(); [reqbox.addItem(f"{r.request_no} | {p.name if p else '-'} | {r.quantity}",r.id) for r,p,w,sup in reqs if r.status not in ("Converted","Cancelled")]; supplierbox=QComboBox(); [supplierbox.addItem(f"{s.name} ({s.code})",s.id) for s in self.procurement_planning.suppliers()]; days=QLineEdit("7"); form.addRow("درخواست",reqbox); form.addRow("تأمین‌کننده",supplierbox); form.addRow("مهلت پاسخ (روز)",days); make=QPushButton("ایجاد RFQ"); make.setEnabled(can_manage); form.addRow(make); ql.addLayout(form)
        rtable=QTableWidget(0,6); rtable.setHorizontalHeaderLabels(["RFQ","Request","کالا","وضعیت","مهلت","Quotes"]); rtable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); ql.addWidget(rtable,1)
        for rf,rr,p in self.procurement_planning.rfqs():
            row=rtable.rowCount(); rtable.insertRow(row); vals=[rf.rfq_no,rr.request_no if rr else '-',p.name if p else '-',rf.status,rf.due_date.strftime('%Y-%m-%d') if rf.due_date else '-',len(self.procurement_planning.quotes(rf.id))]
            for c,v in enumerate(vals): rtable.setItem(row,c,QTableWidgetItem(str(v)))
        def make_rfq():
            if not reqbox.currentData() or not supplierbox.currentData(): QMessageBox.warning(self,"RFQ","درخواست و تأمین‌کننده را انتخاب کنید."); return
            ok,msg=self.procurement_planning.create_rfq(reqbox.currentData(),[supplierbox.currentData()],int(days.text() or 7),self.session.get("username","system")); QMessageBox.information(self,"RFQ",msg) if ok else QMessageBox.warning(self,"RFQ",msg)
        make.clicked.connect(make_rfq); tabs.addTab(rfqtab,"RFQ")

        quotetab=QWidget(); vl=QVBoxLayout(quotetab); vf=QFormLayout(); rfqbox=QComboBox(); [rfqbox.addItem(f"{rf.rfq_no} | {p.name if p else '-'}",rf.id) for rf,rr,p in self.procurement_planning.rfqs()]; supq=QComboBox(); [supq.addItem(s.name,s.id) for s in self.procurement_planning.suppliers()]; price=QLineEdit(); qty=QLineEdit(); lead=QLineEdit("7"); warranty=QLineEdit("0"); financing=QLineEdit("0");
        for lab,w in [("RFQ",rfqbox),("تأمین‌کننده",supq),("قیمت واحد",price),("مقدار",qty),("Lead Time",lead),("Warranty (روز)",warranty),("هزینه تأمین مالی",financing)]: vf.addRow(lab,w)
        addq=QPushButton("ثبت پیشنهاد"); addq.setEnabled(can_manage); vf.addRow(addq); vl.addLayout(vf); qtable=QTableWidget(0,7); qtable.setHorizontalHeaderLabels(["ID","تأمین‌کننده","Qty","Unit Price","Lead","Quality","Score"]); qtable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); vl.addWidget(qtable,1)
        def refresh_quotes():
            qtable.setRowCount(0); rid=rfqbox.currentData()
            if not rid:return
            for q,s in self.procurement_planning.quotes(rid):
                row=qtable.rowCount(); qtable.insertRow(row); vals=[q.id,s.name if s else '-',q.quantity,f"{q.unit_price:,}",q.lead_time_days,q.quality_score,q.total_score]
                for c,v in enumerate(vals): qtable.setItem(row,c,QTableWidgetItem(str(v)))
        def add_quote():
            try:
                ok,msg=self.procurement_planning.add_quote(rfqbox.currentData(),supq.currentData(),price.text(),qty.text() or None,lead.text(),warranty.text(),financing.text(),self.session.get("username","system")); QMessageBox.information(self,"Quote",msg) if ok else QMessageBox.warning(self,"Quote",msg); refresh_quotes()
            except Exception as e: QMessageBox.warning(self,"Quote",str(e))
        addq.clicked.connect(add_quote); rfqbox.currentIndexChanged.connect(lambda _:refresh_quotes()); refresh_quotes(); tabs.addTab(quotetab,"Supplier Quotes")

        potab=QWidget(); pl=QVBoxLayout(potab); poform=QFormLayout(); quoteid=QLineEdit(); createpo=QPushButton("ایجاد Purchase Order از Quote"); createpo.setEnabled(can_manage); poform.addRow("Quote ID",quoteid); poform.addRow(createpo); pl.addLayout(poform); ptable=QTableWidget(0,5); ptable.setHorizontalHeaderLabels(["PO","Supplier","Total","Status","Expected Receipt"]); ptable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); pl.addWidget(ptable,1)
        def refresh_pos():
            ptable.setRowCount(0)
            with DBSessionLocal() as s:
                rows=s.query(CommercialDocument).filter(CommercialDocument.document_type=="PurchaseOrder",CommercialDocument.notes.like("%Automated Procurement%")).order_by(CommercialDocument.id.desc()).limit(100).all()
                for po in rows:
                    sup=s.get(BusinessPartner,po.partner_id); er=s.query(ProcurementExpectedReceipt).filter_by(purchase_order_id=po.id).first(); row=ptable.rowCount(); ptable.insertRow(row)
                    vals=[po.document_no,sup.name if sup else '-',f"{po.total:,}",po.status,er.expected_date.strftime('%Y-%m-%d') if er and er.expected_date else '-']
                    for c,v in enumerate(vals): ptable.setItem(row,c,QTableWidgetItem(str(v)))
        def make_po():
            try: ok,msg=self.procurement_planning.create_purchase_order(int(quoteid.text()),self.session.get("username","system")); QMessageBox.information(self,"Purchase Order",msg) if ok else QMessageBox.warning(self,"Purchase Order",msg); refresh_pos()
            except Exception as e: QMessageBox.warning(self,"Purchase Order",str(e))
        createpo.clicked.connect(make_po); refresh_pos(); tabs.addTab(potab,"Purchase Orders")

        dtab=QWidget(); dl=QVBoxLayout(dtab); ds=QLabel(); dl.addWidget(ds); db=QPushButton("به‌روزرسانی"); dl.addWidget(db)
        def refresh_d():
            d=self.procurement_planning.dashboard(); ds.setText(f"Requisitions: {d['requisitions']} | RFQs: {d['rfqs']} | Quotes: {d['quotes']} | Automated POs: {d['purchase_orders']}")
        db.clicked.connect(refresh_d); refresh_d(); tabs.addTab(dtab,"Dashboard")

def run():
    migrate_existing_schema()
    init_db()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)

    login = LoginWindow()
    login.show()
    holder = {}

    def open_main(session):
        try:
            main = MainWindow(session)
            holder["main"] = main
            main.logout_requested.connect(lambda: login.show())
            main.show()
        except Exception as exc:
            QMessageBox.critical(
                login,
                "خطای بارگذاری محیط اصلی",
                "ورود شما موفق بود، اما بارگذاری محیط اصلی با خطا مواجه شد.\n\n" + str(exc) + "\n\nTRACEBACK:\n" + traceback.format_exc()
            )

    login.authenticated.connect(open_main)
    sys.exit(app.exec())

