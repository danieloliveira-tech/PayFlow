VALID_TRANSACTION_STATUS = {"approved", "declined", "pending", "refunded"}
VALID_CUSTOMER_STATUS = {"active", "inactive", "blocked"}
VALID_MERCHANT_STATUS = {"active", "inactive"}
VALID_PAYMENT_TYPES = {"pix", "credit_card", "debit_card"}
VALID_CATEGORIES = {
    "supermercado",
    "alimentacao",
    "farmacia",
    "transporte",
    "combustivel",
    "eletronicos",
    "vestuario",
    "entretenimento",
    "serviços",
}


def norm_lower(value):
    if value is None:
        return None
    return str(value).strip().lower()


def norm_upper(value):
    if value is None:
        return None
    return str(value).strip().upper()


def norm_title(value):
    if value is None:
        return None
    return str(value).strip().title()


def validate_and_normalize_row(raw_row, state_to_region):
    transaction_id = raw_row.get("transaction_id")
    transaction_at = raw_row.get("transaction_at")
    transaction_amount = raw_row.get("transaction_amount")
    transaction_status = norm_lower(raw_row.get("transaction_status"))

    customer_id = raw_row.get("customer_id")
    customer_name = norm_title(raw_row.get("customer_name"))
    customer_email = norm_lower(raw_row.get("customer_email"))
    customer_city = norm_title(raw_row.get("customer_city"))
    customer_state = norm_upper(raw_row.get("customer_state"))
    customer_region = state_to_region.get(customer_state)
    customer_status = norm_lower(raw_row.get("customer_status"))

    merchant_id = raw_row.get("merchant_id")
    merchant_name = norm_title(raw_row.get("merchant_name"))
    merchant_category = norm_lower(raw_row.get("merchant_category"))
    merchant_city = norm_title(raw_row.get("merchant_city"))
    merchant_state = norm_upper(raw_row.get("merchant_state"))
    merchant_region = state_to_region.get(merchant_state)
    merchant_status = norm_lower(raw_row.get("merchant_status"))

    payment_method_id = raw_row.get("payment_method_id")
    payment_method_name = norm_title(raw_row.get("payment_method_name"))
    payment_method_type = norm_lower(raw_row.get("payment_method_type"))
    payment_method_brand = norm_title(raw_row.get("payment_method_brand"))

    rejection_reason = None
    if transaction_amount is None or transaction_amount <= 0:
        rejection_reason = "INVALID_AMOUNT"
    elif transaction_id is None:
        rejection_reason = "NULL_TRANSACTION_ID"
    elif customer_id is None:
        rejection_reason = "NULL_CUSTOMER_ID"
    elif transaction_status not in VALID_TRANSACTION_STATUS:
        rejection_reason = "TRANSACTION_STATUS_INVALID"
    elif customer_status not in VALID_CUSTOMER_STATUS:
        rejection_reason = "CUSTOMER_STATUS_INVALID"
    elif merchant_status not in VALID_MERCHANT_STATUS:
        rejection_reason = "MERCHANT_STATUS_INVALID"
    elif merchant_category not in VALID_CATEGORIES:
        rejection_reason = "INVALID_MERCHANT_CATEGORY"
    elif customer_region is None or merchant_region is None:
        rejection_reason = "INVALID_STATE"

    normalized = {
        "transaction_id": transaction_id,
        "transaction_at": transaction_at,
        "transaction_amount": transaction_amount,
        "transaction_status": transaction_status,
        "customer_id": customer_id,
        "customer_name": customer_name,
        "customer_email": customer_email,
        "customer_city": customer_city,
        "customer_state": customer_state,
        "customer_region": customer_region,
        "customer_status": customer_status,
        "merchant_id": merchant_id,
        "merchant_name": merchant_name,
        "merchant_category": merchant_category,
        "merchant_city": merchant_city,
        "merchant_state": merchant_state,
        "merchant_region": merchant_region,
        "merchant_status": merchant_status,
        "payment_method_id": payment_method_id,
        "payment_method_name": payment_method_name,
        "payment_method_type": payment_method_type,
        "payment_method_brand": payment_method_brand,
        "is_valid_payment_type": payment_method_type in VALID_PAYMENT_TYPES,
        "source_file": raw_row.get("source_file"),
        "ingested_at": raw_row.get("ingested_at"),
        "rejection_reason": rejection_reason,
    }

    return normalized, rejection_reason