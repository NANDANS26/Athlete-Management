import psycopg2
from backend.app.database.base import Base
import backend.app.database.models  # load all models

def inspect():
    conn = psycopg2.connect("postgresql://postgres:postgres@localhost:5432/athlete_mgmt")
    cur = conn.cursor()
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;")
    db_tables = [r[0] for r in cur.fetchall()]
    conn.close()

    model_tables = sorted(list(Base.metadata.tables.keys()))

    print(f"PostgreSQL 'athlete_mgmt' public tables count: {len(db_tables)}")
    print(f"SQLAlchemy Base.metadata tables count: {len(model_tables)}")
    
    missing_in_db = set(model_tables) - set(db_tables)
    extra_in_db = set(db_tables) - set(model_tables)
    
    print(f"Tables in metadata but missing in DB: {missing_in_db}")
    print(f"Tables in DB but not in metadata: {extra_in_db}")
    print("\n--- All DB Tables ---")
    for t in db_tables:
        print(f"  {t}")

if __name__ == "__main__":
    inspect()
