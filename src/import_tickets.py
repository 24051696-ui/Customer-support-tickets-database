
import hashlib
import json
from pathlib import Path

import pandas as pd
from database import get_connection

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw"


# Mapping based on actual mentor-provided files
DATASETS = {
    "HRSupportData": {
        "header": 8,
        "mapping": {
            "ticket_id": "Request ID",
            "module": "Support Types",
            "category": "Category",
            "sub_category": "Subcategory",
            "subject": "Subject",
            "description": "Description",
            "resolution": "Resolution",
            "comments": "Comments",
            "priority": "Priority",
            "ams_group": "Group",
            "ticket_status": "Request Status"
        }
    },

    "Company_98014": {
        "header": 0,
        "mapping": {
            "ticket_id": "Ticket ID",
            "module": "Modules",
            "category": "Type",
            "subject": "Subject",
            "description": "Summary",
            "priority": "Priority",
            "ams_group": "Group",
            "ticket_status": "Status"
        }
    },

    "MDSap": {
        "header": 0,
        "mapping": {
            "ticket_id": "Case No.",
            "module": "Product",
            "category": "Type",
            "subject": "Case Subject",
            "comments": "Case Update",
            "priority": "Priority",
            "ticket_status": "Status"
        }
    },

    "SAP Person": {
        "header": 0,
        "mapping": {
            "ticket_id": "Ticket ID",
            "category": "Category Description",
            "description": "Ticket Description",
            "priority": "Priority",
            "ticket_status": "Status"
        }
    },

    "export_all_data": {
        "header": 0,
        "mapping": {
            "ticket_id": "Ticket ID",
            "module": "Modules",
            "category": "Ticket type",
            "subject": "Subject",
            "priority": "Priority",
            "ams_group": "Group name",
            "ticket_status": "Status"
        }
    }
}


FIELDS = [
    "ticket_id",
    "module",
    "category",
    "sub_category",
    "subject",
    "description",
    "resolution",
    "comments",
    "priority",
    "ams_group",
    "ticket_status"
]


def clean_value(value):
    if pd.isna(value):
        return None

    value = str(value).strip()

    return value if value else None


def get_config(filename):
    for prefix, config in DATASETS.items():
        if filename.startswith(prefix):
            return config

    return None


def import_tickets():

    files = sorted(DATA_DIR.iterdir())
    seen_hashes = set()
    total_inserted = 0

    print("=" * 60)
    print("REAL TICKET DATA IMPORT")
    print("=" * 60)

    with get_connection() as conn:
        with conn.cursor() as cur:

            for file in files:

                if not file.is_file():
                    continue

                if file.name.startswith("~$"):
                    continue

                config = get_config(file.name)

                if config is None:
                    continue

                file_hash = hashlib.sha256(
                    file.read_bytes()
                ).hexdigest()

                if file_hash in seen_hashes:
                    print("Duplicate file skipped:", file.name)
                    continue

                seen_hashes.add(file_hash)

                header = config["header"]
                mapping = config["mapping"]

                if file.suffix.lower() == ".xlsx":

                    workbook = pd.ExcelFile(file)
                    sheet = workbook.sheet_names[0]

                    df = pd.read_excel(
                        workbook,
                        sheet_name=sheet,
                        header=header,
                        dtype=str
                    )

                elif file.suffix.lower() == ".csv":

                    sheet = ""

                    df = pd.read_csv(
                        file,
                        dtype=str,
                        encoding="utf-8-sig"
                    )

                else:
                    continue

                df.columns = df.columns.str.strip()

                missing = set(mapping.values()) - set(df.columns)

                if missing:
                    raise ValueError(
                        f"{file.name}: Missing columns {missing}"
                    )

                inserted = 0
                skipped = 0

                for index, row in df.iterrows():

                    record = {
                        field: clean_value(
                            row.get(mapping.get(field))
                        )
                        for field in FIELDS
                    }

                    if not record["ticket_id"]:
                        skipped += 1
                        continue

                    # Store only mapped fields.
                    # Do not import requester names,
                    # email addresses or agent identities.
                    raw_data = json.dumps(
                        record,
                        ensure_ascii=False
                    )

                    cur.execute("""
                        INSERT INTO kb.raw_tickets (
                            ticket_id,
                            source_file,
                            source_sheet,
                            source_row,
                            module,
                            category,
                            sub_category,
                            subject,
                            description,
                            resolution,
                            comments,
                            priority,
                            ams_group,
                            ticket_status,
                            raw_data
                        )
                        VALUES (
                            %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s::jsonb
                        )
                        ON CONFLICT (
                            source_file,
                            source_sheet,
                            source_row
                        )
                        DO NOTHING;
                    """, (
                        record["ticket_id"],
                        file.name,
                        sheet,
                        index + header + 2,
                        record["module"],
                        record["category"],
                        record["sub_category"],
                        record["subject"],
                        record["description"],
                        record["resolution"],
                        record["comments"],
                        record["priority"],
                        record["ams_group"],
                        record["ticket_status"],
                        raw_data
                    ))

                    inserted += cur.rowcount

                total_inserted += inserted

                print("\nFile:", file.name)
                print("Records found:", len(df))
                print("New records inserted:", inserted)
                print("Missing ticket ID skipped:", skipped)

            cur.execute(
                "SELECT COUNT(*) FROM kb.raw_tickets;"
            )

            database_total = cur.fetchone()[0]

    print("\n" + "=" * 60)
    print("REAL DATA IMPORT SUCCESSFUL")
    print("New records inserted:", total_inserted)
    print("Total database records:", database_total)
    print("=" * 60)


if __name__ == "__main__":
    import_tickets()
