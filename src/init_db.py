
from pathlib import Path
from database import get_connection

PROJECT_ROOT = Path(__file__).resolve().parents[1]

SCHEMA_FILE = PROJECT_ROOT / "sql" / "schema.sql"


def initialize_database():

    sql = SCHEMA_FILE.read_text(encoding="utf-8")

    with get_connection() as conn:

        with conn.cursor() as cur:

            cur.execute(sql)

            cur.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'kb'
                AND table_type = 'BASE TABLE'
                ORDER BY table_name;
            """)

            tables = cur.fetchall()

    print("=" * 50)
    print("KNOWLEDGE BASE SCHEMA CREATED")
    print("=" * 50)

    for table in tables:
        print("Table:", table[0])

    print("Total tables:", len(tables))
    print("=" * 50)


if __name__ == "__main__":
    initialize_database()
