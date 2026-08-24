# Relatório de Qualidade de Dados — Quarentena PayFlow

> Gerado automaticamente em **2026-12-07 03:32:31** | Modelo: **`gemini-3.5-flash-lite`**

## 1. Resumo Executivo
- **Saúde geral do pipeline:** O pipeline PayFlow apresenta uma taxa de aproveitamento de 98.27% na camada Silver (`silver.transactions`), com um total de 68.512 transações válidas carregadas a partir de 69.718 registros físicos na Bronze (`bronze.transactions_raw`).
- **Taxa de rejeição:** 1.56% dos registros (1.087 transações) foram desviados para a quarentena (`silver.rejected_transactions`).
- **Duplicatas:** Foram absorvidas 119 duplicatas exatas (0.17%) pela camada Silver.
- **Correções silenciosas:** Foram tratadas automaticamente 949 ocorrências de anomalias nos dados (somando todas as categorias).
- **Conclusão:** O comportamento dos erros é estritamente contínuo e crônico ao longo de todo o período analisado, afetando todos os lotes ingeridos. 100% dos arquivos (45 de 45) apresentam rejeições, indicando falhas sistemáticas na origem e ausência de validações prévias na geração dos JSONLs.

## 2. Funil de Qualidade (Bronze -> Silver)

| Etapa / Categoria | Quantidade | Percentual sobre o total da Bronze |
| :--- | :--- | :--- |
| **Total de registros físicos** (`bronze.transactions_raw`) | 69.718 | 100.00% |
| **Transações válidas carregadas** (`silver.transactions`) | 68.512 | 98.27% |
| **Transações rejeitadas** (`silver.rejected_transactions`) | 1.087 | 1.56% |
| **Duplicatas exatas absorvidas** | 119 | 0.17% |

## 3. Diagnóstico da Quarentena (`silver.rejected_transactions`)

| Motivo da Rejeição (`rejection_reason`) | Quantidade | Participação nas Rejeições (%) | Percentual sobre a Bronze (%) |
| :--- | :--- | :--- | :--- |
| `TRANSACTION_STATUS_INVALID` | 287 | 26.40% | 0.41% |
| `NULL_CUSTOMER_ID` | 276 | 25.39% | 0.40% |
| `INVALID_AMOUNT` | 275 | 25.30% | 0.39% |
| `NULL_TRANSACTION_ID` | 249 | 22.91% | 0.36% |
| **Total** | **1.087** | **100.00%** | **1.56%** |

### Análise dos Motivos de Rejeição:
- **`TRANSACTION_STATUS_INVALID`** (287 ocorrências | Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=154 | transaction_amount=120.57 | transaction_status=unknown | customer_id=149`): Valores fora do domínio esperado `('approved', 'declined', 'pending', 'refunded')`. O risco técnico reside na quebra de lógica de negócio e falhas em relatórios financeiros e de conversão.
- **`NULL_CUSTOMER_ID`** (276 ocorrências | Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=9 | transaction_amount=327.25 | transaction_status=approved | customer_id=NULL`): Impede o vínculo relacional com a tabela `silver.customers`, comprometendo análises de comportamento de cliente, antifraude e agregação por usuário.
- **`INVALID_AMOUNT`** (275 ocorrências | Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=43 | transaction_amount=0.00 | transaction_status=declined | customer_id=1469`): Valores de transação menores ou iguais a zero (`transaction_amount <= 0`). O risco técnico envolve distorções severas em métricas de faturamento, volume transacional e auditoria financeira.
- **`NULL_TRANSACTION_ID`** (249 ocorrências | Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=NULL | transaction_amount=1180.81 | transaction_status=approved | customer_id=1785`): Nulidade no identificador único da transação, impossibilitando a deduplicação, rastreabilidade e unicidade exigidas pela camada Silver.

## 4. Correções Silenciosas na Camada Silver

| Anomalia Corrigida | Quantidade | Percentual sobre a Bronze (%) | Exemplo Real na Bronze |
| :--- | :--- | :--- | :--- |
| `case_whitespace` | 201 | 0.29% | `source_file=transactions_2026-01-01.jsonl | transaction_id=57 | merchant_city="GOIÂNIA"` |
| `email_format` | 236 | 0.34% | `source_file=transactions_2026-01-01.jsonl | transaction_id=402 | customer_email=" FELIPE.MENDES.0592@EXAMPLE.COM "` |
| `region_mismatch` | 242 | 0.35% | `source_file=transactions_2026-01-01.jsonl | transaction_id=49 | merchant_state=SP veio merchant_region="Nordeste" (corrigido para "sudeste")` |
| `invalid_payment_type` | 270 | 0.39% | `source_file=transactions_2026-01-01.jsonl | transaction_id=89 | payment_method_id=1 veio payment_method_type="debit" (recuperado como "pix")` |

### Alerta sobre as Correções Silenciosas:
Apesar de tratadas com sucesso na Silver, essas falhas indicam poluição e inconsistência na origem. Depender permanentemente de heurísticas, funções de string (`TRIM`, `LOWER`) e tabelas auxiliares (`silver.state_region`, `silver.payment_methods`) mascara problemas que deveriam ser evitados no sistema gerador. O risco principal reside na fragilidade dessas regras caso surjam novos cenários não mapeados (como um `payment_method_id` inédito que não possa ser recuperado por `JOIN`).

## 5. Padrão Temporal por Arquivo (`source_file`)
- **Total de arquivos ingeridos na Bronze:** 45 arquivos.
- **Incidência:** 45 de 45 arquivos possuem pelo menos 1 rejeição (100% dos lotes afetados).
- **Estatísticas de rejeição por arquivo:** Média de 24.16 rejeições, com mínimo de 10 e máximo de 34.
- **Top 5 arquivos com mais rejeições:**
  1. `transactions_2026-02-09.jsonl`: 34 rejeições em 1.748 linhas (1.95%)
  2. `transactions_2026-01-08.jsonl`: 33 rejeições em 1.729 linhas (1.91%)
  3. `transactions_2026-01-17.jsonl`: 32 rejeições em 1.704 linhas (1.88%)
  4. `transactions_2026-01-28.jsonl`: 32 rejeições em 1.730 linhas (1.85%)
  5. `transactions_2026-01-16.jsonl`: 30 rejeições em 1.611 linhas (1.86%)

O padrão temporal demonstra que os problemas não são pontuais ou causados por incidentes isolados em uma data específica. Trata-se de um comportamento contínuo e estrutural presente desde o primeiro dia da série temporal analisada.

## 6. Recomendações Priorizadas para o Time de Origem

1. **[Alta Prioridade] Implementação de Schema Validation e Contrato de Dados (Data Contract):** 
   - Exigir que o sistema gerador valide a presença obrigatória e a não-nulidade dos campos `transaction_id` e `customer_id` antes da escrita dos arquivos JSONL, eliminando os erros `NULL_TRANSACTION_ID` e `NULL_CUSTOMER_ID`.

2. **[Alta Prioridade] Validação de Domínio e Regras de Negócio na Aplicação:** 
   - Assegurar que o campo `transaction_amount` seja estritamente maior que zero (`> 0`) e que o campo `transaction_status` pertença restritamente ao domínio esperado `('approved', 'declined', 'pending', 'refunded')`, bloqueando valores inválidos como `unknown` na origem e evitando o erro `INVALID_AMOUNT`.

3. **[Média Prioridade] Padronização de Sanitização de Strings na Origem:** 
   - Incorporar rotinas nativas de limpeza (`TRIM` e normalização de caixa) para e-mails e campos textuais no sistema gerador, reduzindo a incidência de `case_whitespace` e `email_format`.

4. **[Baixa Prioridade] Revisão de Mapeamento de Regiões e Tipos de Pagamento:** 
   - Auditar os microsserviços de origem responsáveis por preencher `merchant_region` e `payment_method_type` para garantir consistência com a UF correspondente e com os cadastros de meios de pagamento, mitigando os riscos de `region_mismatch` e `invalid_payment_type`.
