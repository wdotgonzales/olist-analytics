"""
Olist Marketplace Raw CSV Loader (`db/load.py`)

Performs a full, idempotent reload of all 9 raw Olist CSV files from `./data/`
into Postgres (`raw.*`) inside a single atomic transaction:
  1. Truncates all 9 `raw.*` tables at the start of the transaction.
  2. Reads each CSV header (using `utf-8-sig` to strip any UTF-8 BOM) to build
     an explicit column list for `COPY <table> (<cols>) FROM STDIN WITH (FORMAT csv, HEADER true)`.
  3. Verifies CSV vs. DB row counts inside the transaction and raises
     `RuntimeError` on any mismatch, rolling back the entire reload.

Prerequisites:
  1. Postgres container running on localhost:5433 (via docker-compose.yml).
  2. `.env` in repo root containing POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD,
     and optionally POSTGRES_PORT (defaults to 5433).
  3. Virtual environment active with `psycopg[binary]` and `python-dotenv` installed.

Usage (from repo root in Git Bash):
  source .venv/Scripts/activate
  python db/load.py
"""

from __future__ import annotations

import csv
import os
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

TABLE_FILES: dict[str, str] = {
    "raw.product_category_name_translation": "product_category_name_translation.csv",
    "raw.customers": "olist_customers_dataset.csv",
    "raw.sellers": "olist_sellers_dataset.csv",
    "raw.geolocation": "olist_geolocation_dataset.csv",
    "raw.products": "olist_products_dataset.csv",
    "raw.orders": "olist_orders_dataset.csv",
    "raw.order_items": "olist_order_items_dataset.csv",
    "raw.order_payments": "olist_order_payments_dataset.csv",
    "raw.order_reviews": "olist_order_reviews_dataset.csv",
}


def get_conninfo() -> str:
    load_dotenv(BASE_DIR / ".env")
    return (
        f"host=localhost port={os.getenv('POSTGRES_PORT', '5433')} "
        f"dbname={os.getenv('POSTGRES_DB')} "
        f"user={os.getenv('POSTGRES_USER')} "
        f"password={os.getenv('POSTGRES_PASSWORD')}"
    )


def read_csv_columns_and_count(csv_path: Path) -> tuple[list[str], int]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            raise ValueError(f"CSV file is empty or missing a header: {csv_path}")
        columns = [col.strip() for col in header]
        if any(not col for col in columns):
            raise ValueError(f"CSV header contains an empty column name: {csv_path}")
        row_count = sum(1 for _ in reader)
        return columns, row_count


def quote_ident(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def load_all() -> dict[str, tuple[int, int, float]]:
    results: dict[str, tuple[int, int, float]] = {}

    with psycopg.connect(get_conninfo()) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                tables_sql = ", ".join(TABLE_FILES.keys())
                cur.execute(f"TRUNCATE TABLE {tables_sql};")

                for table, filename in TABLE_FILES.items():
                    csv_path = DATA_DIR / filename
                    if not csv_path.exists():
                        raise FileNotFoundError(f"Missing CSV file: {csv_path}")

                    columns, expected = read_csv_columns_and_count(csv_path)
                    cols_sql = ", ".join(quote_ident(col) for col in columns)

                    start = time.perf_counter()
                    sql = (
                        f"COPY {table} ({cols_sql}) "
                        f"FROM STDIN WITH (FORMAT csv, HEADER true)"
                    )
                    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                        with cur.copy(sql) as copy:
                            while chunk := f.read(1024 * 1024):
                                copy.write(chunk)

                    cur.execute(f"SELECT count(*) FROM {table};")
                    actual = cur.fetchone()[0]
                    elapsed = time.perf_counter() - start
                    results[table] = (expected, actual, elapsed)

                mismatches = [
                    f"{table}: expected {expected}, got {actual}"
                    for table, (expected, actual, _) in results.items()
                    if expected != actual
                ]
                if mismatches:
                    raise RuntimeError(
                        "Row count mismatch detected; rolling back load:\n  "
                        + "\n  ".join(mismatches)
                    )

    return results


def main() -> None:
    results = load_all()

    print(f"{'Table':42} {'CSV':>10} {'DB':>10} {'Sec':>7}")
    print("-" * 73)
    for table, (expected, actual, elapsed) in results.items():
        print(f"{table:42} {expected:10d} {actual:10d} {elapsed:7.2f}")


if __name__ == "__main__":
    main()