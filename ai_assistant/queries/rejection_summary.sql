SELECT
    rejection_reason,
    COUNT(*) AS rejected_count
FROM silver.rejected_transactions
GROUP BY rejection_reason
ORDER BY rejected_count DESC, rejection_reason ASC;