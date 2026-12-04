from app.db.database import SessionLocal
from app.db.models import Company, Branch, Department, AuditLog

def list_companies():
    db = SessionLocal()
    try:
        return db.query(Company).order_by(Company.id.desc()).all()
    finally:
        db.close()

def create_company(data, username):
    db = SessionLocal()
    try:
        company = Company(**data)
        db.add(company)
        db.flush()
        db.add(AuditLog(username=username, action="company.create", details=f"company_id={company.id}"))
        db.commit()
        return company.id
    finally:
        db.close()

def create_branch(data, username):
    db = SessionLocal()
    try:
        branch = Branch(**data)
        db.add(branch)
        db.flush()
        db.add(AuditLog(username=username, action="branch.create", details=f"branch_id={branch.id}"))
        db.commit()
        return branch.id
    finally:
        db.close()

def create_department(data, username):
    db = SessionLocal()
    try:
        department = Department(**data)
        db.add(department)
        db.flush()
        db.add(AuditLog(username=username, action="department.create", details=f"department_id={department.id}"))
        db.commit()
        return department.id
    finally:
        db.close()
