SELECT
    COUNT(*) FILTER (
        WHERE
            b.transaction_status <> TRIM(b.transaction_status) OR b.transaction_status <> LOWER(b.transaction_status)
            OR b.customer_status <> TRIM(b.customer_status) OR b.customer_status <> LOWER(b.customer_status)
            OR b.merchant_category <> TRIM(b.merchant_category) OR b.merchant_category <> LOWER(b.merchant_category)
            OR b.merchant_status <> TRIM(b.merchant_status) OR b.merchant_status <> LOWER(b.merchant_status)
            OR b.payment_method_type <> TRIM(b.payment_method_type) OR b.payment_method_type <> LOWER(b.payment_method_type)
            OR b.customer_state <> TRIM(b.customer_state) OR b.customer_state <> UPPER(b.customer_state)
            OR b.merchant_state <> TRIM(b.merchant_state) OR b.merchant_state <> UPPER(b.merchant_state)
            OR b.customer_name <> TRIM(b.customer_name) OR b.customer_name = UPPER(b.customer_name) OR b.customer_name = LOWER(b.customer_name)
            OR b.customer_city <> TRIM(b.customer_city) OR b.customer_city = UPPER(b.customer_city) OR b.customer_city = LOWER(b.customer_city)
            OR b.customer_region <> TRIM(b.customer_region) OR b.customer_region = UPPER(b.customer_region) OR b.customer_region = LOWER(b.customer_region)
            OR b.merchant_name <> TRIM(b.merchant_name) OR b.merchant_name = UPPER(b.merchant_name) OR b.merchant_name = LOWER(b.merchant_name)
            OR b.merchant_city <> TRIM(b.merchant_city) OR b.merchant_city = UPPER(b.merchant_city) OR b.merchant_city = LOWER(b.merchant_city)
            OR b.merchant_region <> TRIM(b.merchant_region) OR b.merchant_region = UPPER(b.merchant_region) OR b.merchant_region = LOWER(b.merchant_region)
            OR b.payment_method_name <> TRIM(b.payment_method_name) OR b.payment_method_name = UPPER(b.payment_method_name) OR b.payment_method_name = LOWER(b.payment_method_name)
    ) AS case_whitespace_count,
    COUNT(*) FILTER (
        WHERE b.customer_email IS NOT NULL
          AND b.customer_email <> LOWER(TRIM(b.customer_email))
    ) AS email_format_count,
    COUNT(*) FILTER (
        WHERE sr_c.region IS NULL
           OR LOWER(TRIM(b.customer_region)) <> sr_c.region
           OR sr_m.region IS NULL
           OR LOWER(TRIM(b.merchant_region)) <> sr_m.region
    ) AS region_mismatch_count,
    COUNT(*) FILTER (
        WHERE b.payment_method_type IS NOT NULL
          AND LOWER(TRIM(b.payment_method_type)) NOT IN ('pix', 'credit_card', 'debit_card')
    ) AS invalid_payment_type_count
FROM bronze.transactions_raw b
LEFT JOIN silver.state_region sr_c
    ON sr_c.state_ = UPPER(TRIM(b.customer_state))
LEFT JOIN silver.state_region sr_m
    ON sr_m.state_ = UPPER(TRIM(b.merchant_state));