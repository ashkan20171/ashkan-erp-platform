import json
from datetime import datetime
from sqlalchemy import inspect, text
from app.db.models import SessionLocal, Base, AuditLog, DataIntegrityIssue, MigrationHistory, SchemaValidationSnapshot, engine
from app.db.migration import migrate_existing_schema

class DataIntegrityService:
    def schema_status(self):
        inspector = inspect(engine)
        actual = set(inspector.get_table_names())
        expected = set(Base.metadata.tables.keys())
        missing = sorted(expected - actual)
        extra = sorted(actual - expected - {"sqlite_sequence"})
        columns_missing = []
        for table in sorted(expected & actual):
            db_cols = {c["name"] for c in inspector.get_columns(table)}
            orm_cols = {c.name for c in Base.metadata.tables[table].columns}
            for col in sorted(orm_cols - db_cols):
                columns_missing.append({"table": table, "column": col})
        return {"expected_tables": len(expected), "actual_tables": len(actual), "missing_tables": missing, "extra_tables": extra, "missing_columns": columns_missing, "ok": not missing and not columns_missing}

    def foreign_key_check(self):
        with engine.connect() as conn:
            rows = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
        return [{"table": r[0], "rowid": r[1], "parent": r[2], "fkid": r[3]} for r in rows]

    def duplicate_candidates(self):
        checks = [
            ("users", "username"), ("roles", "name"), ("permissions", "code"),
            ("system_settings", "key"), ("currencies", "code"),
            ("legal_entities", "code"), ("enterprise_report_templates", "code"),
        ]
        out=[]
        with engine.connect() as conn:
            tables={r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            for table, col in checks:
                if table not in tables: continue
                cols={r[1] for r in conn.exec_driver_sql(f'PRAGMA table_info("{table}")').fetchall()}
                if col not in cols: continue
                rows=conn.execute(text(f'SELECT "{col}", COUNT(*) c FROM "{table}" GROUP BY "{col}" HAVING COUNT(*) > 1')).fetchall()
                for value,count in rows:
                    out.append({"table":table,"column":col,"value":str(value),"count":int(count)})
        return out

    def null_required_columns(self):
        out=[]
        with engine.connect() as conn:
            inspector=inspect(engine)
            for table in Base.metadata.sorted_tables:
                if table.name not in inspector.get_table_names(): continue
                for col in table.columns:
                    if col.primary_key or col.nullable: continue
                    try:
                        count=conn.execute(text(f'SELECT COUNT(*) FROM "{table.name}" WHERE "{col.name}" IS NULL')).scalar() or 0
                        if count: out.append({"table":table.name,"column":col.name,"count":int(count)})
                    except Exception: pass
        return out

    def scan(self, actor="system"):
        schema=self.schema_status(); fks=self.foreign_key_check(); dups=self.duplicate_candidates(); nulls=self.null_required_columns()
        issues=[]
        for t in schema["missing_tables"]: issues.append(("Schema", "Critical", f"Missing table: {t}"))
        for x in schema["missing_columns"]: issues.append(("Schema", "High", f"Missing column: {x['table']}.{x['column']}"))
        for x in fks: issues.append(("ForeignKey", "High", f"Orphan reference: {x['table']} row {x['rowid']} -> {x['parent']}"))
        for x in dups: issues.append(("Duplicate", "Medium", f"Duplicate {x['table']}.{x['column']}={x['value']} ({x['count']})"))
        for x in nulls: issues.append(("RequiredNull", "High", f"NULL required field: {x['table']}.{x['column']} ({x['count']})"))
        with SessionLocal() as s:
            for category,severity,details in issues:
                exists=s.query(DataIntegrityIssue).filter_by(category=category,details=details,status="Open").first()
                if not exists:
                    s.add(DataIntegrityIssue(category=category,severity=severity,details=details,detected_at=datetime.utcnow(),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="DATA_INTEGRITY_SCAN",entity="DataIntegrity",details=f"issues={len(issues)}"))
            s.commit()
        return {"schema":schema,"foreign_keys":fks,"duplicates":dups,"required_nulls":nulls,"issue_count":len(issues)}

    def reconcile_schema(self, actor="system"):
        before=self.schema_status()
        migrate_existing_schema()
        after=self.schema_status()
        with SessionLocal() as s:
            s.add(MigrationHistory(migration_no=f"MIG-{datetime.now().strftime('%Y%m%d%H%M%S%f')}",migration_type="Schema Reconciliation",status="Completed",details=json.dumps({"before":before,"after":after},ensure_ascii=False,default=str),executed_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="DATA_SCHEMA_RECONCILE",entity="Schema",details="Additive schema reconciliation completed")); s.commit()
        return after

    def snapshot(self, actor="system"):
        d=self.scan(actor); score=100
        score-=min(35,len(d["schema"]["missing_tables"])*10)
        score-=min(25,len(d["schema"]["missing_columns"])*5)
        score-=min(25,len(d["foreign_keys"])*5)
        score-=min(15,len(d["required_nulls"])*3)
        score-=min(15,len(d["duplicates"])*3)
        score=max(0,score)
        with SessionLocal() as s:
            s.add(SchemaValidationSnapshot(health_score=score,missing_tables=len(d["schema"]["missing_tables"]),missing_columns=len(d["schema"]["missing_columns"]),foreign_key_issues=len(d["foreign_keys"]),duplicate_groups=len(d["duplicates"]),required_null_groups=len(d["required_nulls"]),created_by=actor))
            s.add(AuditLog(actor=actor,username=actor,action="DATA_INTEGRITY_SNAPSHOT",entity="SchemaValidationSnapshot",details=f"score={score}")); s.commit()
        return d | {"health_score":score}

    def issues(self, limit=100):
        with SessionLocal() as s:
            return s.query(DataIntegrityIssue).order_by(DataIntegrityIssue.detected_at.desc()).limit(limit).all()

    def migrations(self, limit=50):
        with SessionLocal() as s:
            return s.query(MigrationHistory).order_by(MigrationHistory.executed_at.desc()).limit(limit).all()

    def resolve_issue(self, issue_id, actor="system"):
        with SessionLocal() as s:
            item=s.get(DataIntegrityIssue, issue_id)
            if not item: return False,"Issue پیدا نشد."
            item.status="Resolved"; item.resolved_at=datetime.utcnow(); item.resolved_by=actor
            s.add(AuditLog(actor=actor,username=actor,action="DATA_INTEGRITY_ISSUE_RESOLVED",entity="DataIntegrityIssue",details=item.details)); s.commit()
        return True,"Issue به‌عنوان Resolved علامت‌گذاری شد."
