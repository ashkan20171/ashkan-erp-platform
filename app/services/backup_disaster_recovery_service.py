import json
import sqlite3
import shutil
from datetime import datetime
from pathlib import Path
from sqlalchemy import inspect, text
from app.core.config import DB_PATH, BACKUP_DIR
from app.db.models import SessionLocal, AuditLog, SystemBackupRecord, BackupValidationRecord, DisasterRecoverySnapshot, engine

class BackupDisasterRecoveryService:
    RETENTION_TARGET = 7

    def _record(self, backup_no, path, status, result, actor):
        with SessionLocal() as s:
            conn = sqlite3.connect(str(path))
            tables = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            conn.close()
            s.add(BackupValidationRecord(backup_no=backup_no,file_path=str(path),validation_status=status,integrity_result=result,table_count=tables,file_size_mb=round(Path(path).stat().st_size/1024/1024,2),validated_by=actor))
            s.commit()

    def validate_backup(self, backup_path, actor="system", backup_no=""):
        path=Path(backup_path)
        if not path.exists(): return {"ok":False,"status":"Missing","message":"فایل Backup پیدا نشد."}
        try:
            conn=sqlite3.connect(str(path))
            result=conn.execute("PRAGMA integrity_check").fetchone()[0]
            tables=conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            conn.close()
            ok=result=="ok" and tables>0
            status="Verified" if ok else "Failed"
            self._record(backup_no or path.stem,path,status,str(result),actor)
            with SessionLocal() as s:
                s.add(AuditLog(actor=actor,username=actor,action="BACKUP_VALIDATED",entity="BackupValidationRecord",details=f"path={path};status={status}")); s.commit()
            return {"ok":ok,"status":status,"integrity_result":result,"table_count":tables,"file_size_mb":round(path.stat().st_size/1024/1024,2)}
        except Exception as exc:
            return {"ok":False,"status":"Failed","message":str(exc)}

    def create_full_backup(self, actor="system"):
        BACKUP_DIR.mkdir(exist_ok=True)
        stamp=datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        target=BACKUP_DIR/f"ashkanerp_full_{stamp}.db"
        src=sqlite3.connect(str(DB_PATH)); dst=sqlite3.connect(str(target))
        try: src.backup(dst)
        finally: dst.close(); src.close()
        result=self.validate_backup(target,actor,f"BKP-{stamp}")
        with SessionLocal() as s:
            s.add(SystemBackupRecord(backup_no=f"BKP-{stamp}",file_path=str(target),file_size_mb=result.get("file_size_mb",0),integrity_status=result.get("status","Failed"),backup_type="Full SQLite",created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="DR_FULL_BACKUP_CREATED",entity="SystemBackupRecord",details=str(target))); s.commit()
        return target,result

    def backups(self, limit=100):
        with SessionLocal() as s:
            return s.query(SystemBackupRecord).order_by(SystemBackupRecord.created_at.desc()).limit(limit).all()

    def validations(self, limit=100):
        with SessionLocal() as s:
            return s.query(BackupValidationRecord).order_by(BackupValidationRecord.validated_at.desc()).limit(limit).all()

    def readiness(self):
        rows=self.backups(200)
        verified=sum(1 for r in rows if r.integrity_status=="Verified" and Path(r.file_path).exists())
        latest=rows[0] if rows else None
        age=999999.0
        if latest and latest.created_at:
            age=max(0,(datetime.utcnow()-latest.created_at).total_seconds()/3600)
        score=0
        if verified: score+=35
        if latest and age<=24: score+=30
        elif latest and age<=72: score+=20
        if verified>=self.RETENTION_TARGET: score+=20
        elif verified>=3: score+=10
        if latest and latest.integrity_status=="Verified": score+=15
        return {"readiness_score":min(score,100),"backup_count":len(rows),"verified_backups":verified,"latest_backup_age_hours":round(age,1),"retention_target":self.RETENTION_TARGET,"recovery_point":latest.created_at.isoformat() if latest and latest.created_at else "N/A","recovery_time_target":"Manual restore-to-copy validation"}

    def snapshot(self, actor="system"):
        d=self.readiness()
        notes=json.dumps(d,ensure_ascii=False)
        with SessionLocal() as s:
            s.add(DisasterRecoverySnapshot(**d,notes=notes,created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="DR_READINESS_SNAPSHOT",entity="DisasterRecoverySnapshot",details=notes)); s.commit()
        return d

    def restore_to_copy(self, backup_path, destination, actor="system"):
        src=Path(backup_path); dst=Path(destination)
        check=self.validate_backup(src,actor)
        if not check.get("ok"): return False,"Restore متوقف شد: Backup معتبر نیست."
        try:
            dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists(): return False,"فایل مقصد از قبل وجود دارد."
            shutil.copy2(src,dst)
            post=self.validate_backup(dst,actor,f"RESTORE-{datetime.now().strftime('%Y%m%d%H%M%S')}")
            if not post.get("ok"):
                dst.unlink(missing_ok=True); return False,"اعتبارسنجی فایل Restore شده ناموفق بود."
            with SessionLocal() as s:
                s.add(AuditLog(actor=actor,username=actor,action="DR_RESTORE_TO_COPY",entity="SystemBackupRecord",details=f"source={src};destination={dst}")); s.commit()
            return True,str(dst)
        except Exception as exc:
            return False,str(exc)

    def prune(self, keep=7, actor="system"):
        rows=self.backups(500)
        removed=0
        for row in rows[keep:]:
            path=Path(row.file_path)
            try:
                if path.exists(): path.unlink()
                with SessionLocal() as s:
                    s.delete(s.get(SystemBackupRecord,row.id)); s.commit()
                removed+=1
            except Exception:
                pass
        with SessionLocal() as s:
            s.add(AuditLog(actor=actor,username=actor,action="DR_BACKUP_RETENTION",entity="SystemBackupRecord",details=f"keep={keep};removed={removed}")); s.commit()
        return removed

    def list_files(self):
        return sorted(BACKUP_DIR.glob("*.db"),key=lambda p:p.stat().st_mtime,reverse=True)
