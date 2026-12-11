
import argparse
from pathlib import Path

import pandas as pd
from database import get_connection

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

ROOT = Path(__file__).resolve().parents[1]
folder = ROOT / "data" / "exclusions"

new = pd.read_csv(
    folder / "Week1_53_Holdout_IDs.csv",
    dtype=str
).fillna("")

old = pd.read_csv(
    folder / "Week1_Final_Holdout_IDs.csv",
    dtype=str
).fillna("")

assert len(new) == 53
assert new["source_ticket_id"].nunique() == 53
assert len(old) == 160
assert old["Request ID"].nunique() == 160

conn = get_connection()

try:
    with conn.cursor() as cur:

        def match_ticket(ticket_id, sheet, row):
            cur.execute("""
                SELECT raw_id
                FROM kb.raw_tickets
                WHERE ticket_id = %s
                  AND source_file = 'HRSupportData.xlsx'
                  AND source_sheet = %s
                  AND source_row = %s
                FOR UPDATE
            """, (ticket_id.strip(), sheet, int(row)))

            records = cur.fetchall()

            if len(records) != 1:
                raise ValueError(
                    "Missing or ambiguous source match"
                )

            return records[0][0]

        old_ids = set()
        new_ids = set()

        for _, row in old.iterrows():
            assert row["Source file"] == "HRSupportData(4).xlsx"
            old_ids.add(match_ticket(
                row["Request ID"],
                row["Source sheet"],
                row["Source row"]
            ))

        for _, row in new.iterrows():
            assert row["source_file"] == "HRSupportData.xlsx"
            new_ids.add(match_ticket(
                row["source_ticket_id"],
                row["source_sheet"],
                row["source_row"]
            ))

        combined = old_ids | new_ids

        assert len(old_ids) == 160
        assert len(new_ids) == 53
        assert len(combined) == 192

        cur.execute("""
            SELECT raw_id
            FROM kb.raw_tickets
            WHERE is_test_ticket IS TRUE
        """)

        previous = {r[0] for r in cur.fetchall()}

        # Never release an existing exclusion.
        target = previous | combined

        cur.execute("""
            UPDATE kb.raw_tickets
            SET is_test_ticket = TRUE
            WHERE raw_id = ANY(%s)
        """, (list(target),))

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

        assert total == len(target)
        assert leakage == 0

        print("=" * 55)
        print("53-TICKET HOLDOUT VALIDATION")
        print("=" * 55)
        print("New evaluation tickets:", len(new_ids))
        print("Previous list:", len(old_ids))
        print("Overlap:", len(old_ids & new_ids))
        print("Previously reserved:", len(previous))
        print("Newly reserved:", len(target - previous))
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
