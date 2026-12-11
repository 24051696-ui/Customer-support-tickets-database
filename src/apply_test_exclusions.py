
import argparse
import hashlib
from pathlib import Path

import pandas as pd

from database import get_connection


ROOT = Path(__file__).resolve().parents[1]

EXCLUSION_FILE = (
    ROOT / "data" / "exclusions"
    / "provisional_exclusion_ids.csv"
)

HELDOUT_FILE = (
    ROOT / "data" / "exclusions"
    / "provisional_heldout_ticket_ids.csv"
)


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    print("=" * 60)
    print("PROVISIONAL TEST TICKET EXCLUSION")
    print("=" * 60)

    exclusions = pd.read_csv(
        EXCLUSION_FILE, dtype=str
    )

    heldout = pd.read_csv(
        HELDOUT_FILE, dtype=str
    )

    required = [
        "source_ticket_id",
        "source_file",
        "source_sheet",
        "source_row",
        "dataset_sha256",
    ]

    for df in [exclusions, heldout]:
        if not set(required).issubset(df.columns):
            raise ValueError("Required columns missing.")

        if df[required].isna().any().any():
            raise ValueError("Missing source identifiers.")

    if len(exclusions) != 102 or len(heldout) != 100:
        raise ValueError("Unexpected record counts.")

    exclusion_keys = set(
        exclusions[required].itertuples(
            index=False, name=None
        )
    )

    heldout_keys = set(
        heldout[required].itertuples(
            index=False, name=None
        )
    )

    if len(exclusion_keys) != 102:
        raise ValueError("Duplicate exclusion records.")

    if len(heldout_keys) != 100:
        raise ValueError("Duplicate held-out records.")

    if not heldout_keys.issubset(exclusion_keys):
        raise ValueError("Held-out coverage incomplete.")

    print("[PASS] CSV validation")
    print("Held-out candidates:", len(heldout))
    print("Exclusion records:", len(exclusions))

    fingerprints = exclusions[
        "dataset_sha256"
    ].unique()

    if len(fingerprints) != 1:
        raise ValueError("Inconsistent dataset fingerprints.")

    matching_files = []

    for path in (ROOT / "data" / "raw").glob(
        "HRSupportData*.xlsx"
    ):
        actual_hash = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if actual_hash == fingerprints[0]:
            matching_files.append(path)

    if len(matching_files) != 1:
        raise ValueError(
            "Expected exactly one matching HR dataset."
        )

    dataset = matching_files[0]

    print("[PASS] Dataset fingerprint verified")
    print("Local dataset:", dataset.name)

    with get_connection() as conn:
        with conn.cursor() as cur:

            raw_ids = []
            unmatched = []
            ambiguous = []

            for row in exclusions.itertuples(index=False):

                cur.execute(
                    """
                    SELECT raw_id, source_row
                    FROM kb.raw_tickets
                    WHERE source_file = %s
                      AND source_sheet = %s
                      AND ticket_id = %s
                    FOR UPDATE
                    """,
                    (
                        dataset.name,
                        row.source_sheet,
                        row.source_ticket_id,
                    ),
                )

                matches = cur.fetchall()

                if len(matches) == 0:
                    unmatched.append(row.source_ticket_id)

                elif len(matches) > 1:
                    ambiguous.append(row.source_ticket_id)

                else:
                    raw_id, db_row = matches[0]

                    if db_row != int(row.source_row):
                        unmatched.append(row.source_ticket_id)
                    else:
                        raw_ids.append(raw_id)

            print("\nDATABASE MATCHING")
            print("-" * 60)
            print("Matched records:", len(raw_ids))
            print("Unmatched records:", len(unmatched))
            print("Ambiguous records:", len(ambiguous))

            if (
                len(raw_ids) != 102
                or len(set(raw_ids)) != 102
                or unmatched
                or ambiguous
            ):
                raise RuntimeError(
                    "Matching incomplete. No changes applied."
                )

            cur.execute(
                """
                SELECT COUNT(*)
                FROM kb.raw_tickets
                WHERE raw_id = ANY(%s)
                  AND is_test_ticket IS TRUE
                """,
                (raw_ids,),
            )

            already_excluded = cur.fetchone()[0]

            cur.execute(
                """
                UPDATE kb.raw_tickets
                SET is_test_ticket = TRUE
                WHERE raw_id = ANY(%s)
                  AND is_test_ticket IS DISTINCT FROM TRUE
                """,
                (raw_ids,),
            )

            newly_excluded = cur.rowcount

            cur.execute(
                """
                SELECT COUNT(DISTINCT a.article_id)
                FROM kb.knowledge_articles a
                JOIN kb.article_sources s
                  ON a.article_id = s.article_id
                WHERE s.raw_id = ANY(%s)
                """,
                (raw_ids,),
            )

            affected_articles = cur.fetchone()[0]

            cur.execute(
                """
                SELECT COUNT(DISTINCT a.article_id)
                FROM kb.active_articles a
                JOIN kb.article_sources s
                  ON a.article_id = s.article_id
                JOIN kb.raw_tickets r
                  ON r.raw_id = s.raw_id
                WHERE r.is_test_ticket IS TRUE
                """
            )

            retrieval_leakage = cur.fetchone()[0]

            cur.execute(
                """
                SELECT COUNT(*)
                FROM kb.raw_tickets
                WHERE raw_id = ANY(%s)
                  AND is_test_ticket IS TRUE
                """,
                (raw_ids,),
            )

            total_excluded = cur.fetchone()[0]

            print("\nEXCLUSION VALIDATION")
            print("-" * 60)
            print("Previously excluded:", already_excluded)
            print("Newly excluded:", newly_excluded)
            print("Total reserved records:", total_excluded)
            print("Affected KB articles:", affected_articles)
            print("Retrieval leakage:", retrieval_leakage)

            if total_excluded != 102:
                raise RuntimeError("Exclusion count mismatch.")

            if retrieval_leakage != 0:
                raise RuntimeError("Retrieval leakage detected.")

            if args.apply:
                conn.commit()
                print("\nEXCLUSIONS APPLIED SUCCESSFULLY")
            else:
                conn.rollback()
                print("\nPREVIEW SUCCESSFUL")
                print("No permanent database changes made.")

    print("=" * 60)


if __name__ == "__main__":
    main()
