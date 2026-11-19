# Análise PayFlow — 02_transacoes_mesmo_estado_vs_diferente

> Gerado automaticamente em **2026-11-19 18:38:35** | Modelo: **`gemini-3.5-flash-lite`** | Autocorreção SQL: **Não**

## Pergunta
Compare a quantidade de transações, o volume financeiro total e o ticket médio quando o cliente e o merchant estão no mesmo estado versus quando estão em estados diferentes.

## SQL Gerado (`gold` / usuário `payflow_ai_reader`)
```sql
SELECT 
    CASE 
        WHEN cl.state = ml.state THEN 'Mesmo Estado'
        ELSE 'Estados Diferentes'
    END AS comparison_status,
    COUNT(f.transaction_pk) AS transaction_count,
    ROUND(SUM(f.amount), 2) AS total_amount,
    ROUND(AVG(f.amount), 2) AS average_ticket
FROM gold.fact_transaction f
INNER JOIN gold.dim_location cl ON f.customer_location_pk = cl.location_pk
INNER JOIN gold.dim_location ml ON f.merchant_location_pk = ml.location_pk
GROUP BY 1
```

## Resultado no PostgreSQL
| comparison_status | transaction_count | total_amount | average_ticket |
| --- | --- | --- | --- |
| Estados Diferentes | 30340 | 10524676.80 | 346.89 |
| Mesmo Estado | 38172 | 8129519.00 | 212.97 |

## Resposta Executiva
Com base nos dados da consulta, aqui está a comparação entre transações no mesmo estado versus estados diferentes:

* **Mesmo Estado:** Registrou o maior volume de transações (**38.172**), totalizando **R$ 8.129.519,00**, com um ticket médio de **R$ 212,97**.
* **Estados Diferentes:** Embora tenha apresentado uma quantidade menor de transações (**30.340**), gerou o maior volume financeiro total (**R$ 10.524.676,80**) e um ticket médio superior, de **R$ 346,89**.
