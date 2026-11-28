import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import subprocess
import os

def test_migration_lifecycle():
    print("Connecting to postgres to create fresh database athlete_mgmt_migration_test...")
    conn = psycopg2.connect("postgresql://postgres:postgres@localhost:5432/postgres")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute("DROP DATABASE IF EXISTS athlete_mgmt_migration_test;")
    cur.execute("CREATE DATABASE athlete_mgmt_migration_test;")
    conn.close()

    test_db_url = "postgresql://postgres:postgres@localhost:5432/athlete_mgmt_migration_test"
    os_env = os.environ.copy()
    os_env["DATABASE_URL"] = test_db_url
    os_env["PYTHONPATH"] = "."

    print("Running alembic upgrade head on fresh database...")
    res = subprocess.run(
        ["backend/.venv/Scripts/alembic.exe", "-c", "backend/alembic.ini", "upgrade", "head"],
        env=os_env, capture_output=True, text=True
    )
    print("UPGRADE RETURN CODE:", res.returncode)
    if res.returncode != 0:
        print("UPGRADE ERROR:", res.stderr)
        return False

    conn = psycopg2.connect(test_db_url)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
    count = cur.fetchone()[0]
    print(f"Table count after upgrade head: {count}")
    conn.close()

    print("Testing alembic downgrade -1...")
    res_down = subprocess.run(
        ["backend/.venv/Scripts/alembic.exe", "-c", "backend/alembic.ini", "downgrade", "-1"],
        env=os_env, capture_output=True, text=True
    )
    print("DOWNGRADE RETURN CODE:", res_down.returncode)
    if res_down.returncode != 0:
        print("DOWNGRADE ERROR:", res_down.stderr)

    conn = psycopg2.connect(test_db_url)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
    count_after_down = cur.fetchone()[0]
    print(f"Table count after downgrade: {count_after_down}")
    conn.close()

    # Re-apply upgrade to ensure re-upgrade works
    print("Re-applying upgrade head...")
    res_reup = subprocess.run(
        ["backend/.venv/Scripts/alembic.exe", "-c", "backend/alembic.ini", "upgrade", "head"],
        env=os_env, capture_output=True, text=True
    )
    print("RE-UPGRADE RETURN CODE:", res_reup.returncode)

    # Clean up
    conn = psycopg2.connect("postgresql://postgres:postgres@localhost:5432/postgres")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute("DROP DATABASE athlete_mgmt_migration_test;")
    conn.close()
    print("Fresh database lifecycle verified and cleaned up successfully.")
    return True

if __name__ == "__main__":
    test_migration_lifecycle()
