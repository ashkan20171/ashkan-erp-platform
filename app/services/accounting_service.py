from decimal import Decimal
from app.db.database import SessionLocal
from app.db.models import Account, JournalEntry, JournalLine, AuditLog

def list_accounts(company_id):
    db = SessionLocal()
    try:
        return db.query(Account).filter_by(company_id=company_id).order_by(Account.code).all()
    finally:
        db.close()

def create_account(data, username):
    db = SessionLocal()
    try:
        account = Account(**data)
        db.add(account); db.flush()
        db.add(AuditLog(username=username, action="account.create", details=f"account_id={account.id}"))
        db.commit()
        return account.id
    finally:
        db.close()

def create_journal(company_id, entry_no, description, lines, username, post=False):
    debit = sum(Decimal(str(x.get("debit",0))) for x in lines)
    credit = sum(Decimal(str(x.get("credit",0))) for x in lines)
    if debit != credit:
        raise ValueError("Journal entry must be balanced.")
    if debit <= 0:
        raise ValueError("Journal entry total must be greater than zero.")

    db = SessionLocal()
    try:
        entry = JournalEntry(
            company_id=company_id,
            entry_no=entry_no,
            description=description,
            created_by=username,
            status="posted" if post else "draft"
        )
        db.add(entry); db.flush()
        for item in lines:
            db.add(JournalLine(
                entry_id=entry.id,
                account_id=item["account_id"],
                description=item.get("description",""),
                debit=Decimal(str(item.get("debit",0))),
                credit=Decimal(str(item.get("credit",0)))
            ))
        db.add(AuditLog(username=username, action="journal.post" if post else "journal.create",
                        details=f"entry_id={entry.id};total={debit}"))
        db.commit()
        return entry.id
    except:
        db.rollback()
        raise
    finally:
        db.close()

def account_balance(company_id, account_id):
    db = SessionLocal()
    try:
        rows = db.query(JournalLine).join(JournalEntry).filter(
            JournalEntry.company_id==company_id,
            JournalLine.account_id==account_id,
            JournalEntry.status=="posted"
        ).all()
        return sum((Decimal(str(x.debit)) - Decimal(str(x.credit))) for x in rows)
    finally:
        db.close()
