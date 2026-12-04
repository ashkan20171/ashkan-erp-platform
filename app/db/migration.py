from sqlalchemy import inspect, text
from sqlalchemy.sql.sqltypes import String, Integer, Boolean, DateTime, Text as SAText
from app.db.models import engine, Base

def _default_for(column):
    if column.nullable:
        return "NULL"
    if isinstance(column.type, Boolean):
        return "0"
    if isinstance(column.type, Integer):
        return "0"
    if isinstance(column.type, (String, SAText)):
        return "''"
    if isinstance(column.type, DateTime):
        return "CURRENT_TIMESTAMP"
    return "NULL"

def _quote(value):
    return "'" + str(value).replace("'", "''") + "'"

def migrate_existing_schema():
    """
    Reconcile legacy SQLite databases with the current ORM schema.

    This is intentionally additive: existing tables/data are preserved.
    Missing columns are added with safe defaults, and legacy NULL values in
    required non-PK columns are healed before application seeding.
    """
    Base.metadata.create_all(engine)
    inspector = inspect(engine)

    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            existing_columns = {
                c["name"]: c for c in inspector.get_columns(table.name)
            }

            for column in table.columns:
                if column.name in existing_columns:
                    continue

                type_sql = column.type.compile(dialect=engine.dialect)
                default_sql = _default_for(column)
                nullable_sql = "" if column.nullable else " NOT NULL"

                conn.execute(text(
                    f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" '
                    f'{type_sql}{nullable_sql} DEFAULT {default_sql}'
                ))

            # Heal rows that may contain NULL in required non-primary-key
            # columns from older versions of the application.
            for column in table.columns:
                if column.primary_key or column.nullable:
                    continue

                default_sql = _default_for(column)
                if default_sql in ("NULL", "CURRENT_TIMESTAMP"):
                    continue

                conn.execute(text(
                    f'UPDATE "{table.name}" '
                    f'SET "{column.name}" = {default_sql} '
                    f'WHERE "{column.name}" IS NULL'
                ))

        # Idempotency for automatically generated accounting entries.
        if "finance_journal_entries" in inspector.get_table_names():
            cols = {c["name"] for c in inspect(engine).get_columns("finance_journal_entries")}
            if "source_type" in cols and "source_id" in cols:
                conn.execute(text(
                    'CREATE UNIQUE INDEX IF NOT EXISTS "ux_journal_source" '
                    'ON "finance_journal_entries" ("source_type", "source_id")'
                ))

        # Audit-log compatibility: older schemas used both actor and username.
        # Backfill username from actor before login/registration can write new logs.
        if "audit_logs" in inspector.get_table_names():
            cols = {c["name"] for c in inspect(engine).get_columns("audit_logs")}
            if "username" in cols and "actor" in cols:
                conn.execute(text(
                    "UPDATE \"audit_logs\" SET \"username\" = COALESCE(NULLIF(\"actor\", ''), 'system') "
                    "WHERE \"username\" IS NULL OR \"username\" = ''"
                ))
