# Análise PayFlow — 02_transacoes_mesmo_estado_vs_diferente

> Gerado automaticamente em **2026-11-19 18:06:15** | Modelo: **`gemini-3.5-flash-lite`** | Autocorreção SQL: **Não**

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
JOIN gold.dim_location cl ON f.customer_location_pk = cl.location_pk
JOIN gold.dim_location ml ON f.merchant_location_pk = ml.location_pk
GROUP BY 
    CASE 
        WHEN cl.state = ml.state THEN 'Mesmo Estado'
        ELSE 'Estados Diferentes'
    END
```

## Resultado no PostgreSQL
| comparison_status | transaction_count | total_amount | average_ticket |
| --- | --- | --- | --- |
| Estados Diferentes | 30340 | 10524676.80 | 346.89 |
| Mesmo Estado | 38172 | 8129519.00 | 212.97 |

## Resposta Executiva
Com base nos dados do PayFlow, aqui está a comparação entre transações realizadas no mesmo estado versus em estados diferentes:

* **Mesmo Estado:** Concentrou a maior quantidade de transações (38.172), somando um volume financeiro total de R$ 8.129.519,00, com um ticket médio de R$ 212,97.
* **Estados Diferentes:** Apresentou uma quantidade menor de transações (30.340), mas gerou um volume financeiro total superior, de R$ 10.524.676,80, impulsionado por um ticket médio mais alto, de R$ 346,89.
