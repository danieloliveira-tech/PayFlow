# Análise PayFlow — 03_servicos_e_eletronicos_dia_util_vs_fim_de_semana

> Gerado automaticamente em **2026-11-19 18:06:21** | Modelo: **`gemini-3.5-flash-lite`** | Autocorreção SQL: **Não**

## Pergunta
Para as categorias serviços e eletronicos, compare a quantidade de transações, o volume total e o ticket médio entre dias úteis e finais de semana.

## SQL Gerado (`gold` / usuário `payflow_ai_reader`)
```sql
SELECT 
    m.merchant_category,
    CASE 
        WHEN d.day_of_the_week IN (6, 7) THEN 'Final de semana'
        ELSE 'Dia útil'
    END AS period_type,
    COUNT(f.transaction_pk) AS transaction_count,
    ROUND(SUM(f.amount), 2) AS total_amount,
    ROUND(AVG(f.amount), 2) AS average_ticket
FROM gold.fact_transaction f
JOIN gold.dim_merchant m ON f.merchant_pk = m.merchant_pk
JOIN gold.dim_datetime d ON f.datetime_pk = d.datetime_pk
WHERE m.merchant_category IN ('serviços', 'eletronicos')
GROUP BY m.merchant_category, period_type
ORDER BY m.merchant_category, period_type
```

## Resultado no PostgreSQL
| merchant_category | period_type | transaction_count | total_amount | average_ticket |
| --- | --- | --- | --- | --- |
| eletronicos | Dia útil | 1287 | 3401293.58 | 2642.81 |
| eletronicos | Final de semana | 493 | 1269368.49 | 2574.78 |
| serviços | Dia útil | 3139 | 2400343.14 | 764.68 |
| serviços | Final de semana | 1201 | 913750.55 | 760.82 |

## Resposta Executiva
Com base nos dados da consulta para as categorias de **eletrônicos** e **serviços**, observa-se um volume significativamente maior de transações e montante financeiro nos dias úteis em comparação aos finais de semana, embora os tickets médios permaneçam bastante estáveis entre os períodos:

* **Eletrônicos:** Nos dias úteis, registrou 1.287 transações (R$ 3.401.293,58 no total e ticket médio de R$ 2.642,81). No final de semana, o volume caiu para 493 transações (R$ 1.269.368,49 no total e ticket médio de R$ 2.574,78).
* **Serviços:** Nos dias úteis, contabilizou 3.139 transações (R$ 2.400.343,14 no total e ticket médio de R$ 764,68). No final de semana, apresentou 1.201 transações (R$ 913.750,55 no total e ticket médio de R$ 760,82).
