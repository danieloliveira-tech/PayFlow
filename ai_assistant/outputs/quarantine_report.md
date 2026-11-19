# Relatório de Qualidade de Dados — Quarentena PayFlow

> Gerado automaticamente em **2026-11-19 17:34:43** | Modelo: **`gemini-3.5-flash-lite`**

## 1. Resumo Executivo
O pipeline PayFlow apresenta uma taxa de aproveitamento geral de 98.27% (`silver.transactions`), com um volume total de 68,512 transações válidas carregadas a partir de 69,718 registros físicos na camada `bronze.transactions_raw`. As transações rejeitadas somam 1,087 registros (1.56%), enquanto 119 duplicatas exatas (0.17%) foram absorvidas e deduplicadas pela Silver. O comportamento de falha é contínuo e crônico, manifestando-se de forma uniforme em 100% dos arquivos ingeridos (45 de 45 arquivos contêm rejeições), o que evidencia um problema sistêmico e recorrente na origem geradora dos arquivos JSONL.

## 2. Funil de Qualidade (Bronze -> Silver)

| Etapa / Categoria | Quantidade | Percentual sobre o total da Bronze |
| :--- | :--- | :--- |
| **Total de Registros Físicos** (`bronze.transactions_raw`) | 69,718 | 100.00% |
| **Transações Válidas** (`silver.transactions`) | 68,512 | 98.27% |
| **Transações Rejeitadas** (`silver.rejected_transactions`) | 1,087 | 1.56% |
| **Duplicatas Exatas Absorvidas** | 119 | 0.17% |

## 3. Diagnóstico da Quarentena (`silver.rejected_transactions`)

| Motivo de Rejeição (`rejection_reason`) | Quantidade | Participação (%) sobre Rejeições | Percentual sobre a Bronze |
| :--- | :--- | :--- | :--- |
| `TRANSACTION_STATUS_INVALID` | 287 | 26.40% | 0.41% |
| `NULL_CUSTOMER_ID` | 276 | 25.39% | 0.40% |
| `INVALID_AMOUNT` | 275 | 25.30% | 0.39% |
| `NULL_TRANSACTION_ID` | 249 | 22.91% | 0.36% |

### Análise dos Motivos de Rejeição:
- **`TRANSACTION_STATUS_INVALID`**: Representa 287 ocorrências (26.40% das rejeições).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=154 | transaction_amount=120.57 | transaction_status=unknown | customer_id=149`
  - *Risco técnico:* O status `unknown` foge ao domínio esperado (`approved`, `declined`, `pending`, `refunded`), corrompendo regras de negócio, auditorias financeiras e painéis de conversão.
- **`NULL_CUSTOMER_ID`**: Representa 276 ocorrências (25.39% das rejeições).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=9 | transaction_amount=327.25 | transaction_status=approved | customer_id=NULL`
  - *Risco técnico:* A ausência do identificador do cliente impossibilita o vínculo referencial com a tabela `silver.customers`, quebrando análises comportamentais e dimensionais por cliente.
- **`INVALID_AMOUNT`**: Representa 275 ocorrências (25.30% das rejeições).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=43 | transaction_amount=0.00 | transaction_status=declined | customer_id=1469`
  - *Risco técnico:* Valores menores ou iguais a zero (`transaction_amount <= 0`) distorcem métricas de volume financeiro, faturamento e volumetria de pagamentos.
- **`NULL_TRANSACTION_ID`**: Representa 249 ocorrências (22.91% das rejeições).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=NULL | transaction_amount=1180.81 | transaction_status=approved | customer_id=1785`
  - *Risco técnico:* A ausência de uma chave primária impede a unicidade da transação, inviabilizando processos de deduplicação e rastreabilidade ponta a ponta.

## 4. Correções Silenciosas na Camada Silver

| Anomalia Corrigida | Quantidade | Percentual sobre a Bronze |
| :--- | :--- | :--- |
| `case_whitespace` (Caixa/Espaços) | 201 | 0.29% |
| `email_format` (Formato de E-mail) | 236 | 0.34% |
| `region_mismatch` (Região vs UF) | 242 | 0.35% |
| `invalid_payment_type` (Método de Pagamento) | 270 | 0.39% |

### Exemplos Reais Observados na Bronze:
- **`case_whitespace`**: `source_file=transactions_2026-01-01.jsonl | transaction_id=57 | merchant_city="GOIÂNIA"`
- **`email_format`**: `source_file=transactions_2026-01-01.jsonl | transaction_id=402 | customer_email=" FELIPE.MENDES.0592@EXAMPLE.COM "`
- **`region_mismatch`**: `source_file=transactions_2026-01-01.jsonl | transaction_id=49 | merchant_state=SP veio merchant_region="Nordeste"` (corrigido para "sudeste")
- **`invalid_payment_type`**: `source_file=transactions_2026-01-01.jsonl | transaction_id=89 | payment_method_id=1 veio payment_method_type="debit"` (recuperado como "pix")

### Alerta sobre Correções Silenciosas:
Embora a camada Silver consiga tratar essas anomalias automaticamente através de funções de string, cruzamentos (`JOIN`) com `silver.state_region` e `silver.payment_methods`, essas correções sinalizam sujeira crônica na origem. Depender de heurísticas e tabelas auxiliares esconde falhas estruturais do sistema gerador e apresenta riscos críticos caso surjam novos registros com chaves (`payment_method_id`) ainda não cadastradas nas tabelas de referência.

## 5. Padrão Temporal por Arquivo (`source_file`)
- **Total de arquivos ingeridos na Bronze:** 45 arquivos.
- **Incidência de falhas:** 45 de 45 arquivos apresentam pelo menos 1 rejeição (100% dos lotes afetados).
- **Métrica de rejeições por arquivo:** Média de 24.16 | Mínimo = 10 | Máximo = 34.
- **Top 5 arquivos com mais rejeições:**
  1. `transactions_2026-02-09.jsonl`: 34 rejeições em 1,748 linhas (1.95%)
  2. `transactions_2026-01-08.jsonl`: 33 rejeições em 1,729 linhas (1.91%)
  3. `transactions_2026-01-17.jsonl`: 32 rejeições em 1,704 linhas (1.88%)
  4. `transactions_2026-01-28.jsonl`: 32 rejeições em 1,730 linhas (1.85%)
  5. `transactions_2026-01-16.jsonl`: 30 rejeições em 1,611 linhas (1.86%)

O padrão temporal confirma que os erros não são pontuais ou causados por incidentes isolados de infraestrutura, mas sim uma falha contínua distribuída de maneira homogênea em todos os arquivos diários gerados pelo sistema de origem.

## 6. Recomendações Priorizadas para o Time de Origem
1. **[Alta Prioridade] Implementação de Contrato de Dados (Data Contract) e Validação de Schema:**
   Exigir a validação estrita dos campos obrigatórios (`transaction_id` e `customer_id`) antes da serialização para o formato JSONL, impedindo a geração de valores nulos nestas chaves.
2. **[Alta Prioridade] Validação de Domínio para Status e Valores:**
   Garantir no sistema gerador que o campo `transaction_status` pertença estritamente ao domínio esperado (`approved`, `declined`, `pending`, `refunded`), eliminando o valor `unknown`. Validar também que `transaction_amount` seja estritamente maior que zero (`> 0`).
3. **[Média Prioridade] Sanitização de Inputs Textuais na Aplicação:**
   Aplicar rotinas de limpeza (`TRIM`, padronização de maiúsculas/minúsculas) na camada de software para prevenir o envio de e-mails com espaços/caixas incorretas (`email_format`) e inconsistências de espaçamento e caixa em cidades e textos (`case_whitespace`).
4. **[Baixa Prioridade] Sincronização de Metadados Regionais e de Pagamento:**
   Revisar as regras de negócio do sistema gerador para assegurar a consistência entre a UF do cliente/merchant e a região informada (`region_mismatch`), bem como garantir o mapeamento correto entre `payment_method_id` e `payment_method_type` (`invalid_payment_type`), evitando sobrecarga de processamento por heurísticas de correção na camada Silver.
