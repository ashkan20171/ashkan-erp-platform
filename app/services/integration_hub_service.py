from datetime import datetime, timedelta
import json
import time
import urllib.request
import urllib.error
from app.db.models import SessionLocal, IntegrationEndpoint, IntegrationJob, IntegrationRun, IntegrationEvent, AuditLog

class IntegrationHubService:
    def dashboard(self):
        with SessionLocal() as s:
            endpoints=s.query(IntegrationEndpoint).count()
            active=s.query(IntegrationEndpoint).filter_by(active=True).count()
            jobs=s.query(IntegrationJob).count()
            failed=s.query(IntegrationRun).filter(IntegrationRun.status=="Failed").count()
            success=s.query(IntegrationRun).filter(IntegrationRun.status=="Success").count()
            inbound=s.query(IntegrationEvent).filter(IntegrationEvent.direction=="Inbound").count()
            return dict(endpoints=endpoints,active=active,jobs=jobs,failed=failed,success=success,inbound=inbound)

    def endpoints(self):
        with SessionLocal() as s: return s.query(IntegrationEndpoint).order_by(IntegrationEndpoint.id.desc()).limit(200).all()

    def jobs(self):
        with SessionLocal() as s: return s.query(IntegrationJob).order_by(IntegrationJob.id.desc()).limit(300).all()

    def runs(self):
        with SessionLocal() as s: return s.query(IntegrationRun).order_by(IntegrationRun.id.desc()).limit(300).all()

    def events(self):
        with SessionLocal() as s: return s.query(IntegrationEvent).order_by(IntegrationEvent.id.desc()).limit(300).all()

    def create_endpoint(self,name,system_type,url,auth_type,token,timeout,retries,actor):
        name=name.strip(); url=url.strip()
        if not name or not url: return False,"نام و URL الزامی است."
        with SessionLocal() as s:
            if s.query(IntegrationEndpoint).filter_by(name=name).first(): return False,"این Endpoint قبلاً ثبت شده است."
            s.add(IntegrationEndpoint(name=name,system_type=system_type.strip() or "REST",base_url=url,auth_type=auth_type.strip() or "None",auth_token=token.strip(),timeout_seconds=max(3,int(timeout)),retry_count=max(0,int(retries)),created_by=actor,updated_at=datetime.utcnow()))
            s.commit()
        return True,"Endpoint ثبت شد."

    def toggle_endpoint(self,endpoint_id,active):
        with SessionLocal() as s:
            row=s.get(IntegrationEndpoint,endpoint_id)
            if not row:return False,"Endpoint پیدا نشد."
            row.active=bool(active); row.updated_at=datetime.utcnow(); s.commit()
        return True,"وضعیت Endpoint تغییر کرد."

    def create_job(self,endpoint_id,name,operation,path,payload,schedule,actor):
        if not name.strip(): return False,"نام Job الزامی است."
        with SessionLocal() as s:
            if not s.get(IntegrationEndpoint,endpoint_id): return False,"Endpoint پیدا نشد."
            row=IntegrationJob(endpoint_id=endpoint_id,name=name.strip(),operation=operation,path=path.strip(),payload=payload or "",schedule_minutes=max(0,int(schedule)),created_by=actor)
            if row.schedule_minutes>0: row.next_run_at=datetime.utcnow()+timedelta(minutes=row.schedule_minutes)
            s.add(row); s.commit()
        return True,"Integration Job ثبت شد."

    def toggle_job(self,job_id,active):
        with SessionLocal() as s:
            row=s.get(IntegrationJob,job_id)
            if not row:return False,"Job پیدا نشد."
            row.active=bool(active); s.commit()
        return True,"وضعیت Job تغییر کرد."

    def run_job(self,job_id,actor):
        with SessionLocal() as s:
            job=s.get(IntegrationJob,job_id); endpoint=s.get(IntegrationEndpoint,job.endpoint_id) if job else None
            if not job or not endpoint:return False,"Job یا Endpoint پیدا نشد."
            if not endpoint.active:return False,"Endpoint غیرفعال است."
            url=endpoint.base_url.rstrip('/')+'/'+job.path.lstrip('/') if job.path else endpoint.base_url
            payload=job.payload or ""; method=job.operation.upper()
            headers={"User-Agent":"AshkanERP-IntegrationHub/1.0","Accept":"application/json"}
            if payload: headers["Content-Type"]="application/json"
            if endpoint.auth_type.lower()=="bearer" and endpoint.auth_token: headers["Authorization"]="Bearer "+endpoint.auth_token
            elif endpoint.auth_type.lower()=="api-key" and endpoint.auth_token: headers["X-API-Key"]=endpoint.auth_token
            last_error=""
            for attempt in range(1,endpoint.retry_count+2):
                started=datetime.utcnow(); t=time.perf_counter(); status=0; response=""; error=""; ok=False
                try:
                    data=payload.encode('utf-8') if payload and method not in ('GET','HEAD') else None
                    req=urllib.request.Request(url,data=data,headers=headers,method=method)
                    with urllib.request.urlopen(req,timeout=endpoint.timeout_seconds) as resp:
                        status=resp.status; response=resp.read(1200).decode('utf-8','replace'); ok=200<=status<300
                        if not ok: error=f"HTTP {status}"
                except urllib.error.HTTPError as e:
                    status=e.code; error=f"HTTP {e.code}: {str(e.reason)}"
                    try: response=e.read(1200).decode('utf-8','replace')
                    except Exception: pass
                except Exception as e:
                    error=str(e)
                duration=int((time.perf_counter()-t)*1000); last_error=error
                run=IntegrationRun(job_id=job.id,status="Success" if ok else "Failed",attempt=attempt,http_status=status,duration_ms=duration,response_excerpt=response,error_message=error,started_at=started,finished_at=datetime.utcnow(),triggered_by=actor)
                s.add(run)
                if ok:
                    job.last_run_at=datetime.utcnow(); job.next_run_at=datetime.utcnow()+timedelta(minutes=job.schedule_minutes) if job.schedule_minutes>0 else None
                    s.add(AuditLog(actor=actor,username=actor,action="integration.job_run",entity="IntegrationJob",details=f"Success HTTP {status}"))
                    s.commit(); return True,f"Job با موفقیت اجرا شد. HTTP {status}"
                if attempt<=endpoint.retry_count: s.flush(); time.sleep(min(2,attempt*0.25))
            job.last_run_at=datetime.utcnow(); job.next_run_at=datetime.utcnow()+timedelta(minutes=job.schedule_minutes) if job.schedule_minutes>0 else None
            s.add(AuditLog(actor=actor,username=actor,action="integration.job_failed",entity="IntegrationJob",details=last_error[:500]))
            s.commit(); return False,f"اجرای Job ناموفق بود: {last_error[:220]}"

    def record_event(self,endpoint_id,direction,event_type,external_id,payload,status="Received"):
        with SessionLocal() as s:
            row=IntegrationEvent(endpoint_id=endpoint_id,direction=direction,event_type=event_type,external_id=external_id,payload=payload,status=status)
            s.add(row); s.commit(); return row.id

    def process_due_jobs(self,actor):
        now=datetime.utcnow(); due=[]
        with SessionLocal() as s: due=[j.id for j in s.query(IntegrationJob).filter_by(active=True).filter(IntegrationJob.next_run_at.is_not(None),IntegrationJob.next_run_at<=now).all()]
        success=failed=0
        for job_id in due:
            ok,_=self.run_job(job_id,actor); success+=int(ok); failed+=int(not ok)
        return success,failed
