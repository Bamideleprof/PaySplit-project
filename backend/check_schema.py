from sqlalchemy import create_engine, inspect
from app.core.config import settings
from app.db.base import Base
import app.models  # noqa: F401

insp = inspect(create_engine(settings.database_url))
bad = 0
for t in Base.metadata.sorted_tables:
    if not insp.has_table(t.name):
        print(f"MISSING TABLE {t.name}"); bad += 1; continue
    db = {c["name"] for c in insp.get_columns(t.name)}
    model = {c.name for c in t.columns}
    for c in model - db: print(f"{t.name}: model has '{c}', database does not"); bad += 1
    for c in db - model: print(f"{t.name}: database has '{c}', model does not"); bad += 1
    if "amount" in db: print(f"{t.name}: still has a column named 'amount'"); bad += 1
print("OK, database matches models" if not bad else f"{bad} problem(s)")