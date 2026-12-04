from datetime import datetime
from sqlalchemy import func
from app.db.models import (SessionLocal, HRDepartment, Employee, AttendanceRecord,
                           LeaveRequest, PayrollRun, PayrollLine, AuditLog, HRPosition, EmploymentContract, SalaryComponent, EmployeeSalaryComponent, LeaveBalance, PayrollApproval, PayrollPosting, FinanceAccount, JournalEntry, JournalLine)


class HRService:
    def departments(self):
        with SessionLocal() as s:
            return s.query(HRDepartment).filter_by(is_active=True).order_by(HRDepartment.name).all()

    def employees(self, active_only=False):
        with SessionLocal() as s:
            q = s.query(Employee)
            if active_only:
                q = q.filter_by(is_active=True)
            return q.order_by(Employee.id.desc()).all()

    def create_department(self, code, name, manager, actor):
        code, name = code.strip(), name.strip()
        if not code or not name:
            return False, "کد و نام واحد سازمانی الزامی است."
        with SessionLocal() as s:
            if s.query(HRDepartment).filter_by(code=code).first():
                return False, "کد واحد تکراری است."
            s.add(HRDepartment(code=code, name=name, manager_name=manager.strip()))
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_HR_DEPARTMENT",
                           entity="HRDepartment", details=f"{code} | {name}"))
            s.commit()
            return True, "واحد سازمانی ثبت شد."

    def create_employee(self, code, first, last, national_id, phone, email, department_id,
                        job_title, hire_date, contract_type, salary, actor):
        try:
            hired = datetime.strptime(hire_date, "%Y-%m-%d")
            salary = int(salary)
        except (TypeError, ValueError):
            return False, "تاریخ استخدام باید YYYY-MM-DD و حقوق باید عدد صحیح باشد."
        if not code.strip() or not first.strip() or not last.strip() or salary < 0:
            return False, "کد پرسنلی، نام، نام خانوادگی و حقوق معتبر الزامی است."
        with SessionLocal() as s:
            if s.query(Employee).filter_by(employee_code=code.strip()).first():
                return False, "کد پرسنلی تکراری است."
            if department_id and not s.get(HRDepartment, int(department_id)):
                return False, "واحد سازمانی معتبر نیست."
            emp = Employee(employee_code=code.strip(), first_name=first.strip(), last_name=last.strip(),
                national_id=national_id.strip(), phone=phone.strip(), email=email.strip(),
                department_id=int(department_id) if department_id else None,
                job_title=job_title.strip(), hire_date=hired, contract_type=contract_type,
                base_salary=salary)
            s.add(emp)
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_EMPLOYEE",
                entity="Employee", details=f"{code} | {first} {last}"))
            s.commit()
            return True, "پرونده پرسنلی ثبت شد."

    def set_employee_active(self, employee_id, active, actor):
        with SessionLocal() as s:
            emp = s.get(Employee, int(employee_id))
            if not emp:
                return False, "پرسنل پیدا نشد."
            emp.is_active = bool(active)
            s.add(AuditLog(actor=actor, username=actor, action="UPDATE_EMPLOYEE_STATUS",
                entity="Employee", details=f"{emp.employee_code} -> {active}"))
            s.commit()
            return True, "وضعیت پرسنل به‌روزرسانی شد."

    def record_attendance(self, employee_id, work_date, status, regular_hours, overtime_hours, actor, notes=""):
        try:
            day = datetime.strptime(work_date, "%Y-%m-%d")
            regular, overtime = int(regular_hours), int(overtime_hours)
        except (TypeError, ValueError):
            return False, "تاریخ باید YYYY-MM-DD و ساعت‌ها عدد صحیح باشند."
        if status not in ("Present", "Absent", "Remote", "Mission", "Leave") or regular < 0 or overtime < 0 or regular > 24 or overtime > 24:
            return False, "وضعیت یا ساعت ثبت‌شده معتبر نیست."
        with SessionLocal() as s:
            if not s.get(Employee, int(employee_id)):
                return False, "پرسنل پیدا نشد."
            old = s.query(AttendanceRecord).filter_by(employee_id=int(employee_id), work_date=day).first()
            if old:
                old.status, old.regular_hours, old.overtime_hours, old.notes = status, regular, overtime, notes.strip()
            else:
                s.add(AttendanceRecord(employee_id=int(employee_id), work_date=day, status=status,
                    regular_hours=regular, overtime_hours=overtime, notes=notes.strip(), created_by=actor))
            s.add(AuditLog(actor=actor, username=actor, action="RECORD_ATTENDANCE",
                entity="AttendanceRecord", details=f"employee={employee_id} date={work_date} status={status}"))
            s.commit()
            return True, "حضور و غیاب ثبت شد."

    def attendance(self, period_key):
        with SessionLocal() as s:
            return s.query(AttendanceRecord).filter(
                func.strftime("%Y-%m", AttendanceRecord.work_date) == period_key
            ).order_by(AttendanceRecord.work_date.desc()).all()

    def request_leave(self, employee_id, leave_type, start_date, end_date, reason):
        try:
            start, end = datetime.strptime(start_date, "%Y-%m-%d"), datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            return False, "تاریخ مرخصی باید YYYY-MM-DD باشد."
        if end < start or leave_type not in ("Annual", "Sick", "Unpaid", "Mission"):
            return False, "نوع یا بازه مرخصی معتبر نیست."
        days = (end - start).days + 1
        with SessionLocal() as s:
            if not s.get(Employee, int(employee_id)):
                return False, "پرسنل پیدا نشد."
            s.add(LeaveRequest(employee_id=int(employee_id), leave_type=leave_type,
                start_date=start, end_date=end, days=days, reason=reason.strip()))
            s.commit()
            return True, f"درخواست {days} روزه ثبت شد."

    def leave_requests(self):
        with SessionLocal() as s:
            return s.query(LeaveRequest).order_by(LeaveRequest.id.desc()).all()

    def decide_leave(self, request_id, decision, actor):
        if decision not in ("Approved", "Rejected"):
            return False, "تصمیم نامعتبر است."
        with SessionLocal() as s:
            req = s.get(LeaveRequest, int(request_id))
            if not req or req.status != "Pending":
                return False, "درخواست در انتظار بررسی پیدا نشد."
            req.status, req.approved_by = decision, actor
            s.add(AuditLog(actor=actor, username=actor, action="DECIDE_LEAVE_REQUEST",
                entity="LeaveRequest", details=f"{req.id} -> {decision}"))
            s.commit()
            return True, "درخواست مرخصی بررسی شد."

    def payroll_runs(self):
        with SessionLocal() as s:
            return s.query(PayrollRun).order_by(PayrollRun.id.desc()).all()

    def generate_payroll(self, period_key, overtime_hourly_rate, deductions, actor):
        try:
            datetime.strptime(period_key + "-01", "%Y-%m-%d")
            rate, deduction_each = int(overtime_hourly_rate), int(deductions)
        except ValueError:
            return False, "دوره باید YYYY-MM و نرخ و کسورات باید عدد صحیح باشند."
        if rate < 0 or deduction_each < 0:
            return False, "نرخ و کسورات نمی‌توانند منفی باشند."
        with SessionLocal() as s:
            if s.query(PayrollRun).filter_by(period_key=period_key).first():
                return False, "حقوق این دوره قبلاً محاسبه شده است."
            staff = s.query(Employee).filter_by(is_active=True).all()
            if not staff:
                return False, "پرسنل فعالی برای محاسبه حقوق وجود ندارد."
            run = PayrollRun(period_key=period_key, employee_count=len(staff), created_by=actor)
            s.add(run); s.flush()
            gross_total = deduction_total = net_total = 0
            for emp in staff:
                hours = int(s.query(func.coalesce(func.sum(AttendanceRecord.overtime_hours), 0)).filter(
                    AttendanceRecord.employee_id == emp.id,
                    func.strftime("%Y-%m", AttendanceRecord.work_date) == period_key).scalar() or 0)
                overtime_amount = hours * rate
                # Flat per-employee deduction is explicitly supplied by the payroll operator.
                deduction = min(deduction_each, emp.base_salary + overtime_amount)
                gross = emp.base_salary + overtime_amount
                net = gross - deduction
                s.add(PayrollLine(payroll_run_id=run.id, employee_id=emp.id,
                    base_salary=emp.base_salary, overtime_amount=overtime_amount,
                    deductions=deduction, net_salary=net))
                gross_total += gross; deduction_total += deduction; net_total += net
            run.gross_total, run.deduction_total, run.net_total = gross_total, deduction_total, net_total
            s.add(AuditLog(actor=actor, username=actor, action="GENERATE_PAYROLL",
                entity="PayrollRun", details=f"{period_key} | employees={len(staff)} | net={net_total}"))
            s.commit()
            return True, f"حقوق {len(staff)} نفر محاسبه شد؛ خالص پرداختی {net_total:,} ریال."

    def payroll_lines(self, run_id):
        with SessionLocal() as s:
            return s.query(PayrollLine).filter_by(payroll_run_id=int(run_id)).all()


    # Phase 101 advanced HR operations
    def positions(self):
        with SessionLocal() as s:
            return s.query(HRPosition).filter_by(is_active=True).order_by(HRPosition.title).all()

    def create_position(self, code, title, department_id, grade, actor):
        if not code.strip() or not title.strip(): return False, "کد و عنوان سمت الزامی است."
        with SessionLocal() as s:
            if s.query(HRPosition).filter_by(code=code.strip()).first(): return False, "کد سمت تکراری است."
            if department_id and not s.get(HRDepartment, int(department_id)): return False, "واحد سازمانی معتبر نیست."
            s.add(HRPosition(code=code.strip(), title=title.strip(), department_id=int(department_id) if department_id else None, grade=grade.strip()))
            s.add(AuditLog(actor=actor, username=actor, action="CREATE_HR_POSITION", entity="HRPosition", details=f"{code} | {title}")); s.commit(); return True, "سمت سازمانی ثبت شد."

    def contracts(self):
        with SessionLocal() as s:
            return s.query(EmploymentContract, Employee).join(Employee, Employee.id==EmploymentContract.employee_id).order_by(EmploymentContract.id.desc()).all()

    def create_contract(self, employee_id, contract_no, contract_type, start_date, end_date, base_salary, working_hours, actor, notes=""):
        try:
            start=datetime.strptime(start_date, "%Y-%m-%d"); end=datetime.strptime(end_date, "%Y-%m-%d") if end_date.strip() else None; salary=int(base_salary); hours=int(working_hours)
        except (TypeError,ValueError): return False, "تاریخ، حقوق یا ساعات کاری معتبر نیست."
        if end and end < start or salary < 0 or hours <= 0: return False, "مقادیر قرارداد معتبر نیست."
        with SessionLocal() as s:
            if not s.get(Employee,int(employee_id)): return False,"پرسنل پیدا نشد."
            if s.query(EmploymentContract).filter_by(contract_no=contract_no.strip()).first(): return False,"شماره قرارداد تکراری است."
            s.add(EmploymentContract(employee_id=int(employee_id),contract_no=contract_no.strip(),contract_type=contract_type,start_date=start,end_date=end,base_salary=salary,working_hours=hours,notes=notes.strip(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_EMPLOYMENT_CONTRACT",entity="EmploymentContract",details=contract_no.strip())); s.commit(); return True,"قرارداد استخدامی ثبت شد."

    def salary_components(self):
        with SessionLocal() as s: return s.query(SalaryComponent).filter_by(is_active=True).order_by(SalaryComponent.name).all()

    def create_salary_component(self, code, name, kind, amount, taxable, insurable, actor):
        try: amount=int(amount)
        except ValueError: return False,"مبلغ باید عدد صحیح باشد."
        if not code.strip() or not name.strip() or amount < 0: return False,"کد، نام و مبلغ معتبر الزامی است."
        with SessionLocal() as s:
            if s.query(SalaryComponent).filter_by(code=code.strip()).first(): return False,"کد مزایا/کسورات تکراری است."
            s.add(SalaryComponent(code=code.strip(),name=name.strip(),component_type=kind,default_amount=amount,taxable=bool(taxable),insurable=bool(insurable)))
            s.add(AuditLog(actor=actor,username=actor,action="CREATE_SALARY_COMPONENT",entity="SalaryComponent",details=f"{code} | {name}")); s.commit(); return True,"مولفه حقوق ثبت شد."

    def assign_salary_component(self, employee_id, component_id, amount, actor):
        try: amount=int(amount)
        except ValueError: return False,"مبلغ معتبر نیست."
        if amount < 0: return False,"مبلغ نمی‌تواند منفی باشد."
        with SessionLocal() as s:
            if not s.get(Employee,int(employee_id)) or not s.get(SalaryComponent,int(component_id)): return False,"پرسنل یا مولفه پیدا نشد."
            old=s.query(EmployeeSalaryComponent).filter_by(employee_id=int(employee_id),component_id=int(component_id),active=True).first()
            if old: old.amount=amount
            else: s.add(EmployeeSalaryComponent(employee_id=int(employee_id),component_id=int(component_id),amount=amount))
            s.add(AuditLog(actor=actor,username=actor,action="ASSIGN_SALARY_COMPONENT",entity="EmployeeSalaryComponent",details=f"employee={employee_id} component={component_id} amount={amount}")); s.commit(); return True,"مولفه حقوق به پرسنل اختصاص یافت."

    def leave_balances(self, year):
        with SessionLocal() as s:
            return s.query(LeaveBalance,Employee).join(Employee,Employee.id==LeaveBalance.employee_id).filter(LeaveBalance.year==int(year)).order_by(Employee.last_name).all()

    def upsert_leave_balance(self, employee_id, year, leave_type, entitlement, carried, actor):
        try: year,entitlement,carried=int(year),int(entitlement),int(carried)
        except ValueError: return False,"سال و روزها باید عدد صحیح باشند."
        if entitlement<0 or carried<0:return False,"روزها نمی‌توانند منفی باشند."
        with SessionLocal() as s:
            if not s.get(Employee,int(employee_id)): return False,"پرسنل پیدا نشد."
            b=s.query(LeaveBalance).filter_by(employee_id=int(employee_id),year=year,leave_type=leave_type).first()
            if not b: b=LeaveBalance(employee_id=int(employee_id),year=year,leave_type=leave_type); s.add(b)
            b.entitlement_days=entitlement; b.carried_days=carried
            used=s.query(func.coalesce(func.sum(LeaveRequest.days),0)).filter(LeaveRequest.employee_id==int(employee_id),LeaveRequest.leave_type==leave_type,LeaveRequest.status=="Approved",func.strftime("%Y",LeaveRequest.start_date)==str(year)).scalar() or 0
            b.used_days=int(used); b.updated_at=datetime.utcnow(); s.add(AuditLog(actor=actor,username=actor,action="UPDATE_LEAVE_BALANCE",entity="LeaveBalance",details=f"employee={employee_id} year={year}")); s.commit(); return True,"مانده مرخصی به‌روزرسانی شد."

    def approve_payroll(self, run_id, decision, actor, note=""):
        if decision not in ("Approved","Rejected"): return False,"تصمیم نامعتبر است."
        with SessionLocal() as s:
            run=s.get(PayrollRun,int(run_id))
            if not run:return False,"دوره حقوق پیدا نشد."
            run.status="Approved" if decision=="Approved" else "Rejected"
            s.add(PayrollApproval(payroll_run_id=run.id,decision=decision,approver=actor,note=note.strip(),decided_at=datetime.utcnow()))
            s.add(AuditLog(actor=actor,username=actor,action="APPROVE_PAYROLL",entity="PayrollRun",details=f"{run.period_key} -> {decision}")); s.commit(); return True,"وضعیت حقوق به‌روزرسانی شد."

    def post_payroll_to_gl(self, run_id, debit_account_id, credit_account_id, actor):
        with SessionLocal() as s:
            run=s.get(PayrollRun,int(run_id))
            if not run:return False,"دوره حقوق پیدا نشد."
            if run.status!="Approved":return False,"ابتدا دوره حقوق باید تأیید شود."
            if s.query(PayrollPosting).filter_by(payroll_run_id=run.id).first():return False,"این دوره قبلاً به دفترکل منتقل شده است."
            debit,credit=s.get(FinanceAccount,int(debit_account_id)),s.get(FinanceAccount,int(credit_account_id))
            if not debit or not credit or debit.id==credit.id:return False,"حساب‌های دفترکل معتبر نیستند."
            amount=int(run.gross_total or 0)
            if amount<=0:return False,"مبلغ حقوق برای ثبت در دفترکل صفر است."
            no=f"PAY-{run.period_key.replace('-','')}-{run.id}"
            if s.query(JournalEntry).filter_by(entry_no=no).first():return False,"سند حقوق از قبل وجود دارد."
            entry=JournalEntry(entry_no=no,entry_date=datetime.utcnow(),description=f"ثبت حقوق و دستمزد {run.period_key}",status="Posted",created_by=actor,source_type="payroll",source_id=run.id)
            s.add(entry);s.flush()
            s.add_all([JournalLine(entry_id=entry.id,account_id=debit.id,debit=amount,credit=0,memo="هزینه حقوق"),JournalLine(entry_id=entry.id,account_id=credit.id,debit=0,credit=amount,memo="بستانکار حقوق پرداختنی")])
            s.add(PayrollPosting(payroll_run_id=run.id,journal_entry_id=entry.id,debit_account_id=debit.id,credit_account_id=credit.id,amount=amount,status="Posted",posted_by=actor,posted_at=datetime.utcnow()))
            s.add(AuditLog(actor=actor,username=actor,action="POST_PAYROLL_TO_GL",entity="PayrollRun",details=f"{run.period_key} | {amount}")); s.commit(); return True,f"حقوق به دفترکل منتقل شد: {no}"

    def payroll_postings(self):
        with SessionLocal() as s: return s.query(PayrollPosting).order_by(PayrollPosting.id.desc()).all()

    def summary(self):
        with SessionLocal() as s:
            return {"employees": s.query(Employee).filter_by(is_active=True).count(),
                    "pending_leaves": s.query(LeaveRequest).filter_by(status="Pending").count(),
                    "departments": s.query(HRDepartment).filter_by(is_active=True).count()}
