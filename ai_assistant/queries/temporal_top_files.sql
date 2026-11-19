WITH bronze_per_file AS (
    SELECT source_file, COUNT(*) AS total_rows
    FROM bronze.transactions_raw
    WHERE source_file IS NOT NULL
    GROUP BY source_file
),
rej_per_file AS (
    SELECT source_file, COUNT(*) AS rejected_count
    FROM silver.rejected_transactions
    WHERE source_file IS NOT NULL
    GROUP BY source_file
)
SELECT
    b.source_file,
    b.total_rows,
    r.rejected_count,
    ROUND(100.0 * r.rejected_count / NULLIF(b.total_rows, 0), 2) AS rejection_rate_pct
FROM bronze_per_file b
JOIN rej_per_file r
    ON r.source_file = b.source_file
ORDER BY r.rejected_count DESC, b.source_file ASC
LIMIT 5;