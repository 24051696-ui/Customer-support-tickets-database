import csv
from pathlib import Path
from collections import Counter
from database import get_connection

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "exclusions" / "master_exclusion_list.csv"

with CSV_PATH.open(encoding="utf-8-sig", newline="") as f:
    records = list(csv.DictReader(f))

counts = Counter()
seen = set()
issues = []

with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")

        for row in records:
            key = (
                row["source_ticket_id"].strip(),
                row["source_file"].strip(),
                row["source_sheet"].strip(),
                int(row["source_row"])
            )

            if key in seen:
                counts["duplicate_csv"] += 1
                continue

            seen.add(key)

            cur.execute("""
                SELECT raw_id, is_test_ticket
                FROM kb.raw_tickets
                WHERE ticket_id = %s
                  AND source_file = %s
                  AND source_sheet = %s
                  AND source_row = %s
            """, key)

            matches = cur.fetchall()

            if len(matches) == 0:
                counts["unmatched"] += 1
                issues.append(("UNMATCHED", key))

            elif len(matches) > 1:
                counts["ambiguous"] += 1
                issues.append(("AMBIGUOUS", key))

            else:
                counts["matched"] += 1

                if matches[0][1]:
                    counts["already_reserved"] += 1
                else:
                    counts["additional"] += 1

                    if key[1] == "HRSupportData.xlsx":
                        counts["additional_hr"] += 1
                    else:
                        counts["additional_other"] += 1

    conn.rollback()

print("=" * 55)
print("MASTER EXCLUSION VALIDATION")
print("=" * 55)

print("CSV records:", len(records))
print("Unique records:", len(seen))
print("Matched:", counts["matched"])
print("Already reserved:", counts["already_reserved"])
print("Additional exclusions:", counts["additional"])
print("Additional HR:", counts["additional_hr"])
print("Additional non-HR:", counts["additional_other"])
print("Unmatched:", counts["unmatched"])
print("Ambiguous:", counts["ambiguous"])
print("Duplicate CSV records:", counts["duplicate_csv"])

for issue in issues:
    print(issue)

passed = (
    len(records) == 241
    and counts["matched"] == 241
    and counts["unmatched"] == 0
    and counts["ambiguous"] == 0
    and counts["duplicate_csv"] == 0
)

print("=" * 55)
print("VALIDATION:", "PASS" if passed else "FAIL")
print("Database changes: NONE")
print("=" * 55)