from pathlib import Path
root=Path('/mnt/data/p113')
models=root/'app/db/models.py'
s=models.read_text()
needle='class SecurityPolicy(Base):\n'
insert='''# Phase 113 — Enterprise Integration Hub\nclass IntegrationEndpoint(Base):\n    __tablename__ = "integration_endpoints"\n    id: Mapped[int] = mapped_column(Integer, primary_key=True)\n    name: Mapped[str] = mapped_column(String(160), unique=True)\n    system_type: Mapped[str] = mapped_column(String(80), default="REST")\n    base_url: Mapped[str] = mapped_column(String(500), default="")\n    auth_type: Mapped[str] = mapped_column(String(40), default="None")\n    auth_token: Mapped[str] = mapped_column(String(500), default="")\n    active: Mapped[bool] = mapped_column(Boolean, default=True)\n    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15)\n    retry_count: Mapped[int] = mapped_column(Integer, default=3)\n    created_by: Mapped[str] = mapped_column(String(100), default="system")\n    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)\n    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)\n\nclass IntegrationJob(Base):\n    __tablename__ = "integration_jobs"\n    id: Mapped[int] = mapped_column(Integer, primary_key=True)\n    endpoint_id: Mapped[int] = mapped_column(ForeignKey("integration_endpoints.id"))\n    name: Mapped[str] = mapped_column(String(160))\n    operation: Mapped[str] = mapped_column(String(30), default="GET")\n    path: Mapped[str] = mapped_column(String(500), default="")\n    payload: Mapped[str] = mapped_column(Text, default="")\n    schedule_minutes: Mapped[int] = mapped_column(Integer, default=0)\n    active: Mapped[bool] = mapped_column(Boolean, default=True)\n    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)\n    next_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)\n    created_by: Mapped[str] = mapped_column(String(100), default="system")\n    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)\n\nclass IntegrationRun(Base):\n    __tablename__ = "integration_runs"\n    id: Mapped[int] = mapped_column(Integer, primary_key=True)\n    job_id: Mapped[int] = mapped_column(ForeignKey("integration_jobs.id"))\n    status: Mapped[str] = mapped_column(String(30), default="Pending")\n    attempt: Mapped[int] = mapped_column(Integer, default=1)\n    http_status: Mapped[int] = mapped_column(Integer, default=0)\n    duration_ms: Mapped[int] = mapped_column(Integer, default=0)\n    response_excerpt: Mapped[str] = mapped_column(Text, default="")\n    error_message: Mapped[str] = mapped_column(Text, default="")\n    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)\n    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)\n    triggered_by: Mapped[str] = mapped_column(String(100), default="system")\n\nclass IntegrationEvent(Base):\n    __tablename__ = "integration_events"\n    id: Mapped[int] = mapped_column(Integer, primary_key=True)\n    endpoint_id: Mapped[int | None] = mapped_column(ForeignKey("integration_endpoints.id"), nullable=True)\n    direction: Mapped[str] = mapped_column(String(20), default="Inbound")\n    event_type: Mapped[str] = mapped_column(String(100), default="Webhook")\n    external_id: Mapped[str] = mapped_column(String(160), default="")\n    payload: Mapped[str] = mapped_column(Text, default="")\n    status: Mapped[str] = mapped_column(String(30), default="Received")\n    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)\n    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)\n\n'''
if 'class IntegrationEndpoint(Base):' not in s:
    s=s.replace(needle,insert+needle)
# add permissions
needle='                ("multi_company.manage", "Multi-Company Management", "مدیریت چندشرکتی"),\n'
repl=needle+'                ("integration.view", "Integration Hub View", "مشاهده مرکز یکپارچه‌سازی"),\n                ("integration.manage", "Integration Hub Management", "مدیریت مرکز یکپارچه‌سازی"),\n'
s=s.replace(needle,repl)
# role permissions
s=s.replace('"multi_company.view", "multi_company.manage", "group.finance"', '"multi_company.view", "multi_company.manage", "integration.view", "integration.manage", "group.finance"')
s=s.replace('"group.finance", "compliance.view"', '"group.finance", "integration.view", "compliance.view"')
models.write_text(s)

svc=root/'app/services/integration_hub_service.py'
svc.write_text('''from datetime import datetime, timedelta\nimport json\nimport time\nimport urllib.request\nimport urllib.error\nfrom app.db.models import SessionLocal, IntegrationEndpoint, IntegrationJob, IntegrationRun, IntegrationEvent, AuditLog\n\nclass IntegrationHubService:\n    def dashboard(self):\n        with SessionLocal() as s:\n            endpoints=s.query(IntegrationEndpoint).count()\n            active=s.query(IntegrationEndpoint).filter_by(active=True).count()\n            jobs=s.query(IntegrationJob).count()\n            failed=s.query(IntegrationRun).filter(IntegrationRun.status=="Failed").count()\n            success=s.query(IntegrationRun).filter(IntegrationRun.status=="Success").count()\n            inbound=s.query(IntegrationEvent).filter(IntegrationEvent.direction=="Inbound").count()\n            return dict(endpoints=endpoints,active=active,jobs=jobs,failed=failed,success=success,inbound=inbound)\n\n    def endpoints(self):\n        with SessionLocal() as s: return s.query(IntegrationEndpoint).order_by(IntegrationEndpoint.id.desc()).limit(200).all()\n\n    def jobs(self):\n        with SessionLocal() as s: return s.query(IntegrationJob).order_by(IntegrationJob.id.desc()).limit(300).all()\n\n    def runs(self):\n        with SessionLocal() as s: return s.query(IntegrationRun).order_by(IntegrationRun.id.desc()).limit(300).all()\n\n    def events(self):\n        with SessionLocal() as s: return s.query(IntegrationEvent).order_by(IntegrationEvent.id.desc()).limit(300).all()\n\n    def create_endpoint(self,name,system_type,url,auth_type,token,timeout,retries,actor):\n        name=name.strip(); url=url.strip()\n        if not name or not url: return False,"نام و URL الزامی است."\n        with SessionLocal() as s:\n            if s.query(IntegrationEndpoint).filter_by(name=name).first(): return False,"این Endpoint قبلاً ثبت شده است."\n            s.add(IntegrationEndpoint(name=name,system_type=system_type.strip() or "REST",base_url=url,auth_type=auth_type.strip() or "None",auth_token=token.strip(),timeout_seconds=max(3,int(timeout)),retry_count=max(0,int(retries)),created_by=actor,updated_at=datetime.utcnow()))\n            s.commit()\n        return True,"Endpoint ثبت شد."\n\n    def toggle_endpoint(self,endpoint_id,active):\n        with SessionLocal() as s:\n            row=s.get(IntegrationEndpoint,endpoint_id)\n            if not row:return False,"Endpoint پیدا نشد."\n            row.active=bool(active); row.updated_at=datetime.utcnow(); s.commit()\n        return True,"وضعیت Endpoint تغییر کرد."\n\n    def create_job(self,endpoint_id,name,operation,path,payload,schedule,actor):\n        if not name.strip(): return False,"نام Job الزامی است."\n        with SessionLocal() as s:\n            if not s.get(IntegrationEndpoint,endpoint_id): return False,"Endpoint پیدا نشد."\n            row=IntegrationJob(endpoint_id=endpoint_id,name=name.strip(),operation=operation,path=path.strip(),payload=payload or "",schedule_minutes=max(0,int(schedule)),created_by=actor)\n            if row.schedule_minutes>0: row.next_run_at=datetime.utcnow()+timedelta(minutes=row.schedule_minutes)\n            s.add(row); s.commit()\n        return True,"Integration Job ثبت شد."\n\n    def toggle_job(self,job_id,active):\n        with SessionLocal() as s:\n            row=s.get(IntegrationJob,job_id)\n            if not row:return False,"Job پیدا نشد."\n            row.active=bool(active); s.commit()\n        return True,"وضعیت Job تغییر کرد."\n\n    def run_job(self,job_id,actor):\n        with SessionLocal() as s:\n            job=s.get(IntegrationJob,job_id); endpoint=s.get(IntegrationEndpoint,job.endpoint_id) if job else None\n            if not job or not endpoint:return False,"Job یا Endpoint پیدا نشد."\n            if not endpoint.active:return False,"Endpoint غیرفعال است."\n            url=endpoint.base_url.rstrip('/')+'/'+job.path.lstrip('/') if job.path else endpoint.base_url\n            payload=job.payload or ""; method=job.operation.upper()\n            headers={"User-Agent":"AshkanERP-IntegrationHub/1.0","Accept":"application/json"}\n            if payload: headers["Content-Type"]="application/json"\n            if endpoint.auth_type.lower()=="bearer" and endpoint.auth_token: headers["Authorization"]="Bearer "+endpoint.auth_token\n            elif endpoint.auth_type.lower()=="api-key" and endpoint.auth_token: headers["X-API-Key"]=endpoint.auth_token\n            last_error=""\n            for attempt in range(1,endpoint.retry_count+2):\n                started=datetime.utcnow(); t=time.perf_counter(); status=0; response=""; error=""; ok=False\n                try:\n                    data=payload.encode('utf-8') if payload and method not in ('GET','HEAD') else None\n                    req=urllib.request.Request(url,data=data,headers=headers,method=method)\n                    with urllib.request.urlopen(req,timeout=endpoint.timeout_seconds) as resp:\n                        status=resp.status; response=resp.read(1200).decode('utf-8','replace'); ok=200<=status<300\n                        if not ok: error=f"HTTP {status}"\n                except urllib.error.HTTPError as e:\n                    status=e.code; error=f"HTTP {e.code}: {str(e.reason)}"\n                    try: response=e.read(1200).decode('utf-8','replace')\n                    except Exception: pass\n                except Exception as e:\n                    error=str(e)\n                duration=int((time.perf_counter()-t)*1000); last_error=error\n                run=IntegrationRun(job_id=job.id,status="Success" if ok else "Failed",attempt=attempt,http_status=status,duration_ms=duration,response_excerpt=response,error_message=error,started_at=started,finished_at=datetime.utcnow(),triggered_by=actor)\n                s.add(run)\n                if ok:\n                    job.last_run_at=datetime.utcnow(); job.next_run_at=datetime.utcnow()+timedelta(minutes=job.schedule_minutes) if job.schedule_minutes>0 else None\n                    s.add(AuditLog(actor=actor,action="integration.job_run",entity_type="IntegrationJob",entity_id=str(job.id),details=f"Success HTTP {status}"))\n                    s.commit(); return True,f"Job با موفقیت اجرا شد. HTTP {status}"\n                if attempt<=endpoint.retry_count: s.flush(); time.sleep(min(2,attempt*0.25))\n            job.last_run_at=datetime.utcnow(); job.next_run_at=datetime.utcnow()+timedelta(minutes=job.schedule_minutes) if job.schedule_minutes>0 else None\n            s.add(AuditLog(actor=actor,action="integration.job_failed",entity_type="IntegrationJob",entity_id=str(job.id),details=last_error[:500]))\n            s.commit(); return False,f"اجرای Job ناموفق بود: {last_error[:220]}"\n\n    def record_event(self,endpoint_id,direction,event_type,external_id,payload,status="Received"):\n        with SessionLocal() as s:\n            row=IntegrationEvent(endpoint_id=endpoint_id,direction=direction,event_type=event_type,external_id=external_id,payload=payload,status=status)\n            s.add(row); s.commit(); return row.id\n\n    def process_due_jobs(self,actor):\n        now=datetime.utcnow(); due=[]\n        with SessionLocal() as s: due=[j.id for j in s.query(IntegrationJob).filter_by(active=True).filter(IntegrationJob.next_run_at.is_not(None),IntegrationJob.next_run_at<=now).all()]\n        success=failed=0\n        for job_id in due:\n            ok,_=self.run_job(job_id,actor); success+=int(ok); failed+=int(not ok)\n        return success,failed\n''')

ui=root/'app/ui/main_window.py'
s=ui.read_text()
s=s.replace('from app.services.security_governance_service import SecurityGovernanceService\n','from app.services.security_governance_service import SecurityGovernanceService\nfrom app.services.integration_hub_service import IntegrationHubService\n')
s=s.replace('        self.security_governance = SecurityGovernanceService()\n','        self.security_governance = SecurityGovernanceService()\n        self.integration_hub = IntegrationHubService()\n')
needle='        if self.can("security.governance.view") or self.can("security.governance.manage"):\n            self.add_page("security_governance", "امنیت و حاکمیت سازمانی", self.security_governance_page,\n                          "security.governance.view" if self.can("security.governance.view") else "security.governance.manage", "🔐")\n'
repl=needle+'        if self.can("integration.view") or self.can("integration.manage"):\n            self.add_page("integration_hub", "مرکز یکپارچه‌سازی سازمانی", self.integration_hub_page,\n                          "integration.view" if self.can("integration.view") else "integration.manage", "🔌")\n'
s=s.replace(needle,repl)
# Insert page before security governance method
marker='    def security_governance_page(self, layout):\n'
page=r'''    def integration_hub_page(self, layout):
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

'''
if marker in s and 'def integration_hub_page' not in s:
    s=s.replace(marker,page+marker)
ui.write_text(s)

readme=root/'README_PHASE113.md'
readme.write_text('''# AshkanERP — Phase 113\n\n## Enterprise Integration Hub\n\nاین مرحله یک لایه یکپارچه‌سازی سازمانی برای اتصال سرویس‌های REST/Webhook و اجرای Integration Jobها اضافه می‌کند.\n\n### امکانات\n- Integration Endpoints\n- REST GET/POST/PUT/PATCH/DELETE/HEAD\n- Bearer / API-Key authentication\n- Integration Jobs با زمان‌بندی دقیقه‌ای\n- Retry و Failure Handling\n- Run History و HTTP status / duration\n- Inbound Integration Events\n- Due Job Scanner\n- Audit Log برای اجرای موفق/ناموفق Job\n- RBAC: `integration.view`, `integration.manage`\n\nMigration کاملاً افزایشی است و دیتابیس/اطلاعات قبلی حذف نمی‌شود.\n''')
print('patched')
