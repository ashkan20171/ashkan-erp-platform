from datetime import datetime
from sqlalchemy import create_engine, String, Integer, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from app.core.config import DB_PATH
from app.core.security import hash_password

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    full_name: Mapped[str] = mapped_column(String(160), default="")
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    require_password_change: Mapped[bool] = mapped_column(Boolean, default=False)
    email: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(50), default="")

class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(250), default="")
    title_fa: Mapped[str] = mapped_column(String(180), default="")
    title_en: Mapped[str] = mapped_column(String(180), default="")

class Permission(Base):
    __tablename__ = "permissions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(120), unique=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    title_fa: Mapped[str] = mapped_column(String(180), default="")
    title_en: Mapped[str] = mapped_column(String(180), default="")

class SecurityEvent(Base):
    __tablename__ = "security_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    username: Mapped[str] = mapped_column(String(100), default="system")
    event_type: Mapped[str] = mapped_column(String(80))
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RolePermission(Base):
    __tablename__ = "role_permissions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id"))
    granted: Mapped[bool] = mapped_column(Boolean, default=True)

class Workflow(Base):
    __tablename__ = "workflows"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    entity_type: Mapped[str] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class WorkflowStep(Base):
    __tablename__ = "workflow_steps"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"))
    step_no: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(160))
    approver_role: Mapped[str] = mapped_column(String(100), default="")
    condition_expression: Mapped[str] = mapped_column(Text, default="")
    sla_hours: Mapped[int] = mapped_column(Integer, default=24)
    escalation_role: Mapped[str] = mapped_column(String(100), default="Administrator")
    allow_delegation: Mapped[bool] = mapped_column(Boolean, default=True)
    allow_auto_approve: Mapped[bool] = mapped_column(Boolean, default=False)

class WorkflowDelegation(Base):
    __tablename__ = "workflow_delegations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_user: Mapped[str] = mapped_column(String(100), default="")
    to_user: Mapped[str] = mapped_column(String(100), default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class WorkflowEscalation(Base):
    __tablename__ = "workflow_escalations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("workflow_executions.id"))
    step_no: Mapped[int] = mapped_column(Integer, default=1)
    escalation_level: Mapped[int] = mapped_column(Integer, default=1)
    escalated_to: Mapped[str] = mapped_column(String(100), default="Administrator")
    reason: Mapped[str] = mapped_column(Text, default="SLA exceeded")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class WorkflowSLA(Base):
    __tablename__ = "workflow_slas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"), unique=True)
    step_hours: Mapped[int] = mapped_column(Integer, default=24)
    escalation_hours: Mapped[int] = mapped_column(Integer, default=48)
    escalation_role: Mapped[str] = mapped_column(String(100), default="Administrator")
    auto_approve: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_by: Mapped[str] = mapped_column(String(100), default="system")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"))
    entity_type: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str] = mapped_column(String(100))
    current_step: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(40), default="Pending")

class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180))
    message: Mapped[str] = mapped_column(Text, default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    document_type: Mapped[str] = mapped_column(String(100), default="General")
    path: Mapped[str] = mapped_column(String(500), default="")
    tags: Mapped[str] = mapped_column(String(500), default="")


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    path: Mapped[str] = mapped_column(String(700), default="")
    file_name: Mapped[str] = mapped_column(String(240), default="")
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    checksum: Mapped[str] = mapped_column(String(64), default="")
    change_note: Mapped[str] = mapped_column(Text, default="")
    uploaded_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DocumentAccess(Base):
    __tablename__ = "document_access"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    username: Mapped[str] = mapped_column(String(100))
    can_view: Mapped[bool] = mapped_column(Boolean, default=True)
    can_manage: Mapped[bool] = mapped_column(Boolean, default=False)

class DocumentLink(Base):
    __tablename__ = "document_links"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SystemSetting(Base):
    __tablename__ = "system_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(160), unique=True)
    value: Mapped[str] = mapped_column(Text, default="")

class ReportDefinition(Base):
    __tablename__ = "report_definitions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    source: Mapped[str] = mapped_column(String(120))
    columns: Mapped[str] = mapped_column(Text, default="")
    filters: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class ScheduledReport(Base):
    __tablename__ = "scheduled_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("report_definitions.id"))
    frequency: Mapped[str] = mapped_column(String(50))
    recipients: Mapped[str] = mapped_column(String(500), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


# Phase 114 — Enterprise Reporting
class EnterpriseReportTemplate(Base):
    __tablename__ = "enterprise_report_templates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(80), default="Management")
    source: Mapped[str] = mapped_column(String(100), default="ERP")
    description: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class EnterpriseReportRun(Base):
    __tablename__ = "enterprise_report_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("enterprise_report_templates.id"))
    run_no: Mapped[str] = mapped_column(String(80), unique=True)
    period_days: Mapped[int] = mapped_column(Integer, default=30)
    output_format: Mapped[str] = mapped_column(String(20), default="CSV")
    status: Mapped[str] = mapped_column(String(30), default="Completed")
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    file_path: Mapped[str] = mapped_column(String(700), default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class EnterpriseReportSchedule(Base):
    __tablename__ = "enterprise_report_schedules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("enterprise_report_templates.id"))
    frequency_minutes: Mapped[int] = mapped_column(Integer, default=1440)
    output_format: Mapped[str] = mapped_column(String(20), default="CSV")
    recipients: Mapped[str] = mapped_column(String(700), default="")
    next_run_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Currency(Base):
    __tablename__ = "currencies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    symbol: Mapped[str] = mapped_column(String(20), default="")
    is_base: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ExchangeRate(Base):
    __tablename__ = "exchange_rates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    base_currency: Mapped[str] = mapped_column(String(10), default="IRR")
    quote_currency: Mapped[str] = mapped_column(String(10), default="USD")
    rate: Mapped[int] = mapped_column(Integer, default=0)
    rate_scale: Mapped[int] = mapped_column(Integer, default=1)
    effective_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    source: Mapped[str] = mapped_column(String(100), default="Manual")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FXRevaluation(Base):
    __tablename__ = "fx_revaluations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("treasury_accounts.id"))
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    base_currency: Mapped[str] = mapped_column(String(10), default="IRR")
    balance: Mapped[int] = mapped_column(Integer, default=0)
    rate: Mapped[int] = mapped_column(Integer, default=0)
    rate_scale: Mapped[int] = mapped_column(Integer, default=1)
    base_value: Mapped[int] = mapped_column(Integer, default=0)
    previous_base_value: Mapped[int] = mapped_column(Integer, default=0)
    gain_loss: Mapped[int] = mapped_column(Integer, default=0)
    valuation_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(20), default="Calculated")
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("finance_journal_entries.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FinanceAccount(Base):
    __tablename__ = "finance_accounts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    account_type: Mapped[str] = mapped_column(String(40), default="Asset")
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("finance_accounts.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TreasuryAccount(Base):
    __tablename__ = "treasury_accounts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    account_type: Mapped[str] = mapped_column(String(20), default="Bank")  # Cash / Bank
    bank_name: Mapped[str] = mapped_column(String(160), default="")
    account_number: Mapped[str] = mapped_column(String(120), default="")
    iban: Mapped[str] = mapped_column(String(80), default="")
    currency: Mapped[str] = mapped_column(String(20), default="IRR")
    finance_account_id: Mapped[int | None] = mapped_column(ForeignKey("finance_accounts.id"), nullable=True)
    opening_balance: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TreasuryTransaction(Base):
    __tablename__ = "treasury_transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("treasury_accounts.id"))
    transaction_type: Mapped[str] = mapped_column(String(20))  # Deposit / Withdrawal / TransferIn / TransferOut / Adjustment
    amount: Mapped[int] = mapped_column(Integer, default=0)
    transaction_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reference: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    source_type: Mapped[str] = mapped_column(String(50), default="")
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    counter_account_id: Mapped[int | None] = mapped_column(ForeignKey("treasury_accounts.id"), nullable=True)
    reconciled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TreasuryCheck(Base):
    __tablename__ = "treasury_checks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("treasury_accounts.id"), nullable=True)
    check_no: Mapped[str] = mapped_column(String(100), unique=True)
    check_type: Mapped[str] = mapped_column(String(20), default="Received")  # Received / Issued
    party_name: Mapped[str] = mapped_column(String(180), default="")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    issue_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    due_date: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    bank_name: Mapped[str] = mapped_column(String(160), default="")
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class BankStatementLine(Base):
    __tablename__ = "bank_statement_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("treasury_accounts.id"))
    statement_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reference: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    external_id: Mapped[str] = mapped_column(String(120), default="")
    matched_transaction_id: Mapped[int | None] = mapped_column(ForeignKey("treasury_transactions.id"), nullable=True)
    matched_rule_id: Mapped[int | None] = mapped_column(ForeignKey("bank_match_rules.id"), nullable=True)
    match_status: Mapped[str] = mapped_column(String(30), default="Unmatched")  # Unmatched / Suggested / Matched / Imported
    match_note: Mapped[str] = mapped_column(String(300), default="")
    reconciled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class BankMatchRule(Base):
    __tablename__ = "bank_match_rules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    keyword: Mapped[str] = mapped_column(String(160), default="")
    direction: Mapped[str] = mapped_column(String(20), default="Any")  # Any / In / Out
    min_amount: Mapped[int] = mapped_column(Integer, default=0)
    max_amount: Mapped[int] = mapped_column(Integer, default=0)
    target_transaction_type: Mapped[str] = mapped_column(String(30), default="Deposit")
    description: Mapped[str] = mapped_column(String(300), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TreasuryCashCommitment(Base):
    __tablename__ = "treasury_cash_commitments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("treasury_accounts.id"), nullable=True)
    commitment_type: Mapped[str] = mapped_column(String(20), default="Inflow")  # Inflow / Outflow
    due_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(120), default="")
    category: Mapped[str] = mapped_column(String(80), default="Other")
    status: Mapped[str] = mapped_column(String(20), default="Open")
    source_type: Mapped[str] = mapped_column(String(50), default="Manual")
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TreasuryCashLimit(Base):
    __tablename__ = "treasury_cash_limits"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("treasury_accounts.id"))
    limit_type: Mapped[str] = mapped_column(String(30), default="MinimumBalance")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(20), default="IRR")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TreasuryForecastSnapshot(Base):
    __tablename__ = "treasury_forecast_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    forecast_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    horizon_days: Mapped[int] = mapped_column(Integer, default=30)
    scenario: Mapped[str] = mapped_column(String(30), default="Base")
    opening_cash: Mapped[int] = mapped_column(Integer, default=0)
    expected_inflow: Mapped[int] = mapped_column(Integer, default=0)
    expected_outflow: Mapped[int] = mapped_column(Integer, default=0)
    net_flow: Mapped[int] = mapped_column(Integer, default=0)
    closing_cash: Mapped[int] = mapped_column(Integer, default=0)
    minimum_projected_cash: Mapped[int] = mapped_column(Integer, default=0)
    risk_level: Mapped[str] = mapped_column(String(20), default="Low")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PaymentGateway(Base):
    __tablename__ = "payment_gateways"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    provider: Mapped[str] = mapped_column(String(80), default="Generic")
    gateway_type: Mapped[str] = mapped_column(String(40), default="Online")
    merchant_id: Mapped[str] = mapped_column(String(180), default="")
    callback_url: Mapped[str] = mapped_column(String(500), default="")
    api_base_url: Mapped[str] = mapped_column(String(500), default="")
    fee_percent: Mapped[int] = mapped_column(Integer, default=0)
    fee_fixed: Mapped[int] = mapped_column(Integer, default=0)
    settlement_days: Mapped[int] = mapped_column(Integer, default=1)
    webhook_secret: Mapped[str] = mapped_column(String(255), default="")
    verification_mode: Mapped[str] = mapped_column(String(30), default="Adapter")
    max_retry_attempts: Mapped[int] = mapped_column(Integer, default=3)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    gateway_id: Mapped[int] = mapped_column(ForeignKey("payment_gateways.id"))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(20), default="IRR")
    order_reference: Mapped[str] = mapped_column(String(120), default="")
    invoice_reference: Mapped[str] = mapped_column(String(120), default="")
    customer_name: Mapped[str] = mapped_column(String(180), default="")
    authority: Mapped[str] = mapped_column(String(180), default="")
    external_transaction_id: Mapped[str] = mapped_column(String(180), default="")
    status: Mapped[str] = mapped_column(String(30), default="Created")
    payment_url: Mapped[str] = mapped_column(String(800), default="")
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    settlement_amount: Mapped[int] = mapped_column(Integer, default=0)
    fee_amount: Mapped[int] = mapped_column(Integer, default=0)
    source_type: Mapped[str] = mapped_column(String(60), default="")
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    callback_payload: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PaymentSettlement(Base):
    __tablename__ = "payment_settlements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payment_transactions.id"))
    treasury_account_id: Mapped[int] = mapped_column(ForeignKey("treasury_accounts.id"))
    gross_amount: Mapped[int] = mapped_column(Integer, default=0)
    fee_amount: Mapped[int] = mapped_column(Integer, default=0)
    net_amount: Mapped[int] = mapped_column(Integer, default=0)
    settlement_reference: Mapped[str] = mapped_column(String(180), default="")
    settlement_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    treasury_transaction_id: Mapped[int | None] = mapped_column(ForeignKey("treasury_transactions.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PaymentWebhookEvent(Base):
    __tablename__ = "payment_webhook_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    gateway_id: Mapped[int] = mapped_column(ForeignKey("payment_gateways.id"))
    event_id: Mapped[str] = mapped_column(String(180), default="")
    event_type: Mapped[str] = mapped_column(String(80), default="")
    payment_reference: Mapped[str] = mapped_column(String(180), default="")
    payload: Mapped[str] = mapped_column(Text, default="")
    signature: Mapped[str] = mapped_column(String(255), default="")
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    processing_status: Mapped[str] = mapped_column(String(30), default="Received")
    processing_message: Mapped[str] = mapped_column(String(500), default="")
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PaymentVerificationAttempt(Base):
    __tablename__ = "payment_verification_attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payment_transactions.id"))
    attempt_no: Mapped[int] = mapped_column(Integer, default=1)
    provider: Mapped[str] = mapped_column(String(80), default="Generic")
    request_reference: Mapped[str] = mapped_column(String(180), default="")
    response_status: Mapped[str] = mapped_column(String(30), default="Pending")
    response_message: Mapped[str] = mapped_column(String(500), default="")
    external_transaction_id: Mapped[str] = mapped_column(String(180), default="")
    idempotency_key: Mapped[str] = mapped_column(String(180), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class JournalEntry(Base):
    __tablename__ = "finance_journal_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entry_no: Mapped[str] = mapped_column(String(40), unique=True)
    entry_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    description: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(30), default="Posted")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    source_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

class FiscalPeriod(Base):
    __tablename__ = "fiscal_periods"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    start_date: Mapped[datetime] = mapped_column(DateTime)
    end_date: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="Open")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class JournalLine(Base):
    __tablename__ = "finance_journal_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("finance_journal_entries.id"))
    account_id: Mapped[int] = mapped_column(ForeignKey("finance_accounts.id"))
    debit: Mapped[int] = mapped_column(Integer, default=0)
    credit: Mapped[int] = mapped_column(Integer, default=0)
    memo: Mapped[str] = mapped_column(String(300), default="")


class LedgerReconciliation(Base):
    __tablename__ = "ledger_reconciliations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    period_id: Mapped[int | None] = mapped_column(ForeignKey("fiscal_periods.id"), nullable=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("finance_accounts.id"))
    as_of_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    book_balance: Mapped[int] = mapped_column(Integer, default=0)
    external_balance: Mapped[int] = mapped_column(Integer, default=0)
    difference: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    prepared_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class BusinessPartner(Base):
    __tablename__ = "business_partners"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner_type: Mapped[str] = mapped_column(String(20))  # Customer / Supplier / Both
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    national_id: Mapped[str] = mapped_column(String(40), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    email: Mapped[str] = mapped_column(String(180), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    credit_limit: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CommercialDocument(Base):
    __tablename__ = "commercial_documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_no: Mapped[str] = mapped_column(String(50), unique=True)
    document_type: Mapped[str] = mapped_column(String(40)) # SalesInvoice / PurchaseOrder / PurchaseInvoice
    partner_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    document_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    subtotal: Mapped[int] = mapped_column(Integer, default=0)
    discount: Mapped[int] = mapped_column(Integer, default=0)
    tax: Mapped[int] = mapped_column(Integer, default=0)
    tax_code_id: Mapped[int | None] = mapped_column(ForeignKey("tax_codes.id"), nullable=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    paid_amount: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class CommercialLine(Base):
    __tablename__ = "commercial_document_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"))
    description: Mapped[str] = mapped_column(String(250))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int] = mapped_column(Integer, default=0)
    line_total: Mapped[int] = mapped_column(Integer, default=0)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)

class CommercialStockPosting(Base):
    __tablename__ = "commercial_stock_postings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"), unique=True)
    movement_id: Mapped[int] = mapped_column(ForeignKey("stock_movements.id"), unique=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CommercialPayment(Base):
    __tablename__ = "commercial_payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"))
    payment_type: Mapped[str] = mapped_column(String(20)) # Receipt / Payment
    amount: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(40), default="Cash")
    reference: Mapped[str] = mapped_column(String(120), default="")
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")


class PaymentSchedule(Base):
    __tablename__ = "payment_schedules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"))
    installment_no: Mapped[int] = mapped_column(Integer, default=1)
    due_date: Mapped[datetime] = mapped_column(DateTime)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    paid_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PromiseToPay(Base):
    __tablename__ = "promises_to_pay"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"))
    promised_date: Mapped[datetime] = mapped_column(DateTime)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CollectionAction(Base):
    __tablename__ = "collection_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"))
    action_type: Mapped[str] = mapped_column(String(40))
    action_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    result: Mapped[str] = mapped_column(String(40), default="Pending")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")


class TradeShipment(Base):
    __tablename__ = "trade_shipments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trade_no: Mapped[str] = mapped_column(String(60), unique=True)
    direction: Mapped[str] = mapped_column(String(20), default="Import")
    partner_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    document_id: Mapped[int | None] = mapped_column(ForeignKey("commercial_documents.id"), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    incoterm: Mapped[str] = mapped_column(String(20), default="EXW")
    origin_country: Mapped[str] = mapped_column(String(100), default="")
    destination_country: Mapped[str] = mapped_column(String(100), default="")
    port_of_loading: Mapped[str] = mapped_column(String(160), default="")
    port_of_discharge: Mapped[str] = mapped_column(String(160), default="")
    transport_mode: Mapped[str] = mapped_column(String(30), default="Sea")
    hs_code: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    expected_ship_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_ship_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expected_arrival_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_arrival_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TradeItem(Base):
    __tablename__ = "trade_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("trade_shipments.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int] = mapped_column(Integer, default=0)
    line_total: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    hs_code: Mapped[str] = mapped_column(String(30), default="")
    country_of_origin: Mapped[str] = mapped_column(String(100), default="")

class TradeCost(Base):
    __tablename__ = "trade_costs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("trade_shipments.id"))
    cost_type: Mapped[str] = mapped_column(String(50), default="Other")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    exchange_rate: Mapped[int] = mapped_column(Integer, default=1)
    base_amount: Mapped[int] = mapped_column(Integer, default=0)
    vendor: Mapped[str] = mapped_column(String(180), default="")
    reference: Mapped[str] = mapped_column(String(120), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CustomsDeclaration(Base):
    __tablename__ = "customs_declarations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("trade_shipments.id"))
    declaration_no: Mapped[str] = mapped_column(String(100), unique=True)
    declaration_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    customs_office: Mapped[str] = mapped_column(String(160), default="")
    regime: Mapped[str] = mapped_column(String(50), default="Import")
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    declared_value: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    hs_code: Mapped[str] = mapped_column(String(30), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CustomsCharge(Base):
    __tablename__ = "customs_charges"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    declaration_id: Mapped[int] = mapped_column(ForeignKey("customs_declarations.id"))
    charge_type: Mapped[str] = mapped_column(String(50), default="Duty")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    exchange_rate: Mapped[int] = mapped_column(Integer, default=1)
    base_amount: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(120), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ClearanceDocument(Base):
    __tablename__ = "clearance_documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("trade_shipments.id"))
    document_type: Mapped[str] = mapped_column(String(60))
    document_no: Mapped[str] = mapped_column(String(100), default="")
    issue_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LandedCostAllocation(Base):
    __tablename__ = "landed_cost_allocations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("trade_shipments.id"))
    trade_item_id: Mapped[int] = mapped_column(ForeignKey("trade_items.id"))
    allocation_method: Mapped[str] = mapped_column(String(30), default="Value")
    allocated_amount: Mapped[int] = mapped_column(Integer, default=0)
    total_item_cost: Mapped[int] = mapped_column(Integer, default=0)
    unit_landed_cost: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProductCategory(Base):
    __tablename__ = "product_categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class UnitOfMeasure(Base):
    __tablename__ = "units_of_measure"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(100))

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("product_categories.id"), nullable=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units_of_measure.id"), nullable=True)
    barcode: Mapped[str] = mapped_column(String(100), default="")
    sale_price: Mapped[int] = mapped_column(Integer, default=0)
    purchase_price: Mapped[int] = mapped_column(Integer, default=0)
    min_stock: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class Warehouse(Base):
    __tablename__ = "warehouses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    location: Mapped[str] = mapped_column(String(250), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    movement_type: Mapped[str] = mapped_column(String(30))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_cost: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InventoryCostLayer(Base):
    __tablename__ = "inventory_cost_layers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    source_movement_id: Mapped[int] = mapped_column(ForeignKey("stock_movements.id"), unique=True)
    source_type: Mapped[str] = mapped_column(String(30), default="RECEIPT")
    original_quantity: Mapped[int] = mapped_column(Integer, default=0)
    remaining_quantity: Mapped[int] = mapped_column(Integer, default=0)
    unit_cost: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InventoryCostAllocation(Base):
    __tablename__ = "inventory_cost_allocations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    issue_movement_id: Mapped[int] = mapped_column(ForeignKey("stock_movements.id"))
    layer_movement_id: Mapped[int] = mapped_column(ForeignKey("stock_movements.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    unit_cost: Mapped[int] = mapped_column(Integer, default=0)
    costing_method: Mapped[str] = mapped_column(String(30), default="FIFO")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    lot_no: Mapped[str] = mapped_column(String(100))
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    received_quantity: Mapped[int] = mapped_column(Integer, default=0)
    current_quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="Active")
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InventorySerial(Base):
    __tablename__ = "inventory_serials"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    serial_no: Mapped[str] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="InStock")
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class InventoryTrace(Base):
    __tablename__ = "inventory_traces"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_batches.id"), nullable=True)
    serial_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_serials.id"), nullable=True)
    movement_type: Mapped[str] = mapped_column(String(30))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class WarehouseLocation(Base):
    __tablename__ = "warehouse_locations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    code: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(140), default="")
    location_type: Mapped[str] = mapped_column(String(30), default="Storage")
    capacity_qty: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InventoryLocationBalance(Base):
    __tablename__ = "inventory_location_balances"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    location_id: Mapped[int] = mapped_column(ForeignKey("warehouse_locations.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class WarehouseTask(Base):
    __tablename__ = "warehouse_tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_no: Mapped[str] = mapped_column(String(60), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    task_type: Mapped[str] = mapped_column(String(30), default="PICK")
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    source_location_id: Mapped[int | None] = mapped_column(ForeignKey("warehouse_locations.id"), nullable=True)
    target_location_id: Mapped[int | None] = mapped_column(ForeignKey("warehouse_locations.id"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(25), default="Open")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    reference: Mapped[str] = mapped_column(String(120), default="")
    assigned_to: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class WarehousePack(Base):
    __tablename__ = "warehouse_packs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pack_no: Mapped[str] = mapped_column(String(60), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    reference: Mapped[str] = mapped_column(String(120), default="")
    package_type: Mapped[str] = mapped_column(String(40), default="Box")
    status: Mapped[str] = mapped_column(String(25), default="Packed")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class WarehousePackLine(Base):
    __tablename__ = "warehouse_pack_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pack_id: Mapped[int] = mapped_column(ForeignKey("warehouse_packs.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    barcode: Mapped[str] = mapped_column(String(100), default="")


class WarehouseScanSession(Base):
    __tablename__ = "warehouse_scan_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_no: Mapped[str] = mapped_column(String(70), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    operator: Mapped[str] = mapped_column(String(100), default="")
    device: Mapped[str] = mapped_column(String(100), default="Desktop Scanner")
    status: Mapped[str] = mapped_column(String(20), default="Open")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class WarehouseBarcodeScan(Base):
    __tablename__ = "warehouse_barcode_scans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("warehouse_scan_sessions.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    location_id: Mapped[int | None] = mapped_column(ForeignKey("warehouse_locations.id"), nullable=True)
    barcode: Mapped[str] = mapped_column(String(120), default="")
    action: Mapped[str] = mapped_column(String(30), default="LOOKUP")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="Accepted")
    message: Mapped[str] = mapped_column(String(250), default="")
    reference: Mapped[str] = mapped_column(String(120), default="")
    scanned_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")


class WarehouseWaveBatch(Base):
    __tablename__ = "warehouse_wave_batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_no: Mapped[str] = mapped_column(String(70), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    strategy: Mapped[str] = mapped_column(String(30), default="FIFO")
    status: Mapped[str] = mapped_column(String(25), default="Planned")
    task_count: Mapped[int] = mapped_column(Integer, default=0)
    total_quantity: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InventoryReplenishmentRule(Base):
    __tablename__ = "inventory_replenishment_rules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    min_qty: Mapped[int] = mapped_column(Integer, default=0)
    max_qty: Mapped[int] = mapped_column(Integer, default=0)
    reorder_qty: Mapped[int] = mapped_column(Integer, default=0)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Budget(Base):
    __tablename__ = "budgets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    fiscal_year: Mapped[int] = mapped_column(Integer)
    period_type: Mapped[str] = mapped_column(String(20), default="Monthly")
    period_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    department: Mapped[str] = mapped_column(String(140), default="عمومی")
    category: Mapped[str] = mapped_column(String(140), default="هزینه‌های عملیاتی")
    planned_amount: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinancialPlan(Base):
    __tablename__ = "financial_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    fiscal_year: Mapped[int] = mapped_column(Integer)
    scenario: Mapped[str] = mapped_column(String(30), default="Base")
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(25), default="Draft")
    base_plan_id: Mapped[int | None] = mapped_column(ForeignKey("financial_plans.id"), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinancialPlanLine(Base):
    __tablename__ = "financial_plan_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("financial_plans.id"))
    period_month: Mapped[int] = mapped_column(Integer)
    department: Mapped[str] = mapped_column(String(140), default="عمومی")
    category: Mapped[str] = mapped_column(String(140), default="عمومی")
    revenue_amount: Mapped[int] = mapped_column(Integer, default=0)
    expense_amount: Mapped[int] = mapped_column(Integer, default=0)
    capex_amount: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FinancialForecastSnapshot(Base):
    __tablename__ = "financial_forecast_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("financial_plans.id"))
    forecast_month: Mapped[int] = mapped_column(Integer)
    projected_revenue: Mapped[int] = mapped_column(Integer, default=0)
    projected_expense: Mapped[int] = mapped_column(Integer, default=0)
    projected_capex: Mapped[int] = mapped_column(Integer, default=0)
    projected_net: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[str] = mapped_column(String(20), default="Medium")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FixedAsset(Base):
    __tablename__ = "fixed_assets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(120), default="تجهیزات")
    acquisition_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    acquisition_cost: Mapped[int] = mapped_column(Integer, default=0)
    salvage_value: Mapped[int] = mapped_column(Integer, default=0)
    useful_life_months: Mapped[int] = mapped_column(Integer, default=60)
    depreciation_method: Mapped[str] = mapped_column(String(30), default="StraightLine")
    department: Mapped[str] = mapped_column(String(140), default="عمومی")
    location: Mapped[str] = mapped_column(String(180), default="")
    status: Mapped[str] = mapped_column(String(30), default="Active")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AssetDepreciation(Base):
    __tablename__ = "asset_depreciations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("fixed_assets.id"))
    period_key: Mapped[str] = mapped_column(String(20))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("finance_journal_entries.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MaintenancePlan(Base):
    __tablename__ = "maintenance_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("fixed_assets.id"))
    title: Mapped[str] = mapped_column(String(180))
    interval_days: Mapped[int] = mapped_column(Integer, default=30)
    last_service_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_service_date: Mapped[datetime] = mapped_column(DateTime)
    assigned_to: Mapped[str] = mapped_column(String(140), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MaintenanceWorkOrder(Base):
    __tablename__ = "maintenance_work_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_no: Mapped[str] = mapped_column(String(50), unique=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("fixed_assets.id"))
    plan_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_plans.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(20), default="Medium")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    reported_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    assigned_to: Mapped[str] = mapped_column(String(140), default="")
    labor_cost: Mapped[int] = mapped_column(Integer, default=0)
    parts_cost: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MaintenancePartUsage(Base):
    __tablename__ = "maintenance_part_usages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("maintenance_work_orders.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_cost: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MaintenanceMeterReading(Base):
    __tablename__ = "maintenance_meter_readings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("fixed_assets.id"))
    meter_type: Mapped[str] = mapped_column(String(40), default="hours")
    reading_value: Mapped[int] = mapped_column(Integer, default=0)
    reading_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MaintenanceDowntime(Base):
    __tablename__ = "maintenance_downtimes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("fixed_assets.id"))
    work_order_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_work_orders.id"), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason: Mapped[str] = mapped_column(String(240), default="")
    downtime_hours: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MaintenanceCostEntry(Base):
    __tablename__ = "maintenance_cost_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("fixed_assets.id"))
    work_order_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_work_orders.id"), nullable=True)
    cost_type: Mapped[str] = mapped_column(String(40), default="Other")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class HRDepartment(Base):
    __tablename__ = "hr_departments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    manager_name: Mapped[str] = mapped_column(String(160), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Employee(Base):
    __tablename__ = "employees"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(50), unique=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    national_id: Mapped[str] = mapped_column(String(30), default="")
    phone: Mapped[str] = mapped_column(String(50), default="")
    email: Mapped[str] = mapped_column(String(180), default="")
    department_id: Mapped[int | None] = mapped_column(ForeignKey("hr_departments.id"), nullable=True)
    job_title: Mapped[str] = mapped_column(String(140), default="")
    hire_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    contract_type: Mapped[str] = mapped_column(String(40), default="Permanent")
    base_salary: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    work_date: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default="Present")
    regular_hours: Mapped[int] = mapped_column(Integer, default=8)
    overtime_hours: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    leave_type: Mapped[str] = mapped_column(String(40), default="Annual")
    start_date: Mapped[datetime] = mapped_column(DateTime)
    end_date: Mapped[datetime] = mapped_column(DateTime)
    days: Mapped[int] = mapped_column(Integer, default=1)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    approved_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PayrollRun(Base):
    __tablename__ = "payroll_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    period_key: Mapped[str] = mapped_column(String(20), unique=True)
    employee_count: Mapped[int] = mapped_column(Integer, default=0)
    gross_total: Mapped[int] = mapped_column(Integer, default=0)
    deduction_total: Mapped[int] = mapped_column(Integer, default=0)
    net_total: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PayrollLine(Base):
    __tablename__ = "payroll_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payroll_run_id: Mapped[int] = mapped_column(ForeignKey("payroll_runs.id"))
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    base_salary: Mapped[int] = mapped_column(Integer, default=0)
    overtime_amount: Mapped[int] = mapped_column(Integer, default=0)
    deductions: Mapped[int] = mapped_column(Integer, default=0)
    net_salary: Mapped[int] = mapped_column(Integer, default=0)

class Contract(Base):
    __tablename__ = "contracts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_no: Mapped[str] = mapped_column(String(60), unique=True)
    title: Mapped[str] = mapped_column(String(220))
    contract_type: Mapped[str] = mapped_column(String(50), default="Commercial")
    party_name: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[datetime] = mapped_column(DateTime)
    end_date: Mapped[datetime] = mapped_column(DateTime)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(20), default="IRR")
    owner: Mapped[str] = mapped_column(String(140), default="")
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    approved_by: Mapped[str] = mapped_column(String(100), default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ContractObligation(Base):
    __tablename__ = "contract_obligations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"))
    title: Mapped[str] = mapped_column(String(200))
    due_date: Mapped[datetime] = mapped_column(DateTime)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    settled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ContractAttachment(Base):
    __tablename__ = "contract_attachments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id"))
    name: Mapped[str] = mapped_column(String(200))
    path: Mapped[str] = mapped_column(String(700))
    document_type: Mapped[str] = mapped_column(String(80), default="General")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(220))
    client_name: Mapped[str] = mapped_column(String(200), default="")
    manager: Mapped[str] = mapped_column(String(140), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    start_date: Mapped[datetime] = mapped_column(DateTime)
    end_date: Mapped[datetime] = mapped_column(DateTime)
    budget: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Planning")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProjectTask(Base):
    __tablename__ = "project_tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(220))
    assignee: Mapped[str] = mapped_column(String(140), default="")
    priority: Mapped[str] = mapped_column(String(20), default="Medium")
    status: Mapped[str] = mapped_column(String(30), default="Todo")
    start_date: Mapped[datetime] = mapped_column(DateTime)
    due_date: Mapped[datetime] = mapped_column(DateTime)
    estimated_hours: Mapped[int] = mapped_column(Integer, default=0)
    actual_hours: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProjectMilestone(Base):
    __tablename__ = "project_milestones"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(220))
    due_date: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    notes: Mapped[str] = mapped_column(Text, default="")

class ProjectExpense(Base):
    __tablename__ = "project_expenses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(220))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    expense_date: Mapped[datetime] = mapped_column(DateTime)
    category: Mapped[str] = mapped_column(String(80), default="General")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProjectCostEntry(Base):
    __tablename__ = "project_cost_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    cost_type: Mapped[str] = mapped_column(String(40), default="Expense")
    source_type: Mapped[str] = mapped_column(String(80), default="Manual")
    source_id: Mapped[str] = mapped_column(String(100), default="")
    description: Mapped[str] = mapped_column(String(240))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_cost: Mapped[int] = mapped_column(Integer, default=0)
    cost_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(30), default="Posted")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProjectRevenueEntry(Base):
    __tablename__ = "project_revenue_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    source_type: Mapped[str] = mapped_column(String(80), default="Manual")
    source_id: Mapped[str] = mapped_column(String(100), default="")
    description: Mapped[str] = mapped_column(String(240))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    revenue_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(30), default="Posted")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProjectBudgetSnapshot(Base):
    __tablename__ = "project_budget_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    snapshot_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    budget_amount: Mapped[int] = mapped_column(Integer, default=0)
    actual_cost: Mapped[int] = mapped_column(Integer, default=0)
    actual_revenue: Mapped[int] = mapped_column(Integer, default=0)
    forecast_cost: Mapped[int] = mapped_column(Integer, default=0)
    forecast_revenue: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"))
    entity_type: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str] = mapped_column(String(100))
    entity_title: Mapped[str] = mapped_column(String(220), default="")
    requester: Mapped[str] = mapped_column(String(100), default="system")
    current_step: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[str] = mapped_column(String(20), default="Normal")

class WorkflowActionLog(Base):
    __tablename__ = "workflow_action_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("workflow_executions.id"))
    step_no: Mapped[int] = mapped_column(Integer, default=1)
    actor: Mapped[str] = mapped_column(String(100), default="system")
    action: Mapped[str] = mapped_column(String(30))
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AutomationRule(Base):
    __tablename__ = "automation_rules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    event_key: Mapped[str] = mapped_column(String(100))
    action_type: Mapped[str] = mapped_column(String(40), default="Notify")
    target_user: Mapped[str] = mapped_column(String(100), default="")
    message_template: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AutomationExecution(Base):
    __tablename__ = "automation_executions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("automation_rules.id"))
    event_key: Mapped[str] = mapped_column(String(100))
    event_ref: Mapped[str] = mapped_column(String(120), default="")
    result: Mapped[str] = mapped_column(String(30), default="Success")
    details: Mapped[str] = mapped_column(Text, default="")
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ComplianceReview(Base):
    __tablename__ = "compliance_reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    review_no: Mapped[str] = mapped_column(String(80), unique=True)
    scope: Mapped[str] = mapped_column(String(160), default="Enterprise")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    findings_count: Mapped[int] = mapped_column(Integer, default=0)
    critical_findings: Mapped[int] = mapped_column(Integer, default=0)
    reviewed_by: Mapped[str] = mapped_column(String(100), default="system")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ComplianceEvidence(Base):
    __tablename__ = "compliance_evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(100), default="General")
    reference: Mapped[str] = mapped_column(String(300), default="")
    collected_by: Mapped[str] = mapped_column(String(100), default="system")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor: Mapped[str] = mapped_column(String(100), default="system")
    # Legacy AshkanERP databases may require username as a NOT NULL column.
    # Keep it synchronized with actor for backwards compatibility.
    username: Mapped[str] = mapped_column(String(100), default="system")
    action: Mapped[str] = mapped_column(String(160))
    entity: Mapped[str] = mapped_column(String(100), default="")
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 113 — Enterprise Integration Hub
class IntegrationEndpoint(Base):
    __tablename__ = "integration_endpoints"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    system_type: Mapped[str] = mapped_column(String(80), default="REST")
    base_url: Mapped[str] = mapped_column(String(500), default="")
    auth_type: Mapped[str] = mapped_column(String(40), default="None")
    auth_token: Mapped[str] = mapped_column(String(500), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15)
    retry_count: Mapped[int] = mapped_column(Integer, default=3)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class IntegrationJob(Base):
    __tablename__ = "integration_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    endpoint_id: Mapped[int] = mapped_column(ForeignKey("integration_endpoints.id"))
    name: Mapped[str] = mapped_column(String(160))
    operation: Mapped[str] = mapped_column(String(30), default="GET")
    path: Mapped[str] = mapped_column(String(500), default="")
    payload: Mapped[str] = mapped_column(Text, default="")
    schedule_minutes: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class IntegrationRun(Base):
    __tablename__ = "integration_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("integration_jobs.id"))
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    http_status: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    response_excerpt: Mapped[str] = mapped_column(Text, default="")
    error_message: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    triggered_by: Mapped[str] = mapped_column(String(100), default="system")

class IntegrationEvent(Base):
    __tablename__ = "integration_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    endpoint_id: Mapped[int | None] = mapped_column(ForeignKey("integration_endpoints.id"), nullable=True)
    direction: Mapped[str] = mapped_column(String(20), default="Inbound")
    event_type: Mapped[str] = mapped_column(String(100), default="Webhook")
    external_id: Mapped[str] = mapped_column(String(160), default="")
    payload: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Received")
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SecurityPolicy(Base):
    __tablename__ = "security_policies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    policy_key: Mapped[str] = mapped_column(String(100), unique=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    value: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[str] = mapped_column(String(100), default="system")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SecurityAccessReview(Base):
    __tablename__ = "security_access_reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    review_no: Mapped[str] = mapped_column(String(80), unique=True)
    scope: Mapped[str] = mapped_column(String(120), default="All Users")
    reviewer: Mapped[str] = mapped_column(String(100), default="system")
    status: Mapped[str] = mapped_column(String(40), default="Open")
    findings: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SecurityGovernanceEvent(Base):
    __tablename__ = "security_governance_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(100))
    severity: Mapped[str] = mapped_column(String(30), default="Medium")
    title: Mapped[str] = mapped_column(String(180))
    details: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), default="Open")
    owner: Mapped[str] = mapped_column(String(100), default="Administrator")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class CRMLead(Base):
    __tablename__ = "crm_leads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180), default="")
    company: Mapped[str] = mapped_column(String(180), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    email: Mapped[str] = mapped_column(String(180), default="")
    source: Mapped[str] = mapped_column(String(80), default="")
    stage: Mapped[str] = mapped_column(String(80), default="جدید")
    expected_value: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[str] = mapped_column(String(40), default="معمولی")
    owner: Mapped[str] = mapped_column(String(100), default="")
    partner_id: Mapped[int | None] = mapped_column(ForeignKey("business_partners.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CRMActivity(Base):
    __tablename__ = "crm_activities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("crm_leads.id"))
    activity_type: Mapped[str] = mapped_column(String(60), default="تماس")
    subject: Mapped[str] = mapped_column(String(180), default="")
    due_date: Mapped[str] = mapped_column(String(30), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CRMCase(Base):
    __tablename__ = "crm_cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    contact_name: Mapped[str] = mapped_column(String(180), default="")
    priority: Mapped[str] = mapped_column(String(40), default="عادی")
    status: Mapped[str] = mapped_column(String(60), default="باز")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SalesCampaign(Base):
    __tablename__ = "sales_campaigns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180), default="")
    channel: Mapped[str] = mapped_column(String(80), default="")
    budget: Mapped[int] = mapped_column(Integer, default=0)
    target_sales: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

# Phase 102 — Advanced CRM
class CRMOpportunity(Base):
    __tablename__ = "crm_opportunities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("crm_leads.id"), nullable=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("business_partners.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    stage: Mapped[str] = mapped_column(String(60), default="Qualification")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    probability: Mapped[int] = mapped_column(Integer, default=10)
    expected_close: Mapped[str] = mapped_column(String(30), default="")
    owner: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CRMCampaignMember(Base):
    __tablename__ = "crm_campaign_members"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("sales_campaigns.id"))
    lead_id: Mapped[int] = mapped_column(ForeignKey("crm_leads.id"))
    status: Mapped[str] = mapped_column(String(40), default="Target")
    attributed_value: Mapped[int] = mapped_column(Integer, default=0)
    converted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CRMTask(Base):
    __tablename__ = "crm_tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("crm_leads.id"), nullable=True)
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey("crm_opportunities.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    priority: Mapped[str] = mapped_column(String(30), default="Normal")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    due_date: Mapped[str] = mapped_column(String(30), default="")
    assigned_to: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

# Phase 103 — Advanced After-Sales & Field Service
class ServiceWarranty(Base):
    __tablename__ = "service_warranties"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    asset_reference: Mapped[str] = mapped_column(String(160), default="")
    product_name: Mapped[str] = mapped_column(String(180), default="")
    serial_no: Mapped[str] = mapped_column(String(120), default="")
    start_date: Mapped[str] = mapped_column(String(30), default="")
    end_date: Mapped[str] = mapped_column(String(30), default="")
    coverage: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ServiceRequest(Base):
    __tablename__ = "service_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_no: Mapped[str] = mapped_column(String(60), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    warranty_id: Mapped[int | None] = mapped_column(ForeignKey("service_warranties.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(30), default="Normal")
    status: Mapped[str] = mapped_column(String(40), default="Open")
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    channel: Mapped[str] = mapped_column(String(40), default="Portal")
    assigned_to: Mapped[str] = mapped_column(String(100), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ServiceWorkOrder(Base):
    __tablename__ = "service_work_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("service_requests.id"))
    work_order_no: Mapped[str] = mapped_column(String(60), unique=True)
    technician: Mapped[str] = mapped_column(String(100), default="")
    scheduled_date: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(40), default="Planned")
    labor_cost: Mapped[int] = mapped_column(Integer, default=0)
    parts_cost: Mapped[int] = mapped_column(Integer, default=0)
    resolution: Mapped[str] = mapped_column(Text, default="")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ServicePartUsage(Base):
    __tablename__ = "service_part_usages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("service_work_orders.id"))
    part_name: Mapped[str] = mapped_column(String(180), default="")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_cost: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ServiceActivity(Base):
    __tablename__ = "service_activities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("service_requests.id"))
    activity_type: Mapped[str] = mapped_column(String(50), default="Call")
    note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ServiceSLA(Base):
    __tablename__ = "service_slas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    priority: Mapped[str] = mapped_column(String(30), default="Normal")
    response_hours: Mapped[int] = mapped_column(Integer, default=24)
    resolution_hours: Mapped[int] = mapped_column(Integer, default=72)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class SalesQuote(Base):
    __tablename__ = "sales_quotes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180), default="")
    partner_name: Mapped[str] = mapped_column(String(180), default="")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(60), default="پیش‌نویس")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SalesForecast(Base):
    __tablename__ = "sales_forecasts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    month: Mapped[str] = mapped_column(String(20), unique=True)
    forecast: Mapped[int] = mapped_column(Integer, default=0)
    actual: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 83 — Enterprise ERP domain expansion
class PurchaseRequisition(Base):
    __tablename__ = "purchase_requisitions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_no: Mapped[str] = mapped_column(String(60), unique=True)
    requester: Mapped[str] = mapped_column(String(120), default="")
    department: Mapped[str] = mapped_column(String(120), default="")
    needed_by: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    estimated_amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingBOM(Base):
    __tablename__ = "manufacturing_boms"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    version: Mapped[str] = mapped_column(String(40), default="1.0")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    effective_from: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class ManufacturingBOMLine(Base):
    __tablename__ = "manufacturing_bom_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bom_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_boms.id"))
    component_product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    scrap_pct: Mapped[int] = mapped_column(Integer, default=0)
    operation: Mapped[str] = mapped_column(String(120), default="")

class ManufacturingWorkOrder(Base):
    __tablename__ = "manufacturing_work_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_no: Mapped[str] = mapped_column(String(60), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    bom_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_boms.id"), nullable=True)
    planned_qty: Mapped[int] = mapped_column(Integer, default=1)
    produced_qty: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    planned_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    planned_finish: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_finish: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class ManufacturingMaterialIssue(Base):
    __tablename__ = "manufacturing_material_issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    issue_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reference: Mapped[str] = mapped_column(String(150), default="")

class ManufacturingProductionReceipt(Base):
    __tablename__ = "manufacturing_production_receipts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    receipt_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reference: Mapped[str] = mapped_column(String(150), default="")

class ManufacturingWorkCenter(Base):
    __tablename__ = "manufacturing_work_centers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    capacity_hours: Mapped[int] = mapped_column(Integer, default=8)
    hourly_rate: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Active")
    notes: Mapped[str] = mapped_column(Text, default="")

class ManufacturingRouting(Base):
    __tablename__ = "manufacturing_routings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    version: Mapped[str] = mapped_column(String(40), default="1.0")
    status: Mapped[str] = mapped_column(String(30), default="Active")
    notes: Mapped[str] = mapped_column(Text, default="")

class ManufacturingRoutingOperation(Base):
    __tablename__ = "manufacturing_routing_operations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    routing_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_routings.id"))
    sequence_no: Mapped[int] = mapped_column(Integer, default=10)
    operation_name: Mapped[str] = mapped_column(String(160))
    work_center_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_work_centers.id"), nullable=True)
    setup_minutes: Mapped[int] = mapped_column(Integer, default=0)
    run_minutes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Active")

class ManufacturingMRPPlan(Base):
    __tablename__ = "manufacturing_mrp_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_no: Mapped[str] = mapped_column(String(70), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    demand_qty: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingMRPRequirement(Base):
    __tablename__ = "manufacturing_mrp_requirements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_mrp_plans.id"))
    component_product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    gross_requirement: Mapped[int] = mapped_column(Integer, default=0)
    available_qty: Mapped[int] = mapped_column(Integer, default=0)
    planned_supply: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Shortage")

class ManufacturingCapacityPlan(Base):
    __tablename__ = "manufacturing_capacity_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    operation_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_routing_operations.id"), nullable=True)
    work_center_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_work_centers.id"), nullable=True)
    planned_start: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    planned_finish: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    required_minutes: Mapped[int] = mapped_column(Integer, default=0)
    available_minutes: Mapped[int] = mapped_column(Integer, default=0)
    utilization_pct: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingPlannedOrder(Base):
    __tablename__ = "manufacturing_planned_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_no: Mapped[str] = mapped_column(String(70), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    source_mrp_plan_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_mrp_plans.id"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    shortage_qty: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingWIPSnapshot(Base):
    __tablename__ = "manufacturing_wip_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    snapshot_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    planned_qty: Mapped[int] = mapped_column(Integer, default=0)
    produced_qty: Mapped[int] = mapped_column(Integer, default=0)
    material_cost: Mapped[int] = mapped_column(Integer, default=0)
    conversion_cost: Mapped[int] = mapped_column(Integer, default=0)
    wip_value: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class ManufacturingProductionCost(Base):
    __tablename__ = "manufacturing_production_costs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    cost_type: Mapped[str] = mapped_column(String(60), default="Other")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(150), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingOperationExecution(Base):
    __tablename__ = "manufacturing_operation_executions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    operation_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_routing_operations.id"))
    work_center_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_work_centers.id"), nullable=True)
    operator_name: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(30), default="Ready")
    planned_qty: Mapped[int] = mapped_column(Integer, default=0)
    good_qty: Mapped[int] = mapped_column(Integer, default=0)
    scrap_qty: Mapped[int] = mapped_column(Integer, default=0)
    rework_qty: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingTimeEntry(Base):
    __tablename__ = "manufacturing_time_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_orders.id"))
    operation_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_routing_operations.id"), nullable=True)
    work_center_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_work_centers.id"), nullable=True)
    operator_name: Mapped[str] = mapped_column(String(120), default="")
    time_type: Mapped[str] = mapped_column(String(30), default="Labor")
    minutes: Mapped[int] = mapped_column(Integer, default=0)
    rate: Mapped[int] = mapped_column(Integer, default=0)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ManufacturingDowntime(Base):
    __tablename__ = "manufacturing_downtimes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_order_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturing_work_orders.id"), nullable=True)
    work_center_id: Mapped[int] = mapped_column(ForeignKey("manufacturing_work_centers.id"))
    reason: Mapped[str] = mapped_column(String(120), default="Other")
    minutes: Mapped[int] = mapped_column(Integer, default=0)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class QualityInspection(Base):
    __tablename__ = "quality_inspections"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_no: Mapped[str] = mapped_column(String(60), unique=True)
    entity_type: Mapped[str] = mapped_column(String(80), default="Product")
    entity_id: Mapped[str] = mapped_column(String(100), default="")
    inspection_type: Mapped[str] = mapped_column(String(80), default="Incoming")
    result: Mapped[str] = mapped_column(String(30), default="Pending")
    inspector: Mapped[str] = mapped_column(String(120), default="")
    inspected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[str] = mapped_column(Text, default="")

class QualityInspectionParameter(Base):
    __tablename__ = "quality_inspection_parameters"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("quality_inspections.id"))
    parameter_name: Mapped[str] = mapped_column(String(160), default="")
    specification: Mapped[str] = mapped_column(String(180), default="")
    measured_value: Mapped[str] = mapped_column(String(120), default="")
    unit: Mapped[str] = mapped_column(String(40), default="")
    result: Mapped[str] = mapped_column(String(30), default="Pending")
    notes: Mapped[str] = mapped_column(Text, default="")

class QualitySample(Base):
    __tablename__ = "quality_samples"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("quality_inspections.id"))
    sample_no: Mapped[str] = mapped_column(String(60), default="")
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    accepted_qty: Mapped[int] = mapped_column(Integer, default=0)
    rejected_qty: Mapped[int] = mapped_column(Integer, default=0)
    result: Mapped[str] = mapped_column(String(30), default="Pending")
    notes: Mapped[str] = mapped_column(Text, default="")

class QualityDisposition(Base):
    __tablename__ = "quality_dispositions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("quality_inspections.id"))
    disposition: Mapped[str] = mapped_column(String(40), default="Release")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    decided_by: Mapped[str] = mapped_column(String(120), default="system")
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class QualityHold(Base):
    __tablename__ = "quality_holds"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("quality_inspections.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Quarantine")
    reference: Mapped[str] = mapped_column(String(150), default="")
    released_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    released_by: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class QualityCAPA(Base):
    __tablename__ = "quality_capa"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    capa_no: Mapped[str] = mapped_column(String(60), unique=True)
    nonconformance_id: Mapped[int | None] = mapped_column(ForeignKey("quality_nonconformances.id"), nullable=True)
    capa_type: Mapped[str] = mapped_column(String(30), default="Corrective")
    owner: Mapped[str] = mapped_column(String(120), default="")
    action: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    effectiveness: Mapped[str] = mapped_column(String(30), default="Pending")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")

class QualityNonconformance(Base):
    __tablename__ = "quality_nonconformances"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nc_no: Mapped[str] = mapped_column(String(60), unique=True)
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("quality_inspections.id"), nullable=True)
    severity: Mapped[str] = mapped_column(String(30), default="Medium")
    category: Mapped[str] = mapped_column(String(100), default="General")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    root_cause: Mapped[str] = mapped_column(Text, default="")
    corrective_action: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class ServiceTicket(Base):
    __tablename__ = "service_tickets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_no: Mapped[str] = mapped_column(String(60), unique=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("business_partners.id"), nullable=True)
    subject: Mapped[str] = mapped_column(String(220), default="")
    priority: Mapped[str] = mapped_column(String(30), default="Normal")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    assigned_to: Mapped[str] = mapped_column(String(120), default="")
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")

class TaxCode(Base):
    __tablename__ = "tax_codes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    tax_type: Mapped[str] = mapped_column(String(40), default="VAT")
    rate: Mapped[int] = mapped_column(Integer, default=0)
    recoverable_pct: Mapped[int] = mapped_column(Integer, default=100)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class TaxTransaction(Base):
    __tablename__ = "tax_transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tax_code_id: Mapped[int] = mapped_column(ForeignKey("tax_codes.id"))
    source_type: Mapped[str] = mapped_column(String(80), default="Invoice")
    source_id: Mapped[str] = mapped_column(String(100), default="")
    taxable_amount: Mapped[int] = mapped_column(Integer, default=0)
    tax_amount: Mapped[int] = mapped_column(Integer, default=0)
    direction: Mapped[str] = mapped_column(String(20), default="Output")
    tax_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(30), default="Open")

class TaxExemption(Base):
    __tablename__ = "tax_exemptions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner_id: Mapped[int | None] = mapped_column(ForeignKey("business_partners.id"), nullable=True)
    tax_code_id: Mapped[int | None] = mapped_column(ForeignKey("tax_codes.id"), nullable=True)
    exemption_no: Mapped[str] = mapped_column(String(80), unique=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    exemption_pct: Mapped[int] = mapped_column(Integer, default=100)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Active")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class TaxReturn(Base):
    __tablename__ = "tax_returns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    return_no: Mapped[str] = mapped_column(String(80), unique=True)
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    tax_type: Mapped[str] = mapped_column(String(40), default="VAT")
    output_tax: Mapped[int] = mapped_column(Integer, default=0)
    input_tax: Mapped[int] = mapped_column(Integer, default=0)
    adjustments: Mapped[int] = mapped_column(Integer, default=0)
    net_tax: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    filed_by: Mapped[str] = mapped_column(String(100), default="")
    filed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ExpenseClaim(Base):
    __tablename__ = "expense_claims"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    claim_no: Mapped[str] = mapped_column(String(60), unique=True)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(100), default="General")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    expense_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    approved_by: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")

class SalesChannel(Base):
    __tablename__ = "sales_channels"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    channel_type: Mapped[str] = mapped_column(String(40), default="POS")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class OmnichannelOrder(Base):
    __tablename__ = "omnichannel_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_no: Mapped[str] = mapped_column(String(60), unique=True)
    channel_id: Mapped[int] = mapped_column(ForeignKey("sales_channels.id"))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("business_partners.id"), nullable=True)
    total_amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    status: Mapped[str] = mapped_column(String(30), default="New")
    ordered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DemandForecast(Base):
    __tablename__ = "demand_forecasts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    forecast_qty: Mapped[int] = mapped_column(Integer, default=0)
    method: Mapped[str] = mapped_column(String(50), default="Manual")
    confidence_pct: Mapped[int] = mapped_column(Integer, default=0)

class DemandHistory(Base):
    __tablename__ = "demand_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    demand_qty: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(40), default="Sales")
    reference: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SafetyStockPolicy(Base):
    __tablename__ = "safety_stock_policies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7)
    service_level_pct: Mapped[int] = mapped_column(Integer, default=95)
    safety_stock_qty: Mapped[int] = mapped_column(Integer, default=0)
    reorder_point_qty: Mapped[int] = mapped_column(Integer, default=0)
    min_order_qty: Mapped[int] = mapped_column(Integer, default=0)
    order_multiple: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SupplyPlan(Base):
    __tablename__ = "supply_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_no: Mapped[str] = mapped_column(String(60), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    plan_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    forecast_qty: Mapped[int] = mapped_column(Integer, default=0)
    on_hand_qty: Mapped[int] = mapped_column(Integer, default=0)
    reserved_qty: Mapped[int] = mapped_column(Integer, default=0)
    safety_stock_qty: Mapped[int] = mapped_column(Integer, default=0)
    net_requirement_qty: Mapped[int] = mapped_column(Integer, default=0)
    suggested_purchase_qty: Mapped[int] = mapped_column(Integer, default=0)
    suggested_production_qty: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(40), default="Forecast")
    status: Mapped[str] = mapped_column(String(30), default="Proposed")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ReplenishmentPlan(Base):
    __tablename__ = "replenishment_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_no: Mapped[str] = mapped_column(String(60), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    required_qty: Mapped[int] = mapped_column(Integer, default=0)
    suggested_qty: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(50), default="Forecast")
    status: Mapped[str] = mapped_column(String(30), default="Proposed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    billing_cycle: Mapped[str] = mapped_column(String(30), default="Monthly")
    price: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class CustomerSubscription(Base):
    __tablename__ = "customer_subscriptions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    subscription_no: Mapped[str] = mapped_column(String(60), unique=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("subscription_plans.id"))
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    start_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Active")

class LegalEntity(Base):
    __tablename__ = "legal_entities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    legal_name: Mapped[str] = mapped_column(String(220), default="")
    country: Mapped[str] = mapped_column(String(80), default="Iran")
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    tax_id: Mapped[str] = mapped_column(String(100), default="")
    is_parent: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class EntityUserAccess(Base):
    __tablename__ = "entity_user_access"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("legal_entities.id"))
    username: Mapped[str] = mapped_column(String(100))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class IntercompanyTransaction(Base):
    __tablename__ = "intercompany_transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_entity: Mapped[str] = mapped_column(String(120))
    target_entity: Mapped[str] = mapped_column(String(120))
    reference: Mapped[str] = mapped_column(String(150), default="")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    transaction_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    elimination_status: Mapped[str] = mapped_column(String(30), default="Pending")

class ConsolidationRun(Base):
    __tablename__ = "consolidation_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_no: Mapped[str] = mapped_column(String(60), unique=True)
    period_name: Mapped[str] = mapped_column(String(100), default="")
    entity_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    total_revenue: Mapped[int] = mapped_column(Integer, default=0)
    total_expense: Mapped[int] = mapped_column(Integer, default=0)
    elimination_amount: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)



# Phase 101 — Advanced HR, Employee Lifecycle & Payroll
class HRPosition(Base):
    __tablename__ = "hr_positions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    title: Mapped[str] = mapped_column(String(160))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("hr_departments.id"), nullable=True)
    grade: Mapped[str] = mapped_column(String(40), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class EmploymentContract(Base):
    __tablename__ = "hr_employment_contracts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    contract_no: Mapped[str] = mapped_column(String(70), unique=True)
    contract_type: Mapped[str] = mapped_column(String(50), default="Permanent")
    start_date: Mapped[datetime] = mapped_column(DateTime)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    base_salary: Mapped[int] = mapped_column(Integer, default=0)
    working_hours: Mapped[int] = mapped_column(Integer, default=8)
    status: Mapped[str] = mapped_column(String(30), default="Active")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SalaryComponent(Base):
    __tablename__ = "hr_salary_components"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    component_type: Mapped[str] = mapped_column(String(30), default="Allowance")
    default_amount: Mapped[int] = mapped_column(Integer, default=0)
    taxable: Mapped[bool] = mapped_column(Boolean, default=True)
    insurable: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class EmployeeSalaryComponent(Base):
    __tablename__ = "hr_employee_salary_components"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    component_id: Mapped[int] = mapped_column(ForeignKey("hr_salary_components.id"))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    effective_from: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class LeaveBalance(Base):
    __tablename__ = "hr_leave_balances"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    year: Mapped[int] = mapped_column(Integer)
    leave_type: Mapped[str] = mapped_column(String(40), default="Annual")
    entitlement_days: Mapped[int] = mapped_column(Integer, default=0)
    used_days: Mapped[int] = mapped_column(Integer, default=0)
    carried_days: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PayrollApproval(Base):
    __tablename__ = "hr_payroll_approvals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payroll_run_id: Mapped[int] = mapped_column(ForeignKey("payroll_runs.id"))
    decision: Mapped[str] = mapped_column(String(30), default="Pending")
    approver: Mapped[str] = mapped_column(String(100), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PayrollPosting(Base):
    __tablename__ = "hr_payroll_postings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payroll_run_id: Mapped[int] = mapped_column(ForeignKey("payroll_runs.id"), unique=True)
    journal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("finance_journal_entries.id"), nullable=True)
    debit_account_id: Mapped[int | None] = mapped_column(ForeignKey("finance_accounts.id"), nullable=True)
    credit_account_id: Mapped[int | None] = mapped_column(ForeignKey("finance_accounts.id"), nullable=True)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    posted_by: Mapped[str] = mapped_column(String(100), default="system")
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

engine = create_engine(f"sqlite:///{DB_PATH}", future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# Phase 107 — Enterprise BI & Analytics
class BIAnalyticsSnapshot(Base):
    __tablename__ = "bi_analytics_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_no: Mapped[str] = mapped_column(String(70), unique=True)
    period_days: Mapped[int] = mapped_column(Integer, default=30)
    as_of: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 106 — Supply Chain Control Tower
class SupplyChainException(Base):
    __tablename__ = "supply_chain_exceptions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_type: Mapped[str] = mapped_column(String(50), default="SupplyPlan")
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default="Medium")
    category: Mapped[str] = mapped_column(String(50), default="Supply")
    title: Mapped[str] = mapped_column(String(200))
    details: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="Open")
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class SupplyChainSnapshot(Base):
    __tablename__ = "supply_chain_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_no: Mapped[str] = mapped_column(String(70), unique=True)
    as_of: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    supply_risk: Mapped[int] = mapped_column(Integer, default=0)
    inventory_risk: Mapped[int] = mapped_column(Integer, default=0)
    procurement_risk: Mapped[int] = mapped_column(Integer, default=0)
    logistics_risk: Mapped[int] = mapped_column(Integer, default=0)
    production_risk: Mapped[int] = mapped_column(Integer, default=0)
    overall_risk: Mapped[int] = mapped_column(Integer, default=0)
    open_exceptions: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 116 — Enterprise Hardening
class SecurityPerformanceSnapshot(Base):
    __tablename__ = "security_performance_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    security_score: Mapped[int] = mapped_column(Integer, default=0)
    finding_count: Mapped[int] = mapped_column(Integer, default=0)
    slow_operations: Mapped[int] = mapped_column(Integer, default=0)
    missing_indexes: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SystemHealthSnapshot(Base):
    __tablename__ = "system_health_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    health_score: Mapped[int] = mapped_column(Integer, default=0)
    database_status: Mapped[str] = mapped_column(String(30), default="OK")
    integrity_status: Mapped[str] = mapped_column(String(30), default="OK")
    backup_status: Mapped[str] = mapped_column(String(30), default="UNKNOWN")
    table_count: Mapped[int] = mapped_column(Integer, default=0)
    db_size_mb: Mapped[float] = mapped_column(default=0.0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SystemBackupRecord(Base):
    __tablename__ = "system_backup_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    backup_no: Mapped[str] = mapped_column(String(80), unique=True)
    file_path: Mapped[str] = mapped_column(String(700))
    file_size_mb: Mapped[float] = mapped_column(default=0.0)
    integrity_status: Mapped[str] = mapped_column(String(30), default="Verified")
    backup_type: Mapped[str] = mapped_column(String(40), default="SQLite")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SystemErrorLog(Base):
    __tablename__ = "system_error_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    error_type: Mapped[str] = mapped_column(String(160), default="Exception")
    message: Mapped[str] = mapped_column(Text, default="")
    traceback_text: Mapped[str] = mapped_column(Text, default="")
    module: Mapped[str] = mapped_column(String(180), default="")
    severity: Mapped[str] = mapped_column(String(20), default="Error")
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PerformanceMetric(Base):
    __tablename__ = "performance_metrics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    metric_name: Mapped[str] = mapped_column(String(120))
    duration_ms: Mapped[float] = mapped_column(default=0.0)
    context: Mapped[str] = mapped_column(String(180), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 119 — Backup, Restore & Disaster Recovery
class BackupValidationRecord(Base):
    __tablename__ = "backup_validation_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    backup_no: Mapped[str] = mapped_column(String(100), default="")
    file_path: Mapped[str] = mapped_column(String(700), default="")
    validation_status: Mapped[str] = mapped_column(String(30), default="Verified")
    integrity_result: Mapped[str] = mapped_column(String(120), default="ok")
    table_count: Mapped[int] = mapped_column(Integer, default=0)
    file_size_mb: Mapped[float] = mapped_column(default=0.0)
    validated_by: Mapped[str] = mapped_column(String(100), default="system")
    validated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DisasterRecoverySnapshot(Base):
    __tablename__ = "disaster_recovery_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    readiness_score: Mapped[int] = mapped_column(Integer, default=0)
    backup_count: Mapped[int] = mapped_column(Integer, default=0)
    verified_backups: Mapped[int] = mapped_column(Integer, default=0)
    latest_backup_age_hours: Mapped[float] = mapped_column(default=0.0)
    retention_target: Mapped[int] = mapped_column(Integer, default=7)
    recovery_point: Mapped[str] = mapped_column(String(100), default="")
    recovery_time_target: Mapped[str] = mapped_column(String(100), default="Manual")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 118 — Data Integrity & Migration Center
class MigrationHistory(Base):
    __tablename__ = "migration_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    migration_no: Mapped[str] = mapped_column(String(100), unique=True)
    migration_type: Mapped[str] = mapped_column(String(100), default="Schema Reconciliation")
    status: Mapped[str] = mapped_column(String(30), default="Completed")
    details: Mapped[str] = mapped_column(Text, default="{}")
    executed_by: Mapped[str] = mapped_column(String(100), default="system")
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DataIntegrityIssue(Base):
    __tablename__ = "data_integrity_issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(50), default="Data")
    severity: Mapped[str] = mapped_column(String(20), default="Medium")
    details: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="Open")
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[str] = mapped_column(String(100), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class SchemaValidationSnapshot(Base):
    __tablename__ = "schema_validation_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    health_score: Mapped[int] = mapped_column(Integer, default=0)
    missing_tables: Mapped[int] = mapped_column(Integer, default=0)
    missing_columns: Mapped[int] = mapped_column(Integer, default=0)
    foreign_key_issues: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_groups: Mapped[int] = mapped_column(Integer, default=0)
    required_null_groups: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

# Phase 123 — Final Functional QA & End-to-End Testing
class FunctionalQARun(Base):
    __tablename__ = "functional_qa_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_no: Mapped[str] = mapped_column(String(80), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="Completed")
    score: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FunctionalQACheck(Base):
    __tablename__ = "functional_qa_checks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("functional_qa_runs.id"))
    code: Mapped[str] = mapped_column(String(100))
    area: Mapped[str] = mapped_column(String(80), default="Core")
    title: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(20), default="PASS")
    details: Mapped[str] = mapped_column(Text, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        with s.no_autoflush:
            roles_data = [
                ("Administrator", "مدیر سیستم", "Administrator"),
                ("Manager", "مدیر", "Manager"),
                ("Accountant", "حسابدار", "Accountant"),
                ("HR", "منابع انسانی", "HR"),
                ("Sales", "فروش", "Sales"),
                ("Warehouse", "انبار", "Warehouse"),
                ("User", "کاربر", "User"),
            ]
            roles = {}
            for name, fa, en in roles_data:
                role = s.query(Role).filter_by(name=name).first()
                if not role:
                    role = Role(name=name, description=f"AshkanERP {name} role", title_fa=fa, title_en=en)
                    s.add(role)
                else:
                    role.title_fa = role.title_fa or fa
                    role.title_en = role.title_en or en
                roles[name] = role

            s.flush()
            admin = s.query(User).filter_by(username="admin").first()
            if not admin:
                s.add(User(username="admin", full_name="System Administrator",
                           password_hash=hash_password("Admin@123"), role_id=roles["Administrator"].id))
            elif not admin.password_hash:
                admin.password_hash = hash_password("Admin@123")
            if admin and not admin.role_id:
                admin.role_id = roles["Administrator"].id

            permissions = [
                ("system.admin", "System Administration", "مدیریت سیستم"),
                ("erp.modules.view", "ERP Module Center", "مرکز ماژول‌های ERP"),
                ("manufacturing.view", "Manufacturing View", "مشاهده تولید"),
                ("manufacturing.manage", "Manufacturing Management", "مدیریت تولید"),
                ("quality.view", "Quality View", "مشاهده کیفیت"),
                ("quality.manage", "Quality Management", "مدیریت کیفیت"),
                ("service.view", "Service Management View", "مشاهده خدمات پس از فروش"),
                ("service.manage", "Service Management", "مدیریت خدمات پس از فروش"),
                ("tax.view", "Tax Management View", "مشاهده مالیات"),
                ("tax.manage", "Tax Management", "مدیریت مالیات"),
                ("expense.view", "Expense Management View", "مشاهده هزینه‌ها"),
                ("expense.manage", "Expense Management", "مدیریت هزینه‌ها"),
                ("omnichannel.view", "Omnichannel View", "مشاهده فروش چندکاناله"),
                ("omnichannel.manage", "Omnichannel Management", "مدیریت فروش چندکاناله"),
                ("planning.view", "Planning View", "مشاهده برنامه‌ریزی تقاضا"),
                ("planning.manage", "Planning Management", "مدیریت برنامه‌ریزی تقاضا"),
                ("subscription.view", "Subscription View", "مشاهده اشتراک‌ها"),
                ("subscription.manage", "Subscription Management", "مدیریت اشتراک‌ها"),
                ("group.finance", "Group Consolidation", "تجمیع مالی گروه"),
                ("compliance.view", "Compliance & Audit View", "مشاهده انطباق و حسابرسی"),
                ("compliance.manage", "Compliance & Audit Management", "مدیریت انطباق و حسابرسی"),
                ("security.governance.view", "Security Governance View", "مشاهده امنیت و حاکمیت سازمانی"),
                ("security.governance.manage", "Security Governance Management", "مدیریت امنیت و حاکمیت سازمانی"),
                ("workflow.manage", "Workflow Management", "مدیریت گردش‌کار"),
                ("workflow.approve", "Workflow Approval", "تأیید گردش‌کار"),
                ("notification.manage", "Notifications", "مدیریت اعلان‌ها"),
                ("document.manage", "Document Management", "مدیریت اسناد"),
                ("document.view", "Document View", "مشاهده اسناد"),
                ("rbac.manage", "RBAC Management", "مدیریت دسترسی‌ها"),
                ("settings.manage", "System Settings", "تنظیمات سیستم"),
                ("search.global", "Global Search", "جستجوی سراسری"),
                ("report.design", "Report Designer", "گزارش‌ساز"),
                ("report.schedule", "Scheduled Reports", "گزارش‌های زمان‌بندی‌شده"),
                ("backup.manage", "Backup & Restore", "پشتیبان‌گیری و بازیابی"),
                ("audit.view", "Audit Logs", "گزارش رویدادها"),
                ("user.manage", "User Management", "مدیریت کاربران"),
                ("finance.view", "Finance & Accounting", "مشاهده حسابداری"),
                ("finance.manage", "Finance Management", "مدیریت حسابداری"),
                ("sales.view", "Sales Management", "مشاهده فروش"),
                ("sales.manage", "Sales Management", "مدیریت فروش"),
                ("purchase.view", "Purchasing", "مشاهده خرید"),
                ("purchase.manage", "Purchasing", "مدیریت خرید"),
                ("partner.manage", "Business Partners", "مدیریت اشخاص تجاری"),
                ("crm.view", "CRM View", "مشاهده CRM"),
                ("crm.manage", "CRM Management", "مدیریت CRM"),
                ("inventory.view", "Inventory View", "مشاهده انبار"),
                ("inventory.manage", "Inventory Management", "مدیریت انبار"),
                ("inventory.adjust", "Inventory Adjustment", "اصلاح موجودی"),
                ("budget.view", "Budget View", "مشاهده بودجه"),
                ("budget.manage", "Budget Management", "مدیریت بودجه"),
                ("assets.view", "Fixed Assets View", "مشاهده دارایی‌های ثابت"),
                ("assets.manage", "Fixed Assets Management", "مدیریت دارایی‌های ثابت"),
                ("maintenance.view", "Maintenance View", "مشاهده تعمیرات و نگهداری"),
                ("maintenance.manage", "Maintenance Management", "مدیریت تعمیرات و نگهداری"),
                ("hr.view", "HR View", "مشاهده منابع انسانی"),
                ("hr.manage", "HR Management", "مدیریت منابع انسانی"),
                ("hr.payroll", "Payroll Management", "مدیریت حقوق و دستمزد"),
                ("contracts.view", "Contracts View", "مشاهده قراردادها"),
                ("contracts.manage", "Contracts Management", "مدیریت قراردادها"),
                ("contracts.approve", "Contracts Approval", "تأیید قراردادها"),
                ("projects.view", "Project View", "مشاهده پروژه‌ها"),
                ("projects.manage", "Project Management", "مدیریت پروژه‌ها"),
                ("project_accounting.view", "Project Accounting View", "مشاهده حسابداری پروژه"),
                ("project_accounting.manage", "Project Accounting Management", "مدیریت حسابداری پروژه"),
                ("trade.view", "International Trade View", "مشاهده تجارت خارجی"),
                ("trade.manage", "International Trade Management", "مدیریت تجارت خارجی"),
                ("fleet.view", "Fleet & Last-Mile View", "مشاهده ناوگان و تحویل نهایی"),
                ("fleet.manage", "Fleet & Last-Mile Management", "مدیریت ناوگان و تحویل نهایی"),
                ("supply_chain.view", "Supply Chain Control Tower View", "مشاهده Control Tower زنجیره تأمین"),
                ("supply_chain.manage", "Supply Chain Control Tower Management", "مدیریت Control Tower زنجیره تأمین"),
                ("bi.view", "Enterprise BI & Analytics View", "مشاهده هوش تجاری و تحلیل سازمانی"),
                ("bi.manage", "Enterprise BI & Analytics Management", "مدیریت هوش تجاری و تحلیل سازمانی"),
                ("multi_company.view", "Multi-Company View", "مشاهده چندشرکتی"),
                ("multi_company.manage", "Multi-Company Management", "مدیریت چندشرکتی"),
                ("integration.view", "Integration Hub View", "مشاهده مرکز یکپارچه‌سازی"),
                ("integration.manage", "Integration Hub Management", "مدیریت مرکز یکپارچه‌سازی"),
                ("report.center.view", "Enterprise Report Center View", "مشاهده مرکز گزارش سازمانی"),
                ("report.center.manage", "Enterprise Report Center Management", "مدیریت مرکز گزارش سازمانی"),
                ("system.admin.center", "ERP Administration Center", "مرکز مدیریت ERP"),
                ("production.readiness", "Production Readiness", "آمادگی Production"),
                ("system.hardening", "Enterprise Hardening", "سخت‌سازی و سلامت سازمانی"),
                ("security.performance", "Security Testing & Performance Optimization", "تست امنیت و بهینه‌سازی عملکرد"),
                ("data.integrity", "Data Integrity & Migration Center", "مرکز یکپارچگی داده و مهاجرت"),
                ("disaster.recovery", "Backup & Disaster Recovery", "پشتیبان‌گیری و بازیابی بحران"),
                ("qa.functional", "Final Functional QA", "تست عملکرد نهایی ERP"),
            ]
            perm_map = {}
            for code, en, fa in permissions:
                item = s.query(Permission).filter_by(code=code).first()
                if not item:
                    item = Permission(code=code, title=en, title_fa=fa, title_en=en)
                    s.add(item)
                else:
                    item.title = item.title or en
                    item.title_fa = item.title_fa or fa
                    item.title_en = item.title_en or en
                perm_map[code] = item
            s.flush()

            # Default role permissions: administrator gets everything; other roles get focused access.
            role_codes = {
                "Administrator": [p[0] for p in permissions],
                "Manager": ["planning.view", "planning.manage", "workflow.manage", "workflow.approve", "notification.manage", "document.manage", "document.view", "search.global", "crm.view", "crm.manage", "report.design", "report.schedule", "sales.view", "sales.manage", "purchase.view", "purchase.manage", "partner.manage", "inventory.view", "inventory.manage", "budget.view", "budget.manage", "assets.view", "assets.manage", "maintenance.view", "maintenance.manage", "hr.view", "hr.manage", "hr.payroll", "contracts.view", "contracts.manage", "contracts.approve", "projects.view", "projects.manage", "trade.view", "trade.manage", "fleet.view", "fleet.manage", "service.view", "service.manage", "supply_chain.view", "supply_chain.manage", "bi.view", "bi.manage", "multi_company.view", "multi_company.manage", "integration.view", "integration.manage", "report.center.view", "report.center.manage", "group.finance", "integration.view", "compliance.view", "compliance.manage", "security.governance.view", "security.governance.manage", "system.hardening", "security.performance", "data.integrity", "disaster.recovery", "production.readiness", "qa.functional"],
                "Accountant": ["workflow.approve", "notification.manage", "document.manage", "document.view", "search.global", "report.design", "finance.view", "finance.manage", "sales.view", "purchase.view", "partner.manage", "budget.view", "assets.view", "maintenance.view", "hr.view", "contracts.view", "projects.view", "trade.view", "fleet.view", "group.finance", "integration.view", "report.center.view", "compliance.view", "security.governance.view", "data.integrity", "disaster.recovery", "production.readiness", "qa.functional"],
                "HR": ["notification.manage", "document.manage", "document.view", "search.global", "hr.view", "hr.manage", "hr.payroll", "contracts.view", "contracts.manage", "contracts.approve", "projects.view", "projects.manage"],
                "Sales": ["planning.view", "notification.manage", "document.manage", "document.view", "search.global", "sales.view", "sales.manage", "partner.manage", "crm.view", "crm.manage", "trade.view", "trade.manage", "fleet.view", "fleet.manage", "service.view", "service.manage"],
                "Warehouse": ["planning.view", "planning.manage", "notification.manage", "document.manage", "document.view", "search.global", "purchase.view", "purchase.manage", "partner.manage", "inventory.view", "inventory.manage", "inventory.adjust", "budget.view", "budget.manage", "assets.view", "assets.manage", "maintenance.view", "maintenance.manage", "hr.view", "hr.manage", "hr.payroll", "contracts.view", "contracts.manage", "contracts.approve", "projects.view", "projects.manage", "supply_chain.view", "supply_chain.manage"],
                "User": ["notification.manage", "search.global"],
            }
            for role_name, codes in role_codes.items():
                role = roles[role_name]
                for code in dict.fromkeys(codes):
                    perm = perm_map[code]
                    exists = s.query(RolePermission).filter_by(role_id=role.id, permission_id=perm.id).first()
                    if not exists:
                        s.add(RolePermission(role_id=role.id, permission_id=perm.id, granted=True))

            # Enterprise Reporting catalog
            report_catalog = [
                ("FIN-PERF", "Financial Performance", "Finance", "Journal and commercial financial performance"),
                ("SALES-PERF", "Sales Performance", "Sales", "Sales invoices, orders and commercial volume"),
                ("AR-AGING", "Receivables Aging", "Finance", "Outstanding customer receivables and overdue exposure"),
                ("AP-AGING", "Payables Aging", "Finance", "Outstanding supplier payables and overdue exposure"),
                ("INV-HEALTH", "Inventory Health", "Supply Chain", "Stock, low-stock and inventory movement indicators"),
                ("CRM-PIPE", "CRM Pipeline", "CRM", "Opportunity pipeline and weighted value"),
                ("PROJECT-PROFIT", "Project Profitability", "Projects", "Project revenue, cost and margin overview"),
                ("EXECUTIVE", "Executive Management Pack", "Management", "Cross-module executive KPI summary"),
            ]
            for code, name, category, desc in report_catalog:
                if not s.query(EnterpriseReportTemplate).filter_by(code=code).first():
                    s.add(EnterpriseReportTemplate(code=code, name=name, category=category, description=desc, created_by="system"))

            if not s.query(Workflow).first():
                w = Workflow(name="Purchase Order Approval", entity_type="PurchaseOrder")
                s.add(w)
                s.flush()
                s.add_all([
                    WorkflowStep(workflow_id=w.id, step_no=1, title="Department Review", approver_role="Manager"),
                    WorkflowStep(workflow_id=w.id, step_no=2, title="Finance Approval", approver_role="Accountant"),
                    WorkflowStep(workflow_id=w.id, step_no=3, title="Final Approval", approver_role="Administrator"),
                ])
        # Compatibility repair for legacy audit tables. Existing rows may have
        # username=NULL or an empty username while actor is populated.
        for log in s.query(AuditLog).all():
            if not log.username:
                log.username = log.actor or "system"
        s.commit()

class StockReservation(Base):
    __tablename__ = "stock_reservations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reservation_no: Mapped[str] = mapped_column(String(60), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="Active")
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    released_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class StockCount(Base):
    __tablename__ = "stock_counts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    count_no: Mapped[str] = mapped_column(String(60), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    status: Mapped[str] = mapped_column(String(20), default="Draft")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class StockCountLine(Base):
    __tablename__ = "stock_count_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    count_id: Mapped[int] = mapped_column(ForeignKey("stock_counts.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    system_quantity: Mapped[int] = mapped_column(Integer, default=0)
    counted_quantity: Mapped[int] = mapped_column(Integer, default=0)
    variance: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")

class LogisticsCarrier(Base):
    __tablename__ = "logistics_carriers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    mode: Mapped[str] = mapped_column(String(30), default="Road")
    contact: Mapped[str] = mapped_column(String(180), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LogisticsRoute(Base):
    __tablename__ = "logistics_routes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True)
    origin: Mapped[str] = mapped_column(String(180), default="")
    destination: Mapped[str] = mapped_column(String(180), default="")
    mode: Mapped[str] = mapped_column(String(30), default="Road")
    distance_km: Mapped[int] = mapped_column(Integer, default=0)
    standard_days: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class LogisticsContainer(Base):
    __tablename__ = "logistics_containers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    container_no: Mapped[str] = mapped_column(String(80), unique=True)
    container_type: Mapped[str] = mapped_column(String(40), default="20GP")
    seal_no: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("trade_shipments.id"), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LogisticsShipment(Base):
    __tablename__ = "logistics_shipments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    logistics_no: Mapped[str] = mapped_column(String(70), unique=True)
    trade_shipment_id: Mapped[int | None] = mapped_column(ForeignKey("trade_shipments.id"), nullable=True)
    carrier_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_carriers.id"), nullable=True)
    route_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_routes.id"), nullable=True)
    mode: Mapped[str] = mapped_column(String(30), default="Road")
    origin: Mapped[str] = mapped_column(String(180), default="")
    destination: Mapped[str] = mapped_column(String(180), default="")
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    planned_departure: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_departure: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    planned_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    estimated_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    tracking_no: Mapped[str] = mapped_column(String(120), default="")
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    freight_cost: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LogisticsTrackingEvent(Base):
    __tablename__ = "logistics_tracking_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    logistics_shipment_id: Mapped[int] = mapped_column(ForeignKey("logistics_shipments.id"))
    event_type: Mapped[str] = mapped_column(String(50))
    location: Mapped[str] = mapped_column(String(180), default="")
    event_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    description: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class LogisticsCost(Base):
    __tablename__ = "logistics_costs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    logistics_shipment_id: Mapped[int] = mapped_column(ForeignKey("logistics_shipments.id"))
    cost_type: Mapped[str] = mapped_column(String(60), default="Freight")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    exchange_rate: Mapped[int] = mapped_column(Integer, default=1)
    base_amount: Mapped[int] = mapped_column(Integer, default=0)
    reference: Mapped[str] = mapped_column(String(120), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FulfillmentAllocation(Base):
    __tablename__ = "fulfillment_allocations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fulfillment_line_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_lines.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    allocated_quantity: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(30), default="ATP")
    status: Mapped[str] = mapped_column(String(30), default="Allocated")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FulfillmentBackorder(Base):
    __tablename__ = "fulfillment_backorders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fulfillment_line_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_lines.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    expected_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FulfillmentShipmentSplit(Base):
    __tablename__ = "fulfillment_shipment_splits"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fulfillment_line_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_lines.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    shipment_no: Mapped[str] = mapped_column(String(80))
    shipment_type: Mapped[str] = mapped_column(String(30), default="Standard")
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    carrier_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_carriers.id"), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FulfillmentOrder(Base):
    __tablename__ = "fulfillment_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fulfillment_no: Mapped[str] = mapped_column(String(70), unique=True)
    sales_document_id: Mapped[int | None] = mapped_column(ForeignKey("commercial_documents.id"), nullable=True)
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    requested_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FulfillmentLine(Base):
    __tablename__ = "fulfillment_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fulfillment_order_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_orders.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    ordered_quantity: Mapped[int] = mapped_column(Integer, default=0)
    picked_quantity: Mapped[int] = mapped_column(Integer, default=0)
    packed_quantity: Mapped[int] = mapped_column(Integer, default=0)
    delivered_quantity: Mapped[int] = mapped_column(Integer, default=0)
    reservation_id: Mapped[int | None] = mapped_column(ForeignKey("stock_reservations.id"), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")

class PickWave(Base):
    __tablename__ = "pick_waves"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wave_no: Mapped[str] = mapped_column(String(70), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PickTask(Base):
    __tablename__ = "pick_tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wave_id: Mapped[int] = mapped_column(ForeignKey("pick_waves.id"))
    fulfillment_line_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_lines.id"))
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    assigned_to: Mapped[str] = mapped_column(String(100), default="")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    picked_quantity: Mapped[int] = mapped_column(Integer, default=0)
    location: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PackingStation(Base):
    __tablename__ = "packing_stations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")

class FulfillmentPackage(Base):
    __tablename__ = "fulfillment_packages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fulfillment_order_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_orders.id"))
    package_no: Mapped[str] = mapped_column(String(70), unique=True)
    station_id: Mapped[int | None] = mapped_column(ForeignKey("packing_stations.id"), nullable=True)
    package_type: Mapped[str] = mapped_column(String(50), default="Box")
    weight_kg: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Packed")
    tracking_no: Mapped[str] = mapped_column(String(120), default="")
    packed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class ShippingLabel(Base):
    __tablename__ = "shipping_labels"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_packages.id"))
    carrier_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_carriers.id"), nullable=True)
    label_no: Mapped[str] = mapped_column(String(80), unique=True)
    tracking_no: Mapped[str] = mapped_column(String(120), default="")
    service_level: Mapped[str] = mapped_column(String(50), default="Standard")
    label_format: Mapped[str] = mapped_column(String(20), default="ZPL")
    label_reference: Mapped[str] = mapped_column(String(180), default="")
    status: Mapped[str] = mapped_column(String(30), default="Generated")
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class ShipmentManifest(Base):
    __tablename__ = "shipment_manifests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    manifest_no: Mapped[str] = mapped_column(String(80), unique=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"))
    carrier_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_carriers.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    dispatch_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_packages: Mapped[int] = mapped_column(Integer, default=0)
    total_shipments: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ShipmentManifestLine(Base):
    __tablename__ = "shipment_manifest_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    manifest_id: Mapped[int] = mapped_column(ForeignKey("shipment_manifests.id"))
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    package_id: Mapped[int | None] = mapped_column(ForeignKey("fulfillment_packages.id"), nullable=True)
    tracking_no: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(30), default="Loaded")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryOrder(Base):
    __tablename__ = "delivery_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_no: Mapped[str] = mapped_column(String(70), unique=True)
    fulfillment_order_id: Mapped[int] = mapped_column(ForeignKey("fulfillment_orders.id"))
    carrier_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_carriers.id"), nullable=True)
    driver_name: Mapped[str] = mapped_column(String(120), default="")
    vehicle_no: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(30), default="Ready")
    dispatch_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    recipient_name: Mapped[str] = mapped_column(String(150), default="")
    recipient_phone: Mapped[str] = mapped_column(String(60), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryEvent(Base):
    __tablename__ = "delivery_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    event_type: Mapped[str] = mapped_column(String(50))
    location: Mapped[str] = mapped_column(String(180), default="")
    event_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    description: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")



class FleetVehicle(Base):
    __tablename__ = "fleet_vehicles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_no: Mapped[str] = mapped_column(String(80), unique=True)
    plate_no: Mapped[str] = mapped_column(String(80), unique=True)
    vehicle_type: Mapped[str] = mapped_column(String(50), default="Van")
    capacity_kg: Mapped[int] = mapped_column(Integer, default=0)
    odometer_km: Mapped[int] = mapped_column(Integer, default=0)
    fuel_type: Mapped[str] = mapped_column(String(30), default="Diesel")
    status: Mapped[str] = mapped_column(String(30), default="Available")
    insurance_expiry: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    inspection_expiry: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetDriver(Base):
    __tablename__ = "fleet_drivers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    driver_code: Mapped[str] = mapped_column(String(60), unique=True)
    full_name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str] = mapped_column(String(60), default="")
    license_no: Mapped[str] = mapped_column(String(100), default="")
    license_expiry: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Available")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetTrip(Base):
    __tablename__ = "fleet_trips"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_no: Mapped[str] = mapped_column(String(80), unique=True)
    delivery_order_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_orders.id"), nullable=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("fleet_vehicles.id"))
    driver_id: Mapped[int] = mapped_column(ForeignKey("fleet_drivers.id"))
    origin: Mapped[str] = mapped_column(String(180), default="")
    destination: Mapped[str] = mapped_column(String(180), default="")
    planned_distance_km: Mapped[int] = mapped_column(Integer, default=0)
    actual_distance_km: Mapped[int] = mapped_column(Integer, default=0)
    planned_departure: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_departure: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    planned_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    actual_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    load_kg: Mapped[int] = mapped_column(Integer, default=0)
    route_score: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryRoutePlan(Base):
    __tablename__ = "delivery_route_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_no: Mapped[str] = mapped_column(String(80), unique=True)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_vehicles.id"), nullable=True)
    driver_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_drivers.id"), nullable=True)
    origin: Mapped[str] = mapped_column(String(180), default="")
    destination: Mapped[str] = mapped_column(String(180), default="")
    origin_lat: Mapped[str] = mapped_column(String(40), default="")
    origin_lon: Mapped[str] = mapped_column(String(40), default="")
    destination_lat: Mapped[str] = mapped_column(String(40), default="")
    destination_lon: Mapped[str] = mapped_column(String(40), default="")
    planned_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    total_load_kg: Mapped[int] = mapped_column(Integer, default=0)
    total_distance_km: Mapped[int] = mapped_column(Integer, default=0)
    eta_minutes: Mapped[int] = mapped_column(Integer, default=0)
    route_score: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryRouteStop(Base):
    __tablename__ = "delivery_route_stops"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_plan_id: Mapped[int] = mapped_column(ForeignKey("delivery_route_plans.id"))
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    sequence_no: Mapped[int] = mapped_column(Integer, default=1)
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    address: Mapped[str] = mapped_column(Text, default="")
    latitude: Mapped[str] = mapped_column(String(40), default="")
    longitude: Mapped[str] = mapped_column(String(40), default="")
    load_kg: Mapped[int] = mapped_column(Integer, default=0)
    service_minutes: Mapped[int] = mapped_column(Integer, default=10)
    distance_from_prev_km: Mapped[int] = mapped_column(Integer, default=0)
    eta_minutes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryTrackingToken(Base):
    __tablename__ = "delivery_tracking_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    token: Mapped[str] = mapped_column(String(180), unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryETAHistory(Base):
    __tablename__ = "delivery_eta_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    route_plan_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_route_plans.id"), nullable=True)
    route_stop_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_route_stops.id"), nullable=True)
    eta_minutes: Mapped[int] = mapped_column(Integer, default=0)
    distance_remaining_km: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(40), default="RoutePlan")
    estimated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliverySLA(Base):
    __tablename__ = "delivery_slas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"), unique=True)
    promised_at: Mapped[datetime] = mapped_column(DateTime)
    actual_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="On Time")
    breach_minutes: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryStatusNotification(Base):
    __tablename__ = "delivery_status_notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    channel: Mapped[str] = mapped_column(String(30), default="InApp")
    event_type: Mapped[str] = mapped_column(String(50), default="Status")
    recipient: Mapped[str] = mapped_column(String(180), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Queued")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reference: Mapped[str] = mapped_column(String(160), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryException(Base):
    __tablename__ = "delivery_exceptions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    route_plan_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_route_plans.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="Delay")
    severity: Mapped[str] = mapped_column(String(20), default="Medium")
    status: Mapped[str] = mapped_column(String(30), default="Open")
    reason: Mapped[str] = mapped_column(Text, default="")
    impact_minutes: Mapped[int] = mapped_column(Integer, default=0)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolution: Mapped[str] = mapped_column(Text, default="")
    owner: Mapped[str] = mapped_column(String(100), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryEscalation(Base):
    __tablename__ = "delivery_escalations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exception_id: Mapped[int] = mapped_column(ForeignKey("delivery_exceptions.id"))
    level: Mapped[int] = mapped_column(Integer, default=1)
    target: Mapped[str] = mapped_column(String(180), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    escalated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), default="system")

class FleetFuelLog(Base):
    __tablename__ = "fleet_fuel_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("fleet_vehicles.id"))
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_trips.id"), nullable=True)
    fuel_type: Mapped[str] = mapped_column(String(30), default="Diesel")
    quantity_liters: Mapped[int] = mapped_column(Integer, default=0)
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    odometer_km: Mapped[int] = mapped_column(Integer, default=0)
    fuel_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reference: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetMaintenance(Base):
    __tablename__ = "fleet_maintenance"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("fleet_vehicles.id"))
    maintenance_type: Mapped[str] = mapped_column(String(80), default="Service")
    service_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    odometer_km: Mapped[int] = mapped_column(Integer, default=0)
    next_service_km: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    status: Mapped[str] = mapped_column(String(30), default="Scheduled")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetTrackingEvent(Base):
    __tablename__ = "fleet_tracking_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("fleet_trips.id"))
    event_type: Mapped[str] = mapped_column(String(60))
    latitude: Mapped[str] = mapped_column(String(40), default="")
    longitude: Mapped[str] = mapped_column(String(40), default="")
    location: Mapped[str] = mapped_column(String(180), default="")
    event_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    speed_kmh: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")


class DeliveryCostEntry(Base):
    __tablename__ = "delivery_cost_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_trips.id"), nullable=True)
    cost_type: Mapped[str] = mapped_column(String(40), default="Other")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit: Mapped[str] = mapped_column(String(30), default="unit")
    reference: Mapped[str] = mapped_column(String(150), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    incurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryRevenueEntry(Base):
    __tablename__ = "delivery_revenue_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    revenue_type: Mapped[str] = mapped_column(String(40), default="Delivery")
    reference: Mapped[str] = mapped_column(String(150), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    recognized_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetVehicleCostEntry(Base):
    __tablename__ = "fleet_vehicle_cost_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("fleet_vehicles.id"))
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_trips.id"), nullable=True)
    cost_type: Mapped[str] = mapped_column(String(50), default="Overhead")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    reference: Mapped[str] = mapped_column(String(150), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    incurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetVehicleLifecycle(Base):
    __tablename__ = "fleet_vehicle_lifecycle"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("fleet_vehicles.id"), unique=True)
    acquisition_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    acquisition_cost: Mapped[int] = mapped_column(Integer, default=0)
    residual_value: Mapped[int] = mapped_column(Integer, default=0)
    useful_life_months: Mapped[int] = mapped_column(Integer, default=60)
    useful_life_km: Mapped[int] = mapped_column(Integer, default=250000)
    replacement_threshold_pct: Mapped[int] = mapped_column(Integer, default=80)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetReplacementPlan(Base):
    __tablename__ = "fleet_replacement_plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("fleet_vehicles.id"))
    target_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Planned")
    priority: Mapped[str] = mapped_column(String(20), default="Medium")
    estimated_purchase_cost: Mapped[int] = mapped_column(Integer, default=0)
    expected_sale_value: Mapped[int] = mapped_column(Integer, default=0)
    expected_annual_savings: Mapped[int] = mapped_column(Integer, default=0)
    keep_annual_cost: Mapped[int] = mapped_column(Integer, default=0)
    replace_annual_cost: Mapped[int] = mapped_column(Integer, default=0)
    horizon_months: Mapped[int] = mapped_column(Integer, default=36)
    decision_score: Mapped[int] = mapped_column(Integer, default=0)
    recommendation: Mapped[str] = mapped_column(String(60), default="Review")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetAcquisitionRequest(Base):
    __tablename__ = "fleet_acquisition_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_no: Mapped[str] = mapped_column(String(60), unique=True)
    replacement_plan_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_replacement_plans.id"), nullable=True)
    vehicle_type: Mapped[str] = mapped_column(String(80), default="Van")
    fuel_type: Mapped[str] = mapped_column(String(40), default="Diesel")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    target_budget: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    required_by: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class FleetSupplierOffer(Base):
    __tablename__ = "fleet_supplier_offers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("fleet_acquisition_requests.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    model_name: Mapped[str] = mapped_column(String(150), default="")
    unit_price: Mapped[int] = mapped_column(Integer, default=0)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    delivery_days: Mapped[int] = mapped_column(Integer, default=0)
    warranty_months: Mapped[int] = mapped_column(Integer, default=0)
    financing_cost: Mapped[int] = mapped_column(Integer, default=0)
    total_cost: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    status: Mapped[str] = mapped_column(String(30), default="Quoted")
    evaluation_score: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DeliveryProof(Base):
    __tablename__ = "delivery_proofs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_order_id: Mapped[int] = mapped_column(ForeignKey("delivery_orders.id"))
    recipient_name: Mapped[str] = mapped_column(String(150), default="")
    signature_reference: Mapped[str] = mapped_column(String(250), default="")
    photo_reference: Mapped[str] = mapped_column(String(250), default="")
    delivered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")


# Phase 88 — Advanced Procurement & Supplier Quality Management
class SupplierQualityProfile(Base):
    __tablename__ = "supplier_quality_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"), unique=True)
    quality_grade: Mapped[str] = mapped_column(String(20), default="B")
    approved_status: Mapped[str] = mapped_column(String(30), default="Pending")
    risk_level: Mapped[str] = mapped_column(String(20), default="Medium")
    quality_target_pct: Mapped[int] = mapped_column(Integer, default=95)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SupplierQualityEvent(Base):
    __tablename__ = "supplier_quality_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("quality_inspections.id"), nullable=True)
    purchase_order_id: Mapped[int | None] = mapped_column(ForeignKey("commercial_documents.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(40), default="IncomingInspection")
    severity: Mapped[str] = mapped_column(String(20), default="Medium")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    rejected_quantity: Mapped[int] = mapped_column(Integer, default=0)
    defect_rate: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SupplierCAPAAction(Base):
    __tablename__ = "supplier_capa_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    nonconformance_id: Mapped[int | None] = mapped_column(ForeignKey("quality_nonconformances.id"), nullable=True)
    action_type: Mapped[str] = mapped_column(String(30), default="Corrective")
    owner: Mapped[str] = mapped_column(String(120), default="")
    action: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    verification_note: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SupplierApproval(Base):
    __tablename__ = "supplier_approvals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    approval_type: Mapped[str] = mapped_column(String(40), default="Quality")
    status: Mapped[str] = mapped_column(String(30), default="Pending")
    requested_by: Mapped[str] = mapped_column(String(100), default="system")
    approved_by: Mapped[str] = mapped_column(String(100), default="")
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

# Phase 94 — Advanced Procurement Planning & Automated Purchasing
class ProcurementPlanRequest(Base):
    __tablename__ = "procurement_plan_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_no: Mapped[str] = mapped_column(String(60), unique=True)
    supply_plan_id: Mapped[int | None] = mapped_column(ForeignKey("supply_plans.id"), nullable=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    needed_by: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    selected_supplier_id: Mapped[int | None] = mapped_column(ForeignKey("business_partners.id"), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProcurementRFQ(Base):
    __tablename__ = "procurement_rfqs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rfq_no: Mapped[str] = mapped_column(String(60), unique=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("procurement_plan_requests.id"))
    status: Mapped[str] = mapped_column(String(30), default="Draft")
    issue_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProcurementRFQSupplier(Base):
    __tablename__ = "procurement_rfq_suppliers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rfq_id: Mapped[int] = mapped_column(ForeignKey("procurement_rfqs.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    status: Mapped[str] = mapped_column(String(30), default="Invited")
    invited_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProcurementSupplierQuote(Base):
    __tablename__ = "procurement_supplier_quotes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rfq_id: Mapped[int] = mapped_column(ForeignKey("procurement_rfqs.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    unit_price: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="IRR")
    lead_time_days: Mapped[int] = mapped_column(Integer, default=0)
    delivery_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    warranty_days: Mapped[int] = mapped_column(Integer, default=0)
    financing_cost: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[int] = mapped_column(Integer, default=0)
    commercial_score: Mapped[int] = mapped_column(Integer, default=0)
    total_score: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Submitted")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ProcurementExpectedReceipt(Base):
    __tablename__ = "procurement_expected_receipts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("warehouses.id"), nullable=True)
    expected_qty: Mapped[int] = mapped_column(Integer, default=0)
    expected_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    received_qty: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Expected")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Phase 95 — Accounts Payable & Supplier Invoice Automation
class SupplierInvoiceControl(Base):
    __tablename__ = "supplier_invoice_controls"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("commercial_documents.id"), unique=True)
    purchase_order_id: Mapped[int | None] = mapped_column(ForeignKey("commercial_documents.id"), nullable=True)
    receipt_id: Mapped[int | None] = mapped_column(ForeignKey("commercial_documents.id"), nullable=True)
    supplier_invoice_no: Mapped[str] = mapped_column(String(100), default="")
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    matched_quantity: Mapped[int] = mapped_column(Integer, default=0)
    ordered_quantity: Mapped[int] = mapped_column(Integer, default=0)
    received_quantity: Mapped[int] = mapped_column(Integer, default=0)
    invoice_subtotal: Mapped[int] = mapped_column(Integer, default=0)
    po_subtotal: Mapped[int] = mapped_column(Integer, default=0)
    receipt_subtotal: Mapped[int] = mapped_column(Integer, default=0)
    price_variance: Mapped[int] = mapped_column(Integer, default=0)
    quantity_variance: Mapped[int] = mapped_column(Integer, default=0)
    tax_variance: Mapped[int] = mapped_column(Integer, default=0)
    match_status: Mapped[str] = mapped_column(String(30), default="Pending")
    approval_status: Mapped[str] = mapped_column(String(30), default="Pending")
    payment_status: Mapped[str] = mapped_column(String(30), default="Open")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SupplierInvoiceApproval(Base):
    __tablename__ = "supplier_invoice_approvals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    control_id: Mapped[int] = mapped_column(ForeignKey("supplier_invoice_controls.id"))
    decision: Mapped[str] = mapped_column(String(30), default="Pending")
    approver: Mapped[str] = mapped_column(String(100), default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

# Phase 96 — Advanced Accounts Receivable & Customer Billing Automation
class CustomerCreditProfile(Base):
    __tablename__ = "customer_credit_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"), unique=True)
    credit_limit: Mapped[int] = mapped_column(Integer, default=0)
    credit_days: Mapped[int] = mapped_column(Integer, default=0)
    risk_level: Mapped[str] = mapped_column(String(20), default="Normal")
    credit_hold: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    updated_by: Mapped[str] = mapped_column(String(100), default="system")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CollectionCase(Base):
    __tablename__ = "collection_cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_no: Mapped[str] = mapped_column(String(60), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("business_partners.id"))
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("commercial_documents.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    priority: Mapped[str] = mapped_column(String(20), default="Normal")
    assigned_to: Mapped[str] = mapped_column(String(100), default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    promised_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    promised_amount: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class CollectionActivity(Base):
    __tablename__ = "collection_activities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("collection_cases.id"))
    activity_type: Mapped[str] = mapped_column(String(40), default="Call")
    outcome: Mapped[str] = mapped_column(String(120), default="")
    next_action_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(100), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
