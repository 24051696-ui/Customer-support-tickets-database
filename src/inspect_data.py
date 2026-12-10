
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw"


def inspect_dataframe(df):
    print("Total records:", len(df))
    print("Total columns:", len(df.columns))

    print("\nColumn names:")
    for column in df.columns:
        print(" -", column)

    print("\nMissing values:")
    print(df.isnull().sum().to_string())

    print("\nDuplicate rows:", df.duplicated().sum())


def inspect_files():
    files = sorted(
        file for file in DATA_DIR.iterdir()
        if file.suffix.lower() in [".xlsx", ".csv"]
        and not file.name.startswith("~$")
    )

    if not files:
        print("No datasets found in data/raw")
        return

    print("=" * 60)
    print("REAL DATASET INSPECTION")
    print("=" * 60)
    print("Files found:", len(files))

    for file in files:
        print("\n" + "=" * 60)
        print("FILE:", file.name)
        print("=" * 60)

        try:
            if file.suffix.lower() == ".xlsx":
                workbook = pd.ExcelFile(file)

                for sheet in workbook.sheet_names:
                    print("\nSHEET:", sheet)
                    df = pd.read_excel(workbook, sheet_name=sheet)
                    inspect_dataframe(df)

            elif file.suffix.lower() == ".csv":
                df = pd.read_csv(
                    file,
                    encoding="utf-8-sig",
                    low_memory=False
                )
                inspect_dataframe(df)

        except Exception as error:
            print("ERROR:", error)

    print("\n" + "=" * 60)
    print("DATASET INSPECTION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    inspect_files()
