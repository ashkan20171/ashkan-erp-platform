import hashlib, os, shutil, re
from pathlib import Path
from datetime import datetime
from sqlalchemy import or_
from app.core.config import BASE_DIR
from app.db.models import SessionLocal, Document, DocumentVersion, DocumentAccess, DocumentLink, User

class DocumentManagementService:
    def __init__(self):
        self.storage=Path(BASE_DIR)/"storage"/"documents"
        self.storage.mkdir(parents=True,exist_ok=True)
    def documents(self,query="",doc_type=None):
        with SessionLocal() as s:
            q=s.query(Document)
            if query.strip():
                term=f"%{query.strip()}%"
                q=q.filter(or_(Document.name.ilike(term),Document.tags.ilike(term),Document.document_type.ilike(term)))
            if doc_type: q=q.filter_by(document_type=doc_type)
            return q.order_by(Document.id.desc()).all()
    def _copy_file(self,source,document_id,version_no):
        src=Path(source)
        if not src.is_file(): raise FileNotFoundError("فایل انتخاب‌شده پیدا نشد.")
        folder=self.storage/str(document_id); folder.mkdir(parents=True,exist_ok=True)
        safe_name="".join(c for c in src.name if c.isalnum() or c in "._- ()")[:180] or "document"
        target=folder/f"v{version_no}_{safe_name}"
        shutil.copy2(src,target)
        digest=hashlib.sha256(target.read_bytes()).hexdigest()
        return target,digest,target.stat().st_size
    def add_document(self,name,doc_type,source,tags,actor):
        if not name.strip(): return False,"عنوان سند الزامی است."
        try:
            with SessionLocal() as s:
                doc=Document(name=name.strip(),document_type=doc_type.strip() or "General",path="",tags=tags.strip())
                s.add(doc); s.flush()
                version=None
                if source:
                    target,digest,size=self._copy_file(source,doc.id,1)
                    version=DocumentVersion(document_id=doc.id,version_no=1,path=str(target),file_name=target.name,
                        file_size=size,checksum=digest,change_note="نسخه اولیه",uploaded_by=actor)
                    s.add(version); doc.path=str(target)
                s.commit()
            return True,"سند ثبت شد."
        except Exception as e: return False,f"ثبت سند ناموفق بود: {e}"
    def versions(self,document_id):
        with SessionLocal() as s:
            return s.query(DocumentVersion).filter_by(document_id=document_id).order_by(DocumentVersion.version_no.desc()).all()
    def add_version(self,document_id,source,note,actor):
        try:
            with SessionLocal() as s:
                doc=s.get(Document,document_id)
                if not doc: return False,"سند پیدا نشد."
                latest=s.query(DocumentVersion).filter_by(document_id=document_id).order_by(DocumentVersion.version_no.desc()).first()
                number=(latest.version_no+1) if latest else 1
                target,digest,size=self._copy_file(source,document_id,number)
                s.add(DocumentVersion(document_id=document_id,version_no=number,path=str(target),file_name=target.name,
                    file_size=size,checksum=digest,change_note=note.strip(),uploaded_by=actor))
                doc.path=str(target); s.commit()
            return True,f"نسخه {number} ثبت شد."
        except Exception as e: return False,f"ثبت نسخه ناموفق بود: {e}"
    def grant_access(self,document_id,username,can_view=True,can_manage=False):
        with SessionLocal() as s:
            if not s.get(Document,document_id) or not s.query(User).filter_by(username=username).first():
                return False,"سند یا کاربر پیدا نشد."
            row=s.query(DocumentAccess).filter_by(document_id=document_id,username=username).first()
            if not row: row=DocumentAccess(document_id=document_id,username=username); s.add(row)
            row.can_view=bool(can_view); row.can_manage=bool(can_manage); s.commit()
        return True,"دسترسی اختصاصی ثبت شد."
    def can_access(self,document_id,username,manage=False):
        with SessionLocal() as s:
            row=s.query(DocumentAccess).filter_by(document_id=document_id,username=username).first()
            if not row: return True
            return bool(row.can_manage if manage else row.can_view)
    def link(self,document_id,entity_type,entity_id,actor):
        with SessionLocal() as s:
            if not s.get(Document,document_id): return False,"سند پیدا نشد."
            exists=s.query(DocumentLink).filter_by(document_id=document_id,entity_type=entity_type,entity_id=str(entity_id)).first()
            if exists: return False,"این ارتباط قبلاً ثبت شده است."
            s.add(DocumentLink(document_id=document_id,entity_type=entity_type,entity_id=str(entity_id),created_by=actor)); s.commit()
        return True,"ارتباط سند ثبت شد."
    def links(self,document_id):
        with SessionLocal() as s:
            return s.query(DocumentLink).filter_by(document_id=document_id).order_by(DocumentLink.id.desc()).all()
    def expiring_documents(self,days=30):
        # Expiry is represented by a reserved tag: expires:YYYY-MM-DD
        from datetime import date, timedelta
        today=date.today(); cutoff=today+timedelta(days=max(0,int(days)))
        matches=[]
        for doc in self.documents():
            for tag in (doc.tags or "").split(","):
                tag=tag.strip()
                if tag.lower().startswith("expires:"):
                    try:
                        due=datetime.strptime(tag.split(":",1)[1].strip(),"%Y-%m-%d").date()
                        if today<=due<=cutoff: matches.append((doc,due))
                    except ValueError: pass
        return matches
    def open_file_path(self,document_id):
        with SessionLocal() as s:
            doc=s.get(Document,document_id)
            if not doc: return None
            path=doc.path
            return path if path and Path(path).is_file() else None
