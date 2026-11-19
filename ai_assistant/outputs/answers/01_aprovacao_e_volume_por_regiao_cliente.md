# Análise PayFlow — 01_aprovacao_e_volume_por_regiao_cliente

> Gerado automaticamente em **2026-11-19 18:06:11** | Modelo: **`gemini-3.5-flash-lite`** | Autocorreção SQL: **Não**

## Pergunta
Qual a quantidade de transações, o volume financeiro total e a taxa de aprovação por região do cliente? Ordene do maior para o menor volume financeiro.

## SQL Gerado (`gold` / usuário `payflow_ai_reader`)
```sql
SELECT 
    customer_loc.region AS customer_region,
    COUNT(f.transaction_pk) AS transaction_count,
    ROUND(SUM(f.amount), 2) AS total_amount,
    ROUND(100.0 * COUNT(*) FILTER (WHERE f.transaction_status = 'approved') / NULLIF(COUNT(*), 0), 2) AS approval_rate
FROM gold.fact_transaction f
JOIN gold.dim_location customer_loc ON f.customer_location_pk = customer_loc.location_pk
GROUP BY customer_loc.region
ORDER BY total_amount DESC
```

## Resultado no PostgreSQL
| customer_region | transaction_count | total_amount | approval_rate |
| --- | --- | --- | --- |
| sudeste | 26660 | 7210552.64 | 81.23 |
| nordeste | 18562 | 5031116.05 | 82.55 |
| sul | 10428 | 2903051.78 | 83.47 |
| norte | 7108 | 1898030.44 | 82.12 |
| centro-oeste | 5754 | 1611444.89 | 84.31 |

## Resposta Executiva
Com base nos dados da camada Gold, o desempenho das transações por região do cliente, ordenado do maior para o menor volume financeiro, apresenta-se da seguinte forma:

* **Sudeste**: 26.660 transações, volume financeiro de R$ 7.210.552,64 e taxa de aprovação de 81,23%.
* **Nordeste**: 18.562 transações, volume financeiro de R$ 5.031.116,05 e taxa de aprovação de 82,55%.
* **Sul**: 10.428 transações, volume financeiro de R$ 2.903.051,78 e taxa de aprovação de 83,47%.
* **Norte**: 7.108 transações, volume financeiro de R$ 1.898.030,44 e taxa de aprovação de 82,12%.
* **Centro-Oeste**: 5.754 transações, volume financeiro de R$ 1.611.444,89 e taxa de aprovação de 84,31%.
