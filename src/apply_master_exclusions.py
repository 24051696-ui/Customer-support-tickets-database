import csv
import argparse
from pathlib import Path
from collections import Counter
from database import get_connection

ROOT = Path(__file__).resolve().parents[1]

CSV_PATH = (
    ROOT / "data" / "exclusions"
    / "master_exclusion_list.csv"
)

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

with CSV_PATH.open(
    encoding="utf-8-sig", newline=""
) as f:
    records = list(csv.DictReader(f))

keys = [
    (
        row["source_ticket_id"].strip(),
        row["source_file"].strip(),
        row["source_sheet"].strip(),
        int(row["source_row"])
    )
    for row in records
]

if len(keys) != 241 or len(set(keys)) != 241:
    raise ValueError(
        "Expected exactly 241 unique exclusion records."
    )

counts = Counter()
matched_ids = []
new_ids = []

print("=" * 60)
print("MASTER EXCLUSION INTEGRATION")
print("Mode:", "APPLY" if args.apply else "PREVIEW")
print("=" * 60)

with get_connection() as conn:
    try:
        with conn.cursor() as cur:

            # Prevent concurrent writes during reconciliation
            cur.execute("""
                LOCK TABLE kb.raw_tickets
                IN SHARE ROW EXCLUSIVE MODE
            """)

            cur.execute("""
                SELECT raw_id
                FROM kb.raw_tickets
                WHERE is_test_ticket = TRUE
            """)

            existing_ids = {
                row[0] for row in cur.fetchall()
            }

            # Validate every source reference
            for key in keys:
                cur.execute("""
                    SELECT raw_id, is_test_ticket
                    FROM kb.raw_tickets
                    WHERE ticket_id = %s
                      AND source_file = %s
                      AND source_sheet = %s
                      AND source_row = %s
                """, key)

                matches = cur.fetchall()

                if len(matches) != 1:
                    raise ValueError(
                        f"Invalid source match: {key}"
                    )

                raw_id, reserved = matches[0]
                matched_ids.append(raw_id)

                if reserved:
                    counts["already_reserved"] += 1
                else:
                    new_ids.append(raw_id)

                    if key[1] == "HRSupportData.xlsx":
                        counts["additional_hr"] += 1
                    else:
                        counts["additional_other"] += 1

            if len(set(matched_ids)) != 241:
                raise ValueError(
                    "Multiple references matched the same record."
                )

            if not existing_ids.issubset(set(matched_ids)):
                raise ValueError(
                    "Existing exclusions outside master list."
                )

            if len(new_ids) not in (0, 49):
                raise ValueError(
                    "Unexpected additional exclusion count."
                )

            if len(new_ids) == 49:
                if (
                    counts["additional_hr"] != 47
                    or counts["additional_other"] != 2
                ):
                    raise ValueError(
                        "Unexpected exclusion distribution."
                    )

            # Update exclusion flags only
            cur.execute("""
                UPDATE kb.raw_tickets
                SET is_test_ticket = TRUE
                WHERE raw_id = ANY(%s)
                  AND is_test_ticket IS NOT TRUE
            """, (matched_ids,))

            updated = cur.rowcount

            if updated != len(new_ids):
                raise ValueError("Update count mismatch.")

            # Validate total reserved records
            cur.execute("""
                SELECT COUNT(*)
                FROM kb.raw_tickets
                WHERE is_test_ticket = TRUE
            """)

            total_reserved = cur.fetchone()[0]

            if total_reserved != 241:
                raise ValueError(
                    "Final exclusion count is not 241."
                )

            # Check excluded article sources
            cur.execute("""
                SELECT COUNT(DISTINCT s.article_id)
                FROM kb.article_sources s
                JOIN kb.raw_tickets r
                    ON s.raw_id = r.raw_id
                WHERE r.is_test_ticket = TRUE
            """)

            affected_articles = cur.fetchone()[0]

            # Check retrieval leakage
            cur.execute("""
                SELECT COUNT(DISTINCT a.article_id)
                FROM kb.active_articles a
                JOIN kb.article_sources s
                    ON a.article_id = s.article_id
                JOIN kb.raw_tickets r
                    ON s.raw_id = r.raw_id
                WHERE r.is_test_ticket = TRUE
            """)

            leakage = cur.fetchone()[0]

            if leakage != 0:
                raise ValueError(
                    "Excluded articles detected in retrieval."
                )

            # Confirm article count
            cur.execute("""
                SELECT COUNT(*)
                FROM kb.knowledge_articles
            """)

            total_articles = cur.fetchone()[0]

            if total_articles != 716:
                raise ValueError(
                    "Unexpected knowledge article count."
                )

            print("Master records:", len(keys))
            print("Matched records:", len(matched_ids))
            print("Already reserved:",
                  counts["already_reserved"])
            print("Additional HR:",
                  counts["additional_hr"])
            print("Additional non-HR:",
                  counts["additional_other"])
            print("Newly reserved:", updated)
            print("Total reserved:", total_reserved)
            print("Affected KB articles:", affected_articles)
            print("Total KB articles:", total_articles)
            print("Retrieval leakage:", leakage)
            print("VALIDATION: PASS")

        if args.apply:
            conn.commit()
            print("DATABASE CHANGES: COMMITTED")
        else:
            conn.rollback()
            print("DATABASE CHANGES: ROLLED BACK")
            print("Preview completed successfully.")

    except Exception:
        conn.rollback()
        print("VALIDATION: FAIL")
        print("DATABASE CHANGES: ROLLED BACK")
        raise

print("=" * 60)