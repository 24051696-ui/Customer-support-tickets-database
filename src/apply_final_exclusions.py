
import argparse
from pathlib import Path

import pandas as pd
from database import get_connection

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

ROOT = Path(__file__).resolve().parents[1]

csv_path = (
    ROOT / "data" / "exclusions"
    / "Week1_Final_Holdout_IDs.csv"
)

df = pd.read_csv(csv_path, dtype=str).fillna("")

assert len(df) == 160, "Unexpected record count"
assert df["Request ID"].nunique() == 160
assert df["Source row"].nunique() == 160
assert set(df["Source file"]) == {
    "HRSupportData(4).xlsx"
}
assert set(df["Source sheet"]) == {
    "ManageEngine Report Company_156"
}

selected = df["Reason"].str.contains(
    "Selected evaluation ticket", regex=False
).sum()

assert selected == 61

conn = get_connection()

try:
    with conn.cursor() as cur:

        matched = []

        for _, row in df.iterrows():

            cur.execute("""
                SELECT raw_id
                FROM kb.raw_tickets
                WHERE ticket_id = %s
                  AND source_file = %s
                  AND source_sheet = %s
                  AND source_row = %s
                FOR UPDATE
            """, (
                row["Request ID"].strip(),
                "HRSupportData.xlsx",
                row["Source sheet"],
                int(row["Source row"])
            ))

            records = cur.fetchall()

            if len(records) != 1:
                raise ValueError(
                    "Missing or ambiguous source match"
                )

            matched.append(records[0][0])

        assert len(set(matched)) == 160

        cur.execute("""
            SELECT raw_id
            FROM kb.raw_tickets
            WHERE is_test_ticket IS TRUE
        """)

        previous = {r[0] for r in cur.fetchall()}

        if not previous.issubset(set(matched)):
            raise ValueError(
                "Existing exclusions missing from new list"
            )

        new_count = len(set(matched) - previous)

        cur.execute("""
            UPDATE kb.raw_tickets
            SET is_test_ticket = TRUE
            WHERE raw_id = ANY(%s)
        """, (matched,))

        cur.execute("""
            SELECT COUNT(*)
            FROM kb.raw_tickets
            WHERE is_test_ticket IS TRUE
        """)

        total = cur.fetchone()[0]

        cur.execute("""
            SELECT COUNT(DISTINCT s.article_id)
            FROM kb.article_sources s
            JOIN kb.raw_tickets r
                ON s.raw_id = r.raw_id
            WHERE r.is_test_ticket IS TRUE
        """)

        affected = cur.fetchone()[0]

        cur.execute("""
            SELECT COUNT(DISTINCT a.article_id)
            FROM kb.active_articles a
            JOIN kb.article_sources s
                ON a.article_id = s.article_id
            JOIN kb.raw_tickets r
                ON s.raw_id = r.raw_id
            WHERE r.is_test_ticket IS TRUE
        """)

        leakage = cur.fetchone()[0]

        assert total == 160
        assert leakage == 0

        print("=" * 50)
        print("UPDATED HOLDOUT VALIDATION")
        print("=" * 50)
        print("Evaluation tickets:", selected)
        print("Matched records:", len(matched))
        print("Previous exclusions:", len(previous))
        print("New exclusions:", new_count)
        print("Total reserved:", total)
        print("Affected articles:", affected)
        print("Active retrieval leakage:", leakage)

        if args.apply:
            conn.commit()
            print("EXCLUSIONS APPLIED SUCCESSFULLY")
        else:
            conn.rollback()
            print("PREVIEW SUCCESSFUL")
            print("No permanent changes made.")

except Exception as e:
    conn.rollback()
    print("VALIDATION FAILED:", e)
    raise

finally:
    conn.close()
