(
    WITH cw AS (
        SELECT
            source_file,
            transaction_id,
            CASE
                WHEN transaction_status <> TRIM(transaction_status) OR transaction_status <> LOWER(transaction_status) THEN 'transaction_status="' || transaction_status || '"'
                WHEN customer_status <> TRIM(customer_status) OR customer_status <> LOWER(customer_status) THEN 'customer_status="' || customer_status || '"'
                WHEN merchant_category <> TRIM(merchant_category) OR merchant_category <> LOWER(merchant_category) THEN 'merchant_category="' || merchant_category || '"'
                WHEN merchant_status <> TRIM(merchant_status) OR merchant_status <> LOWER(merchant_status) THEN 'merchant_status="' || merchant_status || '"'
                WHEN payment_method_type <> TRIM(payment_method_type) OR payment_method_type <> LOWER(payment_method_type) THEN 'payment_method_type="' || payment_method_type || '"'
                WHEN customer_state <> TRIM(customer_state) OR customer_state <> UPPER(customer_state) THEN 'customer_state="' || customer_state || '"'
                WHEN merchant_state <> TRIM(merchant_state) OR merchant_state <> UPPER(merchant_state) THEN 'merchant_state="' || merchant_state || '"'
                WHEN customer_name <> TRIM(customer_name) OR customer_name = UPPER(customer_name) OR customer_name = LOWER(customer_name) THEN 'customer_name="' || customer_name || '"'
                WHEN customer_city <> TRIM(customer_city) OR customer_city = UPPER(customer_city) OR customer_city = LOWER(customer_city) THEN 'customer_city="' || customer_city || '"'
                WHEN customer_region <> TRIM(customer_region) OR customer_region = UPPER(customer_region) OR customer_region = LOWER(customer_region) THEN 'customer_region="' || customer_region || '"'
                WHEN merchant_name <> TRIM(merchant_name) OR merchant_name = UPPER(merchant_name) OR merchant_name = LOWER(merchant_name) THEN 'merchant_name="' || merchant_name || '"'
                WHEN merchant_city <> TRIM(merchant_city) OR merchant_city = UPPER(merchant_city) OR merchant_city = LOWER(merchant_city) THEN 'merchant_city="' || merchant_city || '"'
                WHEN merchant_region <> TRIM(merchant_region) OR merchant_region = UPPER(merchant_region) OR merchant_region = LOWER(merchant_region) THEN 'merchant_region="' || merchant_region || '"'
                WHEN payment_method_name <> TRIM(payment_method_name) OR payment_method_name = UPPER(payment_method_name) OR payment_method_name = LOWER(payment_method_name) THEN 'payment_method_name="' || payment_method_name || '"'
            END AS detail
        FROM bronze.transactions_raw
    )
    SELECT
        'case_whitespace' AS correction_type,
        source_file,
        transaction_id,
        detail
    FROM cw
    WHERE detail IS NOT NULL
    ORDER BY source_file, transaction_id
    LIMIT 1
)
UNION ALL
(
    SELECT
        'email_format' AS correction_type,
        source_file,
        transaction_id,
        'customer_email="' || customer_email || '"' AS detail
    FROM bronze.transactions_raw
    WHERE customer_email IS NOT NULL
      AND customer_email <> LOWER(TRIM(customer_email))
    ORDER BY source_file, transaction_id
    LIMIT 1
)
UNION ALL
(
    SELECT
        'region_mismatch' AS correction_type,
        b.source_file,
        b.transaction_id,
        CASE
            WHEN sr_c.region IS NULL OR LOWER(TRIM(b.customer_region)) <> sr_c.region
                THEN 'customer_state=' || COALESCE(b.customer_state, 'NULL')
                     || ' veio customer_region="' || COALESCE(b.customer_region, 'NULL')
                     || '" (corrigido para "' || COALESCE(sr_c.region, 'desconhecida') || '")'
            ELSE 'merchant_state=' || COALESCE(b.merchant_state, 'NULL')
                 || ' veio merchant_region="' || COALESCE(b.merchant_region, 'NULL')
                 || '" (corrigido para "' || COALESCE(sr_m.region, 'desconhecida') || '")'
        END AS detail
    FROM bronze.transactions_raw b
    LEFT JOIN silver.state_region sr_c
        ON sr_c.state_ = UPPER(TRIM(b.customer_state))
    LEFT JOIN silver.state_region sr_m
        ON sr_m.state_ = UPPER(TRIM(b.merchant_state))
    WHERE sr_c.region IS NULL
       OR LOWER(TRIM(b.customer_region)) <> sr_c.region
       OR sr_m.region IS NULL
       OR LOWER(TRIM(b.merchant_region)) <> sr_m.region
    ORDER BY b.source_file, b.transaction_id
    LIMIT 1
)
UNION ALL
(
    SELECT
        'invalid_payment_type' AS correction_type,
        b.source_file,
        b.transaction_id,
        'payment_method_id=' || COALESCE(b.payment_method_id::TEXT, 'NULL')
        || ' veio payment_method_type="' || b.payment_method_type
        || '" (recuperado como "' || COALESCE(pm.payment_method_type, 'não cadastrado') || '")' AS detail
    FROM bronze.transactions_raw b
    LEFT JOIN silver.payment_methods pm
        ON pm.payment_method_id = b.payment_method_id
    WHERE b.payment_method_type IS NOT NULL
      AND LOWER(TRIM(b.payment_method_type)) NOT IN ('pix', 'credit_card', 'debit_card')
    ORDER BY b.source_file, b.transaction_id
    LIMIT 1
);