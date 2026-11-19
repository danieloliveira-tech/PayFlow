# Relatório de Qualidade de Dados — Quarentena PayFlow

> Gerado automaticamente em **2026-11-19 16:46:10** | Modelo: **`gemini-3.5-flash-lite`**

## 1. Resumo Executivo
O pipeline PayFlow apresenta uma taxa de aproveitamento geral de 98.27% (`silver.transactions`), processando 68.512 transações válidas a partir de um total de 69.718 registros físicos na camada Bronze (`bronze.transactions_raw`). O volume de transações rejeitadas e enviadas para a quarentena (`silver.rejected_transactions`) é de 1.087 registros (1.56%), enquanto as duplicatas exatas absorvidas pela Silver totalizam 119 registros (0.17%). Os problemas de qualidade não são pontuais, pois todos os 45 arquivos ingeridos na Bronze registraram pelo menos uma falha, indicando um comportamento crônico e sistêmico na origem dos dados.

## 2. Funil de Qualidade (Bronze -> Silver)

| Etapa / Categoria | Quantidade | Percentual sobre o total da Bronze |
| :--- | :--- | :--- |
| **Total de Registros Físicos (`bronze.transactions_raw`)** | 69.718 | 100.00% |
| **Transações Válidas Carregadas (`silver.transactions`)** | 68.512 | 98.27% |
| **Transações Rejeitadas (`silver.rejected_transactions`)** | 1.087 | 1.56% |
| **Duplicatas Exatas Absorvidas pela Silver** | 119 | 0.17% |

## 3. Diagnóstico da Quarentena (`silver.rejected_transactions`)

| Motivo da Rejeição (`rejection_reason`) | Quantidade | Participação nas Rejeições (%) | Percentual sobre a Bronze (%) |
| :--- | :--- | :--- | :--- |
| `TRANSACTION_STATUS_INVALID` | 287 | 26.40% | 0.41% |
| `NULL_CUSTOMER_ID` | 276 | 25.39% | 0.40% |
| `INVALID_AMOUNT` | 275 | 25.30% | 0.39% |
| `NULL_TRANSACTION_ID` | 249 | 22.91% | 0.36% |

### Análise dos Motivos de Rejeição:
- **`TRANSACTION_STATUS_INVALID`**: Ocorre quando o status difere do domínio esperado (`approved`, `declined`, `pending`, `refunded`). Exemplo observado: `source_file=transactions_2026-01-01.jsonl | transaction_id=154 | transaction_amount=120.57 | transaction_status=unknown | customer_id=149`. O risco técnico reside na quebra de lógica de negócios e relatórios financeiros que dependem de estados estritos.
- **`NULL_CUSTOMER_ID`**: Identificado quando o ID do cliente está nulo. Exemplo observado: `source_file=transactions_2026-01-01.jsonl | transaction_id=9 | transaction_amount=327.25 | transaction_status=approved | customer_id=NULL`. O risco técnico é a impossibilidade de realizar o vínculo com a tabela `silver.customers`, comprometendo análises de comportamento e perfil de cliente.
- **`INVALID_AMOUNT`**: Disparado quando o valor da transação é menor ou igual a zero (`transaction_amount <= 0`). Exemplo observado: `source_file=transactions_2026-01-01.jsonl | transaction_id=43 | transaction_amount=0.00 | transaction_status=declined | customer_id=1469`. O risco técnico afeta diretamente a precisão de métricas financeiras, volumetria e faturamento.
- **`NULL_TRANSACTION_ID`**: Ocorre quando o identificador da transação é nulo. Exemplo observado: `source_file=transactions_2026-01-01.jsonl | transaction_id=NULL | transaction_amount=1180.81 | transaction_status=approved | customer_id=1785`. O risco técnico impede a identificação única da transação e inviabiliza o processo de deduplicação na camada Silver.

## 4. Correções Silenciosas na Camada Silver
As correções silenciosas tratam anomalias que não impedem a carga, mas evidenciam problemas na origem:
- **`case_whitespace`**: 201 ocorrências (0.29% da Bronze). Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=57 | merchant_city="GOIÂNIA"`.
- **`email_format`**: 236 ocorrências (0.34% da Bronze). Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=402 | customer_email=" FELIPE.MENDES.0592@EXAMPLE.COM "`.
- **`region_mismatch`**: 242 ocorrências (0.35% da Bronze). Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=49 | merchant_state=SP veio merchant_region="Nordeste"` (corrigido para `"sudeste"`).
- **`invalid_payment_type`**: 270 ocorrências (0.39% da Bronze). Exemplo: `source_file=transactions_2026-01-01.jsonl | transaction_id=89 | payment_method_id=1 veio payment_method_type="debit"` (recuperado como `"pix"`).

**Alerta Técnico**: Embora essas anomalias sejam resolvidas automaticamente pela Silver, elas dependem de heurísticas e cruzamentos com tabelas auxiliares (como `silver.state_region` e `silver.payment_methods`). Manter essa correção apenas no lado do Data Warehouse mascara problemas de contrato de dados na origem e introduz riscos operacionais caso surjam novos IDs de pagamento ainda não cadastrados.

## 5. Padrão Temporal por Arquivo (`source_file`)
- Total de arquivos ingeridos na Bronze: 45
- Arquivos com pelo menos 1 rejeição: 45 de 45 (100% dos arquivos)
- Rejeições por arquivo: média = 24.16 | mínimo = 10 | máximo = 34
- **Top 5 arquivos com mais rejeições**:
  1. `transactions_2026-02-09.jsonl`: 34 rejeições em 1.748 linhas (1.95%)
  2. `transactions_2026-01-08.jsonl`: 33 rejeições em 1.729 linhas (1.91%)
  3. `transactions_2026-01-17.jsonl`: 32 rejeições em 1.704 linhas (1.88%)
  4. `transactions_2026-01-28.jsonl`: 32 rejeições em 1.730 linhas (1.85%)
  5. `transactions_2026-01-16.jsonl`: 30 rejeições em 1.611 linhas (1.86%)

O padrão temporal confirma que o problema é contínuo e estável ao longo de toda a janela de ingestão, sem concentração em uma data específica, reforçando a necessidade de uma correção estrutural no sistema gerador dos arquivos JSONL.

## 6. Recomendações Priorizadas para o Time de Origem

1. **[Alta] Implementação de Validação de Domínio e Nulos (Schema Validation)**:
   - Impedir a geração de registros com `transaction_id` ou `customer_id` nulos.
   - Validar restrições de domínio para `transaction_status`, permitindo apenas os valores esperados (`approved`, `declined`, `pending`, `refunded`) e bloqueando status inválidos como `unknown`.
   - Garantir que `transaction_amount` seja estritamente maior que zero (`> 0`).

2. **[Média] Normalização de Campos Textuais e E-mails na Aplicação**:
   - Aplicar rotinas de limpeza (`TRIM` e padronização de caixa) em campos textuais (como `merchant_city`) e em e-mails (`customer_email`) diretamente na origem, evitando o envio de espaços excedentes e caracteres em maiúsculo.

3. **[Média] Sincronização de Domínios Auxiliares (Métodos de Pagamento e Regiões)**:
   - Revisar a lógica de serialização do `payment_method_type` e do `payment_method_id` no sistema gerador para evitar divergências (ex.: `payment_method_id=1` gerando `payment_method_type="debit"` em vez de `"pix"`).
   - Assegurar consistência entre `merchant_state` e `merchant_region` na origem para evitar o envio de regiões divergentes.

4. **[Baixa] Definição de Contrato de Dados (Data Contract)**:
   - Formalizar um contrato de dados entre a Engenharia de Software e a Engenharia de Dados especificando os tipos, obrigatoriedade de campos e domínios aceitos nos arquivos JSONL diários.
