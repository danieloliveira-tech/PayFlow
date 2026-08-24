import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
FOLDER = PROJECT_ROOT / "data" / "incoming"

SOURCE_FIELDS = (
    "transaction_id",
    "transaction_at",
    "transaction_amount",
    "transaction_status",
    "customer_id",
    "customer_name",
    "customer_email",
    "customer_city",
    "customer_state",
    "customer_region",
    "customer_status",
    "merchant_id",
    "merchant_name",
    "merchant_category",
    "merchant_city",
    "merchant_state",
    "merchant_region",
    "merchant_status",
    "payment_method_id",
    "payment_method_name",
    "payment_method_type",
    "payment_method_brand",
)
EXPECTED_FIELDS = set(SOURCE_FIELDS)

INSERT_RAW_QUERY = """
    INSERT INTO bronze.transactions_raw (
        transaction_id, transaction_at, transaction_amount, transaction_status,
        customer_id, customer_name, customer_email, customer_city, customer_state,
        customer_region, customer_status, merchant_id, merchant_name,
        merchant_category, merchant_city, merchant_state, merchant_region,
        merchant_status, payment_method_id, payment_method_name,
        payment_method_type, payment_method_brand, source_file
    )
    VALUES (
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
    );
"""

load_dotenv(PROJECT_ROOT / ".env")


def get_connection():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "payflow"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )


def load_processed_files():
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT file_name FROM pipeline.processed_files;")
            return {row[0] for row in cursor.fetchall()}


def extract_raw_row(record, file_name, line_number):
    record_fields = set(record.keys())
    if record_fields != EXPECTED_FIELDS:
        missing = sorted(EXPECTED_FIELDS - record_fields)
        extra = sorted(record_fields - EXPECTED_FIELDS)
        raise ValueError(
            f"Schema inválido em {file_name} (linha {line_number}): "
            f"ausentes={missing}, extras={extra}"
        )

    return [record[field] for field in SOURCE_FIELDS] + [file_name]


def main():
    processed_files = load_processed_files()
    processed_count = 0
    non_processed_count = 0
    global_row_count = 0

    for file_jsonl in sorted(FOLDER.glob("*.jsonl")):
        file_name = file_jsonl.name
        if file_name in processed_files:
            non_processed_count += 1
            continue

        rows_batch = []
        with file_jsonl.open("r", encoding="utf-8") as file:
            for line_number, raw_line in enumerate(file, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                record = json.loads(line)
                rows_batch.append(extract_raw_row(record, file_name, line_number))

        with get_connection() as conn:
            with conn.cursor() as cursor:
                if rows_batch:
                    cursor.executemany(INSERT_RAW_QUERY, rows_batch)
                cursor.execute(
                    "INSERT INTO pipeline.processed_files (file_name, row_count) VALUES (%s, %s);",
                    (file_name, len(rows_batch)),
                )

        processed_files.add(file_name)
        processed_count += 1
        global_row_count += len(rows_batch)

    print(f"Total files processed: {processed_count}")
    print(f"Total files not processed: {non_processed_count}")
    print(f"Total lines processed: {global_row_count}")


if __name__ == "__main__":
    main()