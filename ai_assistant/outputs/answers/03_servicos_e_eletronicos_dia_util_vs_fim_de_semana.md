# Análise PayFlow — 03_servicos_e_eletronicos_dia_util_vs_fim_de_semana

> Gerado automaticamente em **2026-11-19 18:38:40** | Modelo: **`gemini-3.5-flash-lite`** | Autocorreção SQL: **Não**

## Pergunta
Para as categorias serviços e eletronicos, compare a quantidade de transações, o volume total e o ticket médio entre dias úteis e finais de semana.

## SQL Gerado (`gold` / usuário `payflow_ai_reader`)
```sql
SELECT 
    m.merchant_category,
    CASE 
        WHEN d.day_of_the_week IN (6, 7) THEN 'Fim de Semana'
        ELSE 'Dia Útil'
    END AS period_type,
    COUNT(f.transaction_pk) AS transaction_count,
    ROUND(SUM(f.amount), 2) AS total_amount,
    ROUND(AVG(f.amount), 2) AS average_ticket
FROM gold.fact_transaction f
JOIN gold.dim_merchant m ON f.merchant_pk = m.merchant_pk
JOIN gold.dim_datetime d ON f.datetime_pk = d.datetime_pk
WHERE m.merchant_category IN ('serviços', 'eletronicos')
GROUP BY 
    m.merchant_category,
    CASE 
        WHEN d.day_of_the_week IN (6, 7) THEN 'Fim de Semana'
        ELSE 'Dia Útil'
    END
ORDER BY 
    m.merchant_category, 
    period_type
```

## Resultado no PostgreSQL
| merchant_category | period_type | transaction_count | total_amount | average_ticket |
| --- | --- | --- | --- | --- |
| eletronicos | Dia Útil | 1287 | 3401293.58 | 2642.81 |
| eletronicos | Fim de Semana | 493 | 1269368.49 | 2574.78 |
| serviços | Dia Útil | 3139 | 2400343.14 | 764.68 |
| serviços | Fim de Semana | 1201 | 913750.55 | 760.82 |

## Resposta Executiva
Com base nos dados extraídos do PayFlow, aqui está a comparação entre dias úteis e finais de semana para as categorias **eletrônicos** e **serviços**:

* **Eletrônicos:**
  * **Dia Útil:** 1.287 transações, volume total de R$ 3.401.293,58 e ticket médio de R$ 2.642,81.
  * **Fim de Semana:** 493 transações, volume total de R$ 1.269.368,49 e ticket médio de R$ 2.574,78.

* **Serviços:**
  * **Dia Útil:** 3.139 transações, volume total de R$ 2.400.343,14 e ticket médio de R$ 764,68.
  * **Fim de Semana:** 1.201 transações, volume total de R$ 913.750,55 e ticket médio de R$ 760,82.

Ambas as categorias apresentam maior volume de transações e financeiro nos dias úteis, mantendo um ticket médio bastante estável ao comparar com os finais de semana.
