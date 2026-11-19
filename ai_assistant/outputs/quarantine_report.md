# Relatório de Qualidade de Dados — Quarentena PayFlow

> Gerado automaticamente em **2026-11-19 18:38:21** | Modelo: **`gemini-3.5-flash-lite`**

## 1. Resumo Executivo
O pipeline PayFlow apresenta uma taxa global de aproveitamento de 98.27% (68.512 transações válidas carregadas na `silver.transactions` a partir de um total de 69.718 registros físicos em `bronze.transactions_raw`). O volume de transações rejeitadas e enviadas para a `silver.rejected_transactions` foi de 1.087 registros (1.56%), enquanto as duplicatas exatas absorvidas pela Silver totalizaram 119 registros (0.17%). Além disso, foram contabilizadas 949 correções silenciosas em campos textuais e relacionais. O problema de qualidade não é pontual: 100% dos 45 arquivos ingeridos na Bronze possuem pelo menos uma rejeição, indicando um comportamento crônico e sistêmico na origem dos dados.

## 2. Funil de Qualidade (Bronze -> Silver)

| Etapa / Categoria | Quantidade | Percentual sobre o total da Bronze |
| :--- | :--- | :--- |
| **Total de Registros Físicos (`bronze.transactions_raw`)** | 69.718 | 100,00% |
| **Transações Válidas (`silver.transactions`)** | 68.512 | 98,27% |
| **Transações Rejeitadas (`silver.rejected_transactions`)** | 1.087 | 1,56% |
| **Duplicatas Exatas Absorvidas** | 119 | 0,17% |

## 3. Diagnóstico da Quarentena (`silver.rejected_transactions`)

| Motivo de Rejeição (`rejection_reason`) | Quantidade | Participação nas Rejeições (%) | Participação na Bronze (%) |
| :--- | :--- | :--- | :--- |
| `TRANSACTION_STATUS_INVALID` | 287 | 26,40% | 0,41% |
| `NULL_CUSTOMER_ID` | 276 | 25,39% | 0,40% |
| `INVALID_AMOUNT` | 275 | 25,30% | 0,39% |
| `NULL_TRANSACTION_ID` | 249 | 22,91% | 0,36% |

### Análise dos Motivos de Rejeição:
- **`TRANSACTION_STATUS_INVALID`**: Ocorrências com `transaction_status = 'unknown'`, fora do domínio esperado (`approved`, `declined`, `pending`, `refunded`). 
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=154 | transaction_amount=120.57 | transaction_status=unknown | customer_id=149`
  - *Risco técnico:* Compromete relatórios financeiros, indicadores de conversão e fluxos de auditoria devido à ambiguidade do estado da transação.
- **`NULL_CUSTOMER_ID`**: Transações onde o campo `customer_id` é nulo.
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=9 | transaction_amount=327.25 | transaction_status=approved | customer_id=NULL`
  - *Risco técnico:* Impossibilita o vínculo relacional com a tabela `silver.customers`, quebrando análises de comportamento de clientes, LTV e segmentação.
- **`INVALID_AMOUNT`**: Transações com `transaction_amount <= 0`.
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=43 | transaction_amount=0.00 | transaction_status=declined | customer_id=1469`
  - *Risco técnico:* Distorce métricas financeiras agregadas (como GMV e volume total processado) e invalida cálculos de taxas.
- **`NULL_TRANSACTION_ID`**: Transações com `transaction_id` nulo.
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=NULL | transaction_amount=1180.81 | transaction_status=approved | customer_id=1785`
  - *Risco técnico:* Impede a identificação única da transação e inviabiliza a deduplicação e o rastreamento individual no sistema.

## 4. Correções Silenciosas na Camada Silver

Resumo das anomalias tratadas automaticamente pela camada Silver:
- **`case_whitespace`** (Padronização de caixa/espaços): 201 ocorrências (0,29% da Bronze). *Exemplo:* `source_file=transactions_2026-01-01.jsonl | transaction_id=57 | merchant_city="GOIÂNIA"`
- **`email_format`** (Padronização de e-mail): 236 ocorrências (0,34% da Bronze). *Exemplo:* `source_file=transactions_2026-01-01.jsonl | transaction_id=402 | customer_email=" FELIPE.MENDES.0592@EXAMPLE.COM "`
- **`region_mismatch`** (Região divergente da UF corrigida via `state_region`): 242 ocorrências (0,35% da Bronze). *Exemplo:* `source_file=transactions_2026-01-01.jsonl | transaction_id=49 | merchant_state=SP veio merchant_region="Nordeste" (corrigido para "sudeste")`
- **`invalid_payment_type`** (`payment_method_type` inválido recuperado via `payment_methods`): 270 ocorrências (0,39% da Bronze). *Exemplo:* `source_file=transactions_2026-01-01.jsonl | transaction_id=89 | payment_method_id=1 veio payment_method_type="debit" (recuperado como "pix")`

### Alerta Técnico:
Apesar de resolvidas de forma transparente na Silver, essas correções silenciosas revelam problemas estruturais na origem. Depender de heurísticas e tabelas auxiliares para corrigir dados sujos mascara inconsistências que podem gerar falhas críticas caso surjam novos registros (como um `payment_method_id` ainda não cadastrado) ou divergências de negócio não mapeadas.

## 5. Padrão Temporal por Arquivo (`source_file`)
- **Total de arquivos ingeridos na Bronze:** 45
- **Arquivos com pelo menos 1 rejeição:** 45 de 45 (100%)
- **Métrica de rejeições por arquivo:** Média de 24.16 | Mínimo de 10 | Máximo de 34
- **Top 5 arquivos com mais rejeições:**
  1. `transactions_2026-02-09.jsonl`: 34 rejeições em 1.748 linhas (1,95%)
  2. `transactions_2026-01-08.jsonl`: 33 rejeições em 1.729 linhas (1,91%)
  3. `transactions_2026-01-17.jsonl`: 32 rejeições em 1.704 linhas (1,88%)
  4. `transactions_2026-01-28.jsonl`: 32 rejeições em 1.730 linhas (1,85%)
  5. `transactions_2026-01-16.jsonl`: 30 rejeições em 1.611 linhas (1,86%)

O fato de todos os 45 arquivos apresentarem rejeições, com uma média constante e sem grandes picos isolados, comprova que os erros de preenchimento e formatação são contínuos e intrínsecos ao processo gerador dos arquivos JSONL.

## 6. Recomendações Priorizadas para o Time de Origem
1. **[Alta] Implementação de Contrato de Dados (Data Contract) e Validação de Schema:**
   Exigir a validação estrita antes da geração dos arquivos JSONL, impedindo a emissão de registros com `transaction_id` nulo, `customer_id` nulo ou `transaction_amount <= 0`.
2. **[Alta] Validação de Domínio para o Status da Transação:**
   Corrigir o sistema gerador para restringir o campo `transaction_status` estritamente ao domínio válido (`approved`, `declined`, `pending`, `refunded`), eliminando a geração do valor `'unknown'`.
3. **[Média] Normalização de Formatação na Origem:**
   Aplicar rotinas de limpeza (`TRIM`, padronização de caixa para e-mails e cidades, e consistência entre UF e região) diretamente na aplicação geradora, reduzindo a necessidade de correções silenciosas na camada Silver.
4. **[Média] Sincronização de Tipos de Pagamento:**
   Garantir que o `payment_method_type` enviado nos eventos esteja estritamente alinhado com o cadastro oficial de `payment_methods`, evitando divergências que exijam cruzamentos corretivos na ingestão.
