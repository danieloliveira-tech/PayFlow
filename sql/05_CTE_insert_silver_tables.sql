-- A tabela temporária current_silver_batch é criada e populada
-- na mesma transação pelo script transformation/load_silver.py.

-- inserção de métodos de pagamento válidos
INSERT INTO silver.payment_methods (
	payment_method_id,
	payment_method_name,
	payment_method_type,
	payment_method_brand
)
SELECT
	payment_method_id,
	payment_method_name,
	payment_method_type,
	payment_method_brand
FROM (
	SELECT
		payment_method_id,
		payment_method_name,
		payment_method_type,
		payment_method_brand,
		ROW_NUMBER() OVER (
			PARTITION BY payment_method_id
			ORDER BY ingested_at, transaction_id
		) AS rn
	FROM current_silver_batch
	WHERE is_valid_payment_type = TRUE
) sub
WHERE sub.rn = 1
ON CONFLICT (payment_method_id) DO NOTHING;

-- inserção de novos clientes
INSERT INTO silver.customers (
	customer_id,
	customer_name,
	customer_email,
	customer_city,
	customer_state,
	customer_region,
	customer_status,
	first_seen_at
)
SELECT
	customer_id,
	customer_name,
	customer_email,
	customer_city,
	customer_state,
	customer_region,
	customer_status,
	ingested_at
FROM (
	SELECT
		customer_id,
		customer_name,
		customer_email,
		customer_city,
		customer_state,
		customer_region,
		customer_status,
		ingested_at,
		ROW_NUMBER() OVER (
			PARTITION BY customer_id
			ORDER BY ingested_at, transaction_id
		) AS rn
	FROM current_silver_batch
	WHERE customer_id IS NOT NULL
	  AND customer_region IS NOT NULL
) sub
WHERE sub.rn = 1
ON CONFLICT (customer_id) DO NOTHING;

-- inserção de novos comerciantes
INSERT INTO silver.merchants (
	merchant_id,
	merchant_name,
	merchant_category,
	merchant_city,
	merchant_state,
	merchant_region,
	merchant_status,
	first_seen_at
)
SELECT
	merchant_id,
	merchant_name,
	merchant_category,
	merchant_city,
	merchant_state,
	merchant_region,
	merchant_status,
	ingested_at
FROM (
	SELECT
		merchant_id,
		merchant_name,
		merchant_category,
		merchant_city,
		merchant_state,
		merchant_region,
		merchant_status,
		ingested_at,
		ROW_NUMBER() OVER (
			PARTITION BY merchant_id
			ORDER BY ingested_at, transaction_id
		) AS rn
	FROM current_silver_batch
	WHERE merchant_id IS NOT NULL
	  AND merchant_region IS NOT NULL
) sub
WHERE sub.rn = 1
ON CONFLICT (merchant_id) DO NOTHING;

-- inserção de novas transações válidas (deduplicadas por transaction_id)
INSERT INTO silver.transactions (
	transaction_id,
	transaction_amount,
	transaction_at,
	ingested_at,
	transaction_status,
	payment_method_id,
	customer_id,
	merchant_id
)
SELECT
	sub.transaction_id,
	sub.transaction_amount,
	sub.transaction_at,
	sub.ingested_at,
	sub.transaction_status,
	sub.payment_method_id,
	sub.customer_id,
	sub.merchant_id
FROM (
	SELECT
		transaction_id,
		transaction_amount,
		transaction_at,
		ingested_at,
		transaction_status,
		payment_method_id,
		customer_id,
		merchant_id,
		rejection_reason,
		ROW_NUMBER() OVER (
			PARTITION BY transaction_id
			ORDER BY ingested_at
		) AS rn
	FROM current_silver_batch
) sub
JOIN silver.payment_methods p ON p.payment_method_id = sub.payment_method_id
JOIN silver.customers c ON c.customer_id = sub.customer_id
JOIN silver.merchants m ON m.merchant_id = sub.merchant_id
WHERE sub.rn = 1
  AND sub.rejection_reason IS NULL
ON CONFLICT (transaction_id) DO NOTHING;

-- marcar arquivos como processados
INSERT INTO pipeline.silver_processed_files (file_name)
SELECT DISTINCT source_file
FROM current_silver_batch
WHERE source_file IS NOT NULL
ON CONFLICT (file_name) DO NOTHING;