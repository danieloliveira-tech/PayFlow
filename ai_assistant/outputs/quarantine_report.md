# Relatório de Qualidade de Dados — Quarentena PayFlow

> Gerado automaticamente em **2026-11-19 16:41:07** | Modelo: **`gemini-3.5-flash-lite`**

## 1. Resumo Executivo
O pipeline PayFlow apresenta uma taxa de aproveitamento geral de 98.27% (68.512 transações válidas carregadas na camada `silver.transactions`). A taxa de rejeição ficou em 1.56% (1.087 transações na `silver.rejected_transactions`), enquanto 119 duplicatas exatas (0.17%) foram absorvidas e tratadas pela Silver. O comportamento de falhas é crônico e sistêmico, uma vez que todos os 45 arquivos ingeridos na camada Bronze apresentaram pelo menos uma rejeição, com uma média de 24.16 rejeições por arquivo.

## 2. Funil de Qualidade (Bronze -> Silver)

| Etapa / Categoria | Quantidade | Percentual sobre o total da Bronze |
| :--- | :--- | :--- |
| **Total de registros físicos (`bronze.transactions_raw`)** | 69.718 | 100,00% |
| **Transações válidas carregadas (`silver.transactions`)** | 68.512 | 98,27% |
| **Transações rejeitadas (`silver.rejected_transactions`)** | 1.087 | 1.56% |
| **Duplicatas exatas absorvidas pela Silver** | 119 | 0,17% |

## 3. Diagnóstico da Quarentena (`silver.rejected_transactions`)

| Motivo de Rejeição (`rejection_reason`) | Quantidade | Participação (%) sobre Rejeições | Percentual sobre a Bronze |
| :--- | :--- | :--- | :--- |
| `TRANSACTION_STATUS_INVALID` | 287 | 26,40% | 0,41% |
| `NULL_CUSTOMER_ID` | 276 | 25,39% | 0,40% |
| `INVALID_AMOUNT` | 275 | 25,30% | 0,39% |
| `NULL_TRANSACTION_ID` | 249 | 22,91% | 0,36% |

### Análise dos Motivos de Rejeição:
- **`TRANSACTION_STATUS_INVALID`**: Representa 287 ocorrências (26,40% das rejeições). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=154 | transaction_amount=120.57 | transaction_status=unknown | customer_id=149`. *Risco técnico:* O valor `unknown` escapa do domínio esperado (`approved`, `declined`, `pending`, `refunded`), comprometendo diretamente regras de negócio e relatórios de volumetria financeira.
- **`NULL_CUSTOMER_ID`**: Representa 276 ocorrências (25,39% das rejeições). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=9 | transaction_amount=327.25 | transaction_status=approved | customer_id=NULL`. *Risco técnico:* A ausência do identificador do cliente impossibilita o vínculo correto com a tabela `silver.customers`, quebrando a integridade referencial analítica.
- **`INVALID_AMOUNT`**: Representa 275 ocorrências (25,30% das rejeições). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=43 | transaction_amount=0.00 | transaction_status=declined | customer_id=1469`. *Risco técnico:* Valores menores ou iguais a zero distorcem cálculos de faturamento, ticket médio e auditorias financeiras.
- **`NULL_TRANSACTION_ID`**: Representa 249 ocorrências (22,91% das rejeições). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=NULL | transaction_amount=1180.81 | transaction_status=approved | customer_id=1785`. *Risco técnico:* Impede a identificação unívoca da transação na base, anulando a capacidade de deduplicação e rastreabilidade.

## 4. Correções Silenciosas na Camada Silver

As anomalias tratadas automaticamente pela camada Silver sem gerar rejeição na quarentena totalizam as seguintes ocorrências:
- **`case_whitespace`**: 201 ocorrências (0,29% da Bronze). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=57 | merchant_city="GOIÂNIA"`
- **`email_format`**: 236 ocorrências (0,34% da Bronze). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=402 | customer_email=" FELIPE.MENDES.0592@EXAMPLE.COM "`
- **`region_mismatch`**: 242 ocorrências (0,35% da Bronze). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=49 | merchant_state=SP veio merchant_region="Nordeste" (corrigido para "sudeste")`
- **`invalid_payment_type`**: 270 ocorrências (0,39% da Bronze). *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=89 | payment_method_id=1 veio payment_method_type="debit" (recuperado como "pix")`

### Alerta Técnico:
Embora corrigidas de forma silenciosa, essas falhas na origem geram dependência de heurísticas e tabelas auxiliares (como `silver.state_region` e `silver.payment_methods`). Caso novos IDs de pagamento desconhecidos surjam na origem sem registro prévio nas tabelas auxiliares, as correções falharão e impactarão o pipeline. A limpeza deve ser garantida no sistema gerador.

## 5. Padrão Temporal por Arquivo (`source_file`)
- **Total de arquivos ingeridos na Bronze:** 45 arquivos.
- **Incidência:** 100% dos arquivos (45 de 45) possuem pelo menos uma rejeição.
- **Métrica de rejeição por arquivo:** Média de 24,16 | Mínimo de 10 | Máximo de 34.
- **Top 5 arquivos com mais rejeições:**
  1. `transactions_2026-02-09.jsonl`: 34 rejeições em 1.748 linhas (1,95%)
  2. `transactions_2026-01-08.jsonl`: 33 rejeições em 1.729 linhas (1,91%)
  3. `transactions_2026-01-17.jsonl`: 32 rejeições em 1.704 linhas (1,88%)
  4. `transactions_2026-01-28.jsonl`: 32 rejeições em 1.730 linhas (1,85%)
  5. `transactions_2026-01-16.jsonl`: 30 rejeições em 1.611 linhas (1,86%)

O problema não é pontual ou restrito a um lote isolado; a distribuição uniforme e a presença de rejeições em todos os arquivos indicam que os erros são gerados cronicamente pelo sistema de origem.

## 6. Recomendações Priorizadas para o Time de Origem
1. **[Alta] Implementar Validação de Contrato de Dados (Data Contract) e Schema Validation:** Estabelecer barreiras rígidas antes da geração dos arquivos JSONL para impedir a emissão de registros com `transaction_id` nulo (`NULL_TRANSACTION_ID`) e `customer_id` nulo (`NULL_CUSTOMER_ID`).
2. **[Alta] Validar Domínios e Valores Monetários na Origem:** Garantir que o sistema gerador recuse ou ajuste valores de transação menores ou iguais a zero (`INVALID_AMOUNT`) e restrinja o campo `transaction_status` estritamente ao domínio esperado (`approved`, `declined`, `pending`, `refunded`), eliminando o status `unknown`.
3. **[Média] Padronizar Sanitização de Strings e E-mails:** Adicionar funções de normalização (`TRIM`, conversão para caixa baixa em e-mails) no código gerador dos payloads para evitar inconsistências de `case_whitespace` e `email_format`.
4. **[Baixa] Alinhar Regras de Mapeamento de Região e Meios de Pagamento:** Revisar a lógica de negócio na aplicação de origem para que `merchant_region` reflita corretamente a UF correspondente e que o `payment_method_type` seja enviado em sincronia com o `payment_method_id`, evitando a necessidade de correções via `region_mismatch` e `invalid_payment_type` na camada Silver.
