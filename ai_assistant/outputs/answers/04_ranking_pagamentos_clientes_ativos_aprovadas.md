# Análise PayFlow — 04_ranking_pagamentos_clientes_ativos_aprovadas

> Gerado automaticamente em **2026-11-19 18:38:46** | Modelo: **`gemini-3.5-flash-lite`** | Autocorreção SQL: **Não**

## Pergunta
Considerando apenas clientes com status active e transações aprovadas, qual o ranking dos métodos de pagamento por valor total transacionado e qual a participação percentual de cada um no total?

## SQL Gerado (`gold` / usuário `payflow_ai_reader`)
```sql
WITH payment_totals AS (
    SELECT 
        p.payment_method_name,
        ROUND(SUM(f.amount), 2) AS total_amount
    FROM gold.fact_transaction f
    JOIN gold.dim_payment p ON f.payment_pk = p.payment_pk
    WHERE f.customer_status = 'active'
      AND f.transaction_status = 'approved'
    GROUP BY p.payment_method_name
),
overall_total AS (
    SELECT SUM(total_amount) AS grand_total FROM payment_totals
)
SELECT 
    pt.payment_method_name,
    pt.total_amount,
    ROUND(100.0 * pt.total_amount / NULLIF(ot.grand_total, 0), 2) AS percentage_share
FROM payment_totals pt
CROSS JOIN overall_total ot
ORDER BY pt.total_amount DESC
LIMIT 20
```

## Resultado no PostgreSQL
| payment_method_name | total_amount | percentage_share |
| --- | --- | --- |
| Pix | 3808515.56 | 24.79 |
| Visa Crédito | 2199967.43 | 14.32 |
| Elo Crédito | 2158091.24 | 14.05 |
| American Express Crédito | 2146889.44 | 13.97 |
| Mastercard Crédito | 2142607.85 | 13.95 |
| Mastercard Débito | 987865.43 | 6.43 |
| Elo Débito | 963621.04 | 6.27 |
| Visa Débito | 955813.54 | 6.22 |

## Resposta Executiva
Com base nas transações aprovadas de clientes ativos no PayFlow, o ranking dos métodos de pagamento por valor total transacionado e suas respectivas participações percentuais é o seguinte:

1. **Pix**: R$ 3.808.515,56 (24,79%)
2. **Visa Crédito**: R$ 2.199.967,43 (14,32%)
3. **Elo Crédito**: R$ 2.158.091,24 (14,05%)
4. **American Express Crédito**: R$ 2.146.889,44 (13,97%)
5. **Mastercard Crédito**: R$ 2.142.607,85 (13,95%)
6. **Mastercard Débito**: R$ 987.865,43 (6,43%)
7. **Elo Débito**: R$ 963.621,04 (6,27%)
8. **Visa Débito**: R$ 955.813,54 (6,22%)

O **Pix** lidera isoladamente com quase um quarto do volume total, seguido de perto pelas principais bandeiras de cartão de crédito, que apresentam participações bastante equilibradas entre si (próximas a 14%). As modalidades de débito registram as menores fatias, variando entre 6,22% e 6,43%.
