from sqlalchemy import inspect
from app.db.models import engine

def schema_report():
    inspector = inspect(engine)
    return {
        table: [c["name"] for c in inspector.get_columns(table)]
        for table in inspector.get_table_names()
    }
