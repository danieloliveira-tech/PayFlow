import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

try:
    from validator import validate_and_normalize_row
except ImportError:
    from transformation.validator import validate_and_normalize_row


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
SILVER_SQL_PATH = PROJECT_ROOT / "sql" / "05_CTE_insert_silver_tables.sql"

STAGING_FIELDS = (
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
    "is_valid_payment_type",
    "source_file",
    "ingested_at",
    "rejection_reason",
)

CREATE_STAGING_SQL = """
    CREATE TEMP TABLE current_silver_batch (
        transaction_id          BIGINT,
        transaction_at          TIMESTAMPTZ(0),
        transaction_amount      NUMERIC(15, 2),
        transaction_status      VARCHAR(15),
        customer_id             BIGINT,
        customer_name           VARCHAR(100),
        customer_email          VARCHAR(150),
        customer_city           VARCHAR(50),
        customer_state          VARCHAR(50),
        customer_region         VARCHAR(30),
        customer_status         VARCHAR(30),
        merchant_id             BIGINT,
        merchant_name           VARCHAR(100),
        merchant_category       VARCHAR(100),
        merchant_city           VARCHAR(50),
        merchant_state          VARCHAR(50),
        merchant_region         VARCHAR(30),
        merchant_status         VARCHAR(30),
        payment_method_id       BIGINT,
        payment_method_name     VARCHAR(30),
        payment_method_type     VARCHAR(15),
        payment_method_brand    VARCHAR(30),
        is_valid_payment_type   BOOLEAN,
        source_file             VARCHAR(100),
        ingested_at             TIMESTAMPTZ(0),
        rejection_reason        VARCHAR(100)
    ) ON COMMIT DROP;
"""

INSERT_STAGING_SQL = """
    INSERT INTO current_silver_batch (
        transaction_id, transaction_at, transaction_amount, transaction_status,
        customer_id, customer_name, customer_email, customer_city,
        customer_state, customer_region, customer_status, merchant_id,
        merchant_name, merchant_category, merchant_city, merchant_state,
        merchant_region, merchant_status, payment_method_id, payment_method_name,
        payment_method_type, payment_method_brand, is_valid_payment_type, source_file,
        ingested_at, rejection_reason
    )
    VALUES (
        %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s
    );
"""

INSERT_REJECTED_SQL = """
    INSERT INTO silver.rejected_transactions (
        transaction_id, ingested_at, source_file, rejection_reason
    )
    VALUES (%s, %s, %s, %s);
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


def load_state_region_map(cursor):
    cursor.execute("SELECT state_, region FROM silver.state_region;")
    return {state: region for state, region in cursor.fetchall()}


def load_pending_files(cursor):
    cursor.execute("SELECT DISTINCT source_file FROM bronze.transactions_raw WHERE source_file IS NOT NULL;")
    bronze_files = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT file_name FROM pipeline.silver_processed_files;")
    processed_files = {row[0] for row in cursor.fetchall()}

    return sorted(bronze_files - processed_files)


def main():
    if not SILVER_SQL_PATH.exists():
        raise FileNotFoundError(f"SQL da Silver não encontrado: {SILVER_SQL_PATH}")

    silver_merge_sql = SILVER_SQL_PATH.read_text(encoding="utf-8")

    with get_connection() as conn:
        with conn.cursor() as cursor:
            pending_files = load_pending_files(cursor)
            if not pending_files:
                print("Silver: nenhum arquivo novo da Bronze para processar.")
                return

            state_to_region = load_state_region_map(cursor)

            cursor.execute(
                """
                SELECT
                    transaction_id, transaction_at, transaction_amount, transaction_status,
                    customer_id, customer_name, customer_email, customer_city,
                    customer_state, customer_region, customer_status, merchant_id,
                    merchant_name, merchant_category, merchant_city, merchant_state,
                    merchant_region, merchant_status, payment_method_id, payment_method_name,
                    payment_method_type, payment_method_brand, source_file, ingested_at
                FROM bronze.transactions_raw
                WHERE source_file = ANY(%s);
                """,
                (pending_files,),
            )
            columns = [desc.name for desc in cursor.description]
            raw_rows = cursor.fetchall()

            staging_batch = []
            rejected_batch = []

            for row in raw_rows:
                raw_dict = dict(zip(columns, row))
                normalized, rejection_reason = validate_and_normalize_row(
                    raw_dict, state_to_region
                )

                if rejection_reason is not None:
                    rejected_batch.append(
                        (
                            normalized["transaction_id"],
                            normalized["ingested_at"],
                            normalized["source_file"],
                            rejection_reason,
                        )
                    )

                staging_batch.append(
                    tuple(normalized[field] for field in STAGING_FIELDS)
                )

            cursor.execute(CREATE_STAGING_SQL)
            if staging_batch:
                cursor.executemany(INSERT_STAGING_SQL, staging_batch)
            if rejected_batch:
                cursor.executemany(INSERT_REJECTED_SQL, rejected_batch)

            cursor.execute(silver_merge_sql)

    print(
        f"Silver processada: {len(pending_files)} arquivo(s), "
        f"{len(staging_batch)} linhas avaliadas, {len(rejected_batch)} rejeitadas."
    )


if __name__ == "__main__":
    main()