from datetime import datetime
from app.db.models import SessionLocal, LegalEntity, EntityUserAccess, IntercompanyTransaction, AuditLog

class MultiCompanyService:
    def entities(self, active_only=False):
        with SessionLocal() as s:
            q=s.query(LegalEntity).order_by(LegalEntity.is_parent.desc(), LegalEntity.name)
            if active_only: q=q.filter(LegalEntity.is_active.is_(True))
            return q.all()

    def create_entity(self, code, name, legal_name='', country='Iran', currency='IRR', tax_id='', is_parent=False, actor='system'):
        code=code.strip().upper(); name=name.strip()
        if not code or not name: raise ValueError('کد و نام شرکت الزامی است')
        with SessionLocal() as s:
            if s.query(LegalEntity).filter_by(code=code).first(): raise ValueError('کد شرکت تکراری است')
            if is_parent: s.query(LegalEntity).update({LegalEntity.is_parent:False})
            e=LegalEntity(code=code,name=name,legal_name=legal_name.strip(),country=country.strip() or 'Iran',currency=currency.strip().upper() or 'IRR',tax_id=tax_id.strip(),is_parent=bool(is_parent),is_active=True)
            s.add(e); s.flush()
            s.add(AuditLog(actor=actor,username=actor,action='CREATE_LEGAL_ENTITY',entity='LegalEntity',details=code))
            s.commit(); return e.id

    def set_active(self, entity_id, active, actor='system'):
        with SessionLocal() as s:
            e=s.get(LegalEntity,int(entity_id));
            if not e: raise ValueError('شرکت یافت نشد')
            e.is_active=bool(active); s.add(AuditLog(actor=actor,username=actor,action='UPDATE_LEGAL_ENTITY',entity='LegalEntity',details=f'{e.code}: active={active}')); s.commit()

    def grant_user(self, entity_id, username, is_default=False, actor='system'):
        with SessionLocal() as s:
            e=s.get(LegalEntity,int(entity_id));
            if not e: raise ValueError('شرکت یافت نشد')
            username=username.strip()
            if not username: raise ValueError('نام کاربری الزامی است')
            if is_default: s.query(EntityUserAccess).filter_by(username=username).update({EntityUserAccess.is_default:False})
            row=s.query(EntityUserAccess).filter_by(entity_id=e.id,username=username).first()
            if not row: row=EntityUserAccess(entity_id=e.id,username=username); s.add(row)
            row.is_default=bool(is_default); s.add(AuditLog(actor=actor,username=actor,action='GRANT_ENTITY_ACCESS',entity='EntityUserAccess',details=f'{username}->{e.code}')); s.commit()

    def access_for_user(self, username):
        with SessionLocal() as s:
            return s.query(LegalEntity).join(EntityUserAccess, EntityUserAccess.entity_id==LegalEntity.id).filter(EntityUserAccess.username==username,LegalEntity.is_active.is_(True)).order_by(EntityUserAccess.is_default.desc(),LegalEntity.name).all()

    def intercompany(self, status=None):
        with SessionLocal() as s:
            q=s.query(IntercompanyTransaction).order_by(IntercompanyTransaction.transaction_date.desc(),IntercompanyTransaction.id.desc())
            if status and status!='All': q=q.filter(IntercompanyTransaction.status==status)
            return q.limit(200).all()

    def create_intercompany(self, source, target, amount, reference='', currency='IRR', actor='system'):
        source=source.strip(); target=target.strip()
        if not source or not target or source==target: raise ValueError('مبدأ و مقصد باید متفاوت باشند')
        amount=int(amount)
        with SessionLocal() as s:
            row=IntercompanyTransaction(source_entity=source,target_entity=target,reference=reference.strip(),amount=amount,currency=currency.strip().upper() or 'IRR',status='Open',elimination_status='Pending')
            s.add(row); s.flush(); s.add(AuditLog(actor=actor,username=actor,action='CREATE_INTERCOMPANY',entity='IntercompanyTransaction',details=f'{source}->{target}:{amount}')); s.commit(); return row.id

    def update_status(self, tx_id, status=None, elimination_status=None, actor='system'):
        with SessionLocal() as s:
            row=s.get(IntercompanyTransaction,int(tx_id));
            if not row: raise ValueError('تراکنش یافت نشد')
            if status: row.status=status
            if elimination_status: row.elimination_status=elimination_status
            s.add(AuditLog(actor=actor,username=actor,action='UPDATE_INTERCOMPANY',entity='IntercompanyTransaction',details=str(row.id))); s.commit()

    def summary(self):
        with SessionLocal() as s:
            rows=s.query(IntercompanyTransaction).all()
            return {'entities':s.query(LegalEntity).filter(LegalEntity.is_active.is_(True)).count(),'transactions':len(rows),'open':sum(1 for x in rows if x.status=='Open'),'pending_elimination':sum(1 for x in rows if x.elimination_status=='Pending'),'open_amount':sum(int(x.amount or 0) for x in rows if x.status=='Open'),'pending_amount':sum(int(x.amount or 0) for x in rows if x.elimination_status=='Pending')}
