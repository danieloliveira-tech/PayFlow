# Relatório de Qualidade de Dados — Quarentena PayFlow

> Gerado automaticamente em **2026-11-19 15:58:44** | Modelo: **`gemini-3.5-flash-lite`**

## 1. Resumo Executivo
O pipeline PayFlow apresenta uma taxa de aproveitamento geral de 98.27% (68,512 transações válidas carregadas na camada Silver a partir de um total de 69,718 registros físicos na camada Bronze). As transações rejeitadas totalizam 1,56% (1,087 registros), enquanto duplicatas exatas representaram 0.17% (119 registros). O comportamento de falhas e inconsistências é estritamente contínuo e sistêmico entre os lotes, atingindo 100% dos arquivos ingeridos (45 de 45 arquivos contêm pelo menos uma rejeição), o que indica ausência de validações de contrato de dados na origem e falhas recorrentes no sistema gerador dos arquivos JSONL.

## 2. Funil de Qualidade (Bronze -> Silver)

| Etapa / Categoria | Quantidade | Percentual sobre o Total da Bronze |
| :--- | :--- | :--- |
| **Total de Registros (Bronze)** | 69,718 | 100.00% |
| **Transações Válidas (Silver)** | 68,512 | 98.27% |
| **Transações Rejeitadas (Quarentena)** | 1,087 | 1.56% |
| **Duplicatas Exatas Absorvidas** | 119 | 0.17% |

## 3. Diagnóstico da Quarentena (`silver.rejected_transactions`)

| Motivo de Rejeição (`rejection_reason`) | Quantidade | Participação nas Rejeições (%) | Participação sobre a Bronze (%) |
| :--- | :--- | :--- | :--- |
| **TRANSACTION_STATUS_INVALID** | 287 | 26.40% | 0.41% |
| **NULL_CUSTOMER_ID** | 276 | 25.39% | 0.40% |
| **INVALID_AMOUNT** | 275 | 25.30% | 0.39% |
| **NULL_TRANSACTION_ID** | 249 | 22.91% | 0.36% |

### Análise dos Motivos de Rejeição:
- **TRANSACTION_STATUS_INVALID**: 
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=154 | transaction_amount=120.57 | transaction_status=unknown | customer_id=149`
  - *Risco técnico:* O uso do status `'unknown'` fura o domínio esperado (`approved`, `declined`, `pending`, `refunded`), corrompendo métricas de volumetria e faturamento elegível.
- **NULL_CUSTOMER_ID**: 
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=9 | transaction_amount=327.25 | transaction_status=approved | customer_id=NULL`
  - *Risco técnico:* Impossibilita o vínculo relacional com a tabela `silver.customers`, quebrando análises de comportamento de clientes e enriquecimento de dados cadastrais.
- **INVALID_AMOUNT**: 
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=43 | transaction_amount=0.00 | transaction_status=declined | customer_id=1469`
  - *Risco técnico:* Valores menores ou iguais a zero (`<= 0`) comprometem indicadores financeiros, relatórios de GMV (Gross Merchandise Value) e o cálculo de taxas.
- **NULL_TRANSACTION_ID**: 
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=NULL | transaction_amount=1180.81 | transaction_status=refunded | customer_id=712`
  - *Risco técnico:* A ausência do identificador único impede a deduplicação adequada e invalida a rastreabilidade da transação no pipeline.

## 4. Correções Silenciosas na Camada Silver

As anomalias abaixo foram corrigidas automaticamente pela camada Silver, não gerando rejeição, mas evidenciando dados sujos na origem:

- **Padronização de caixa/espaços (`case_whitespace`)**: 201 ocorrências (0.29% da Bronze).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=57 | merchant_city="GOIÂNIA"`
- **Padronização de e-mail (`email_format`)**: 236 ocorrências (0.34% da Bronze).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=402 | customer_email=" FELIPE.MENDES.0592@EXAMPLE.COM "`
- **Região divergente da UF corrigida via `state_region` (`region_mismatch`)**: 242 ocorrências (0.35% da Bronze).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=49 | merchant_state=SP veio merchant_region="Nordeste" (corrigido para "sudeste")`
- **`payment_method_type` inválido recuperado via `payment_methods` (`invalid_payment_type`)**: 270 ocorrências (0.39% da Bronze).
  - *Exemplo real:* `source_file=transactions_2026-01-01.jsonl | transaction_id=89 | payment_method_id=1 veio payment_method_type="debit" (recuperado como "pix")`

### Alerta Técnico:
A dependência de correções silenciosas baseadas em heurísticas e tabelas auxiliares (`state_region`, `payment_methods`) mascara falhas estruturais do sistema de origem. Caso surja um novo `payment_method_id` não mapeado ou novos desvios de formato não cobertos, essas linhas passarão a falhar ou inserir dados incorretos, gerando débito técnico oculto.

## 5. Padrão Temporal por Arquivo (`source_file`)

- **Total de arquivos ingeridos na Bronze:** 45
- **Arquivos com pelo menos 1 rejeição:** 45 de 45 (100% dos arquivos)
- **Métrica de rejeições por arquivo:** Média de 24.16 | Mínimo de 10 | Máximo de 34
- **Top 5 arquivos com mais rejeições:**
  1. `transactions_2026-02-09.jsonl`: 34 rejeições em 1,748 linhas (1.95%)
  2. `transactions_2026-01-08.jsonl`: 33 rejeições em 1,729 linhas (1.91%)
  3. `transactions_2026-01-17.jsonl`: 32 rejeições em 1,704 linhas (1.88%)
  4. `transactions_2026-01-28.jsonl`: 32 rejeições em 1,730 linhas (1.85%)
  5. `transactions_2026-01-16.jsonl`: 30 rejeições em 1,611 linhas (1.86%)

O problema é estritamente contínuo e endêmico, distribuído uniformemente ao longo de todo o período analisado (45 arquivos), sem picos sazonais isolados, comprovando que o gerador de JSONLs opera sem validações consistentes de schema na origem.

## 6. Recomendações Priorizadas para o Time de Origem

1. **[Alta] Implementar Contrato de Dados (Schema Validation) na Origem**: 
   - Estabelecer checagens rígidas antes da serialização dos arquivos JSONL para impedir a exportação de registros com `transaction_id` nulo, `customer_id` nulo ou `transaction_amount <= 0`.
2. **[Alta] Validar o Domínio de Status de Transação**: 
   - Ajustar o sistema transacional para garantir que o campo `transaction_status` aceite apenas os valores previstos no domínio (`approved`, `declined`, `pending`, `refunded`), eliminando a emissão de status `'unknown'`.
3. **[Média] Sanitização de Textos e Formatação na Camada de Aplicação**: 
   - Aplicar rotinas de limpeza (`TRIM`, padronização de caixa para e-mails e strings textuais) diretamente na origem para evitar a necessidade de limpezas silenciosas (`case_whitespace` e `email_format`) na camada Silver.
4. **[Média] Revisão de Mapeamentos de Pagamento e Região**: 
   - Sincronizar as tabelas de domínio de métodos de pagamento e regiões/UFs na aplicação geradora para prevenir inconsistências como `region_mismatch` e `invalid_payment_type` antes que os dados sejam injetados no pipeline PayFlow.
