WITH files AS (
    SELECT DISTINCT source_file
    FROM bronze.transactions_raw
    WHERE source_file IS NOT NULL
),
rej_per_file AS (
    SELECT
        f.source_file,
        COUNT(r.rejected_id) AS rejected_count
    FROM files f
    LEFT JOIN silver.rejected_transactions r
        ON r.source_file = f.source_file
    GROUP BY f.source_file
)
SELECT
    COUNT(*) AS total_files,
    COUNT(*) FILTER (WHERE rejected_count > 0) AS files_with_rejections,
    COALESCE(ROUND(AVG(rejected_count), 2), 0) AS avg_rejections_per_file,
    COALESCE(MIN(rejected_count), 0) AS min_rejections_per_file,
    COALESCE(MAX(rejected_count), 0) AS max_rejections_per_file
FROM rej_per_file;