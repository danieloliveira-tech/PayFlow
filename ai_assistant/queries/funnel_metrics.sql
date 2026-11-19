SELECT
    (SELECT COUNT(*) FROM bronze.transactions_raw) AS bronze_total,
    (SELECT COUNT(*) FROM silver.transactions) AS silver_valid,
    (SELECT COUNT(*) FROM silver.rejected_transactions) AS silver_rejected,
    (
        SELECT COALESCE(SUM(dup_count), 0)::BIGINT
        FROM (
            SELECT COUNT(*) - 1 AS dup_count
            FROM bronze.transactions_raw
            WHERE transaction_id IS NOT NULL
            GROUP BY transaction_id
            HAVING COUNT(*) > 1
        ) d
    ) AS duplicates;