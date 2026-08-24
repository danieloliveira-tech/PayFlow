WITH categorized AS (
    SELECT
        CASE
            WHEN transaction_amount <= 0 THEN 'INVALID_AMOUNT'
            WHEN transaction_id IS NULL THEN 'NULL_TRANSACTION_ID'
            WHEN customer_id IS NULL THEN 'NULL_CUSTOMER_ID'
            WHEN transaction_status IS NULL OR LOWER(TRIM(transaction_status)) NOT IN ('approved', 'declined', 'pending', 'refunded')  THEN 'TRANSACTION_STATUS_INVALID'
            ELSE NULL
        END AS rejection_reason,
        source_file,
        transaction_id,
        transaction_amount,
        transaction_status,
        customer_id
    FROM bronze.transactions_raw
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY rejection_reason
            ORDER BY source_file, transaction_id NULLS FIRST
        ) AS rn
    FROM categorized
    WHERE rejection_reason IS NOT NULL
)
SELECT
    rejection_reason,
    source_file,
    transaction_id,
    transaction_amount,
    transaction_status,
    customer_id
FROM ranked
WHERE rn = 1
ORDER BY rejection_reason, rn;