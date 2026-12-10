
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"

if not ENV_FILE.is_file():
    raise FileNotFoundError(
        f".env file not found at: {ENV_FILE}"
    )

load_dotenv(ENV_FILE, override=True)


def get_connection():

    settings = {
        "host": os.getenv("DB_HOST"),
        "port": os.getenv("DB_PORT"),
        "dbname": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD")
    }

    missing = [
        key for key, value in settings.items()
        if not value
    ]

    if missing:
        raise ValueError(
            f"Missing database settings: {missing}"
        )

    conn = psycopg.connect(**settings)

    try:
        register_vector(conn)
    except Exception:
        conn.close()
        raise

    return conn


def test_connection():

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("SELECT current_database();")
            database = cur.fetchone()[0]

            cur.execute("""
                SELECT extversion
                FROM pg_extension
                WHERE extname = 'vector';
            """)

            version = cur.fetchone()[0]

    print("=" * 50)
    print("DATABASE CONNECTION SUCCESSFUL")
    print("=" * 50)
    print("Database:", database)
    print("PostgreSQL: Connected")
    print("pgvector version:", version)
    print("=" * 50)


if __name__ == "__main__":
    test_connection()
