# PayFlow Data Pipeline

Pipeline de dados ponta a ponta para processamento e análise de transações de pagamento, desenvolvido com foco em boas práticas de engenharia de dados, modelagem relacional, modelagem dimensional, processamento incremental e integração segura com IA Generativa.

O projeto simula um cenário de pagamentos no qual dados transacionais chegam em lotes diários no formato JSONL, são ingeridos em uma camada Bronze, tratados e normalizados na Silver e transformados em um modelo dimensional na Gold para consumo analítico. Ao final do fluxo, uma camada opcional de IA utiliza a API do Google Gemini para diagnosticar a quarentena de qualidade de dados (Silver) e responder perguntas de negócio em linguagem natural via Text-to-SQL sobre a camada Gold.

> O gerador de dados sintéticos possui documentação própria e não é detalhado neste README.

---

## Visão geral

```text
Gerador de dados sintéticos
        ↓
Arquivos JSONL diários
        ↓
Ingestão incremental
        ↓
Bronze
(raw / desnormalizada)
        ↓
Transformação incremental
        ↓
Silver
(limpa / confiável / normalizada + quarentena)
        ↓
Transformação incremental
        ↓
Gold
(modelo dimensional)
        ↓
SQL analítico + Pandas + Matplotlib ──→ Gráficos e insights (.png)
        ↓
AI Assistant (Gemini / leitura agregada e usuário read-only na Gold)
        ├──→ Diagnóstico de qualidade da quarentena (quarantine_report.md)
        └──→ Assistente Text-to-SQL em lote na Gold (answers/*.md)
```

O pipeline foi construído para que cada camada tenha uma responsabilidade clara:

- **Bronze:** preserva o dado recebido, incluindo inconsistências de qualidade.
- **Silver:** limpa, valida, rejeita registros inválidos e organiza os dados em um modelo relacional normalizado (Híbrido Python + SQL).
- **Gold:** reorganiza os dados de acordo com necessidades analíticas, utilizando um modelo dimensional.
- **Analytics:** executa consultas agregadas diretamente no PostgreSQL e utiliza Python apenas para consumo e visualização.
- **AI Assistant:** adiciona uma camada opcional de IA Generativa para gerar pareceres técnicos sobre a qualidade dos dados da quarentena (Bronze → Silver) e responder perguntas analíticas sobre o modelo dimensional (Gold) usando acesso restrito somente-leitura.

---

## Tecnologias

- Python
- PostgreSQL
- SQL
- psycopg
- Pandas
- Matplotlib
- python-dotenv
- Google Gemini (`google-genai`)
- Git / GitHub
- Docker

---

## Dados de origem

O projeto utiliza um gerador próprio de dados sintéticos que produz arquivos JSONL diários contendo transações de pagamento e snapshots desnormalizados de:

- clientes;
- merchants;
- métodos de pagamento.

Foram gerados **45 arquivos diários**, totalizando **69.718 registros físicos** na Bronze.

O gerador também introduz propositalmente alguns problemas de qualidade, como:

- diferenças de caixa e espaços em campos textuais;
- e-mails inconsistentes;
- regiões incompatíveis com o estado;
- valores de transação inválidos;
- IDs nulos;
- status fora do domínio esperado;
- métodos de pagamento inválidos;
- duplicatas exatas.

Esses problemas são mantidos na Bronze e tratados apenas na transformação para Silver.

---

## Arquitetura Medallion

### Bronze

A Bronze representa o dado bruto recebido do sistema de origem.

A tabela principal é:

```text
bronze.transactions_raw
```

Além dos campos de negócio, são adicionados dois metadados técnicos:

- `source_file`: arquivo JSONL de origem;
- `ingested_at`: momento da ingestão.

A Bronze não possui regras de qualidade como `PRIMARY KEY`, `UNIQUE`, `CHECK` ou `NOT NULL`, pois seu objetivo é preservar o dado recebido.

### Incrementalidade da ingestão

A ingestão é incremental por arquivo.

A tabela:

```text
pipeline.processed_files
```

registra quais arquivos já foram carregados para a Bronze.

Cada arquivo é processado dentro de sua própria transação no PostgreSQL. O arquivo só é marcado como processado depois que todas as linhas foram inseridas com sucesso.

Assim, uma nova execução ignora arquivos já carregados e processa apenas novos lotes.

---

## Silver

A Silver contém dados limpos, confiáveis e organizados em um modelo relacional normalizado.

### Modelo relacional

![Modelo relacional da Silver](payflow_mer.png)


Principais tabelas:

```text
silver.customers
silver.merchants
silver.payment_methods
silver.transactions
silver.rejected_transactions
```

Também existe uma tabela auxiliar de estados e regiões utilizada para corrigir inconsistências geográficas.

### Regras de tratamento

Entre as transformações realizadas estão:

- normalização de caixa e espaços;
- padronização de e-mails;
- reconstrução da região a partir do estado;
- correção de tipos de método de pagamento a partir de ocorrências válidas;
- remoção lógica de duplicatas de transação;
- rejeição de transações com:
  - valor menor ou igual a zero;
  - `transaction_id` nulo;
  - `customer_id` nulo;
  - `transaction_status` inválido.

Transações inválidas não são apagadas da Bronze. Elas são registradas em:

```text
silver.rejected_transactions
```

### Resultado da primeira carga

A primeira transformação Bronze → Silver produziu:

| Resultado | Quantidade |
|---|---:|
| Transações válidas | 68.512 |
| Transações rejeitadas | 1.087 |
| Clientes | 2.000 |
| Merchants | 250 |
| Métodos de pagamento | 8 |
| Duplicatas físicas identificadas | 119 |

Os números são consistentes com os **69.718 registros físicos** armazenados na Bronze.

### Incrementalidade da Silver

A transformação Silver também é incremental por arquivo e adota uma arquitetura híbrida (**Python + SQL**) dentro de uma única transação no PostgreSQL:

1. `transformation/load_silver.py` identifica os arquivos pendentes por diferença de conjuntos (`set`) com `pipeline.silver_processed_files` e carrega `silver.state_region` em um dicionário (`dict`).
2. `transformation/validator.py` valida linha a linha os domínios permitidos (`transaction_status`, `customer_status`, `merchant_status`, `payment_method_type`, `merchant_category`) usando conjuntos (`set`), normaliza textos e e-mails, resolve regiões via `dict` e define eventuais motivos de rejeição.
3. Registros inválidos são gravados em `silver.rejected_transactions`, enquanto os registros normalizados alimentam a tabela temporária `current_silver_batch` para que `sql/05_CTE_insert_silver_tables.sql` execute a deduplicação com CTEs e Window Functions (`ROW_NUMBER`) e a carga final com `ON CONFLICT DO NOTHING`.

O arquivo só é marcado como processado em `pipeline.silver_processed_files` ao final da transação.

---

## Gold

A Gold utiliza um modelo dimensional voltado para consultas analíticas.

### Modelo dimensional

![Modelo dimensional da Gold](modelo_dimensional.png)


O grão da fato é:

> **1 linha em `gold.fact_transaction` representa 1 transação válida da Silver.**

O modelo é composto por:

```text
gold.fact_transaction
gold.dim_datetime
gold.dim_payment
gold.dim_merchant
gold.dim_location
```

### Dimensões

**`dim_datetime`**

Possui grão horário. Cada linha representa uma hora específica de uma data específica.

Exemplos de atributos:

- hora;
- dia;
- mês;
- ano;
- dia da semana;
- trimestre;
- semestre.

**`dim_payment`**

Representa métodos de pagamento e seus atributos:

- nome;
- tipo;
- bandeira.

**`dim_merchant`**

Contém atributos analíticos dos merchants:

- nome;
- categoria;
- status.

**`dim_location`**

É utilizada em dois papéis diferentes pela tabela fato:

- localização do cliente;
- localização do merchant.

Isso permite análises cruzando origem e destino regional das transações sem duplicar a dimensão.

### Fato

A `fact_transaction` armazena:

- chave da transação;
- chaves das dimensões;
- `customer_id`;
- status da transação;
- status do cliente;
- valor da transação.

Após a primeira carga:

```text
gold.fact_transaction = 68.512 registros
```

O valor é igual ao total de transações válidas da Silver, respeitando o grão definido.

### Incrementalidade da Gold

Na Gold, a incrementalidade é baseada no próprio identificador da transação.

Uma transação entra no batch apenas quando existe na Silver e ainda não existe em:

```text
gold.fact_transaction
```

As dimensões utilizam suas chaves naturais/business keys com `ON CONFLICT DO NOTHING`, evitando duplicação.

Assim, cada camada utiliza um mecanismo de incrementalidade adequado ao seu contexto:

```text
JSONL → Bronze    : source_file
Bronze → Silver   : source_file processado
Silver → Gold     : transaction_id
```

---

## Analytics

A camada `analytics/` demonstra o consumo efetivo do modelo dimensional.

As agregações são executadas em SQL diretamente no PostgreSQL. O Python recebe apenas os resultados agregados em DataFrames e utiliza Matplotlib para gerar as visualizações.

```text
Gold / PostgreSQL
        ↓
Consultas SQL
        ↓
Pandas DataFrame
        ↓
Matplotlib
        ↓
PNG
```

Consultas implementadas:

```text
analytics/queries/
├── transactions_by_hour.sql
├── approval_rate_by_payment.sql
├── merchant_category_metrics.sql
├── transactions_by_region.sql
└── refund_rate_by_category.sql
```

As análises permitem observar, entre outros aspectos:

- concentração de transações ao longo do dia, com maior volume no período da noite;
- diferenças de taxa de aprovação entre Pix, débito e crédito;
- diferenças relevantes de ticket médio entre categorias de merchant;
- comportamento regional entre clientes e merchants;
- variação da taxa de refund entre categorias.

### Exemplos de saída

#### Transações por hora

![Transações por hora](analytics/outputs/transactions_by_hour.png)

#### Taxa de aprovação por tipo de pagamento

![Taxa de aprovação por tipo de pagamento](analytics/outputs/approval_rate_by_payment.png)

#### Ticket médio por categoria de merchant

![Ticket médio por categoria de merchant](analytics/outputs/merchant_category_metrics.png)

#### Região do cliente x região do merchant

![Região do cliente x região do merchant](analytics/outputs/transactions_by_region.png)

#### Taxa de refund por categoria de merchant

![Taxa de refund por categoria de merchant](analytics/outputs/refund_rate_by_category.png)

---

## AI Assistant (IA Generativa)

A pasta `ai_assistant/` adiciona duas aplicações práticas de IA Generativa conectadas diretamente ao PostgreSQL do projeto via API oficial do Google Gemini (`google-genai`).

### 1. Diagnóstico Inteligente da Quarentena (`quarantine_analyzer.py`)

Em vez de enviar tabelas brutas para a LLM, consultas SQL somente-leitura agregam os indicadores no PostgreSQL e montam um dossiê resumido contendo:

- **Funil Geral (Bronze → Silver):** registros físicos, válidos, rejeitados e duplicatas removidas;
- **Rejeições (`silver.rejected_transactions`):** contagem por `rejection_reason` com 1 exemplo real coletado na Bronze por motivo;
- **Correções Silenciosas:** ocorrências higienizadas ou corrigidas automaticamente na Silver (`case_whitespace`, `email_format`, `region_mismatch` via `silver.state_region` e `invalid_payment_type` via `silver.payment_methods`);
- **Distribuição Temporal por `source_file`:** estatísticas por lote diário e Top 5 arquivos com maior volume de rejeições.

O Gemini analisa esse dossiê com as instruções de `ai_assistant/prompts/quarantine_system.txt` e gera um relatório técnico em:

```text
ai_assistant/outputs/quarantine_report.md
```

### 2. Assistente Text-to-SQL na Camada Gold (`gold_text_to_sql.py`)

Demonstra na prática o valor do modelo dimensional limpo como base para agentes de IA. O script lê perguntas de negócio em arquivos `.txt` da pasta `ai_assistant/questions/` e executa o seguinte fluxo por pergunta:

```text
Pergunta (.txt)
        ↓
Chamada 1 (Gemini + contexto semântico da Gold) → Query SQL
        ↓
Validação de segurança no Python (SELECT/WITH apenas)
        ↓
Execução no PostgreSQL como usuário read-only (payflow_ai_reader)
  ├── se houver erro na query → 1 tentativa automática de autocorreção
  └── sucesso → tabela de resultado
        ↓
Chamada 2 (Gemini + pergunta + SQL + resultado) → Resposta executiva (pt-BR)
        ↓
Exibição no terminal + arquivo auditável em outputs/answers/*.md
```

Cada resposta salva em `ai_assistant/outputs/answers/` registra a pergunta original, o SQL gerado, os dados retornados pelo banco e a interpretação executiva final.

### Segurança e governança para acesso da IA

- **Role sem login no SQL:** `sql/10_create_ai_readonly_role.sql` cria a role `gold_readonly` com `USAGE` e `SELECT` **exclusivamente no schema `gold`** (sem senhas hardcoded no SQL).
- **Credencial separada via `.env`:** o `run_pipeline.py` provisiona o usuário `POSTGRES_AI_USER` (`payflow_ai_reader`) com `POSTGRES_AI_PASSWORD` do `.env`, herdando `gold_readonly`.
- **Isolamento de PII:** tabelas com dados pessoais na Silver (`silver.customers`), além das camadas `bronze` e `pipeline`, são inacessíveis para o assistente.
- **Guardrails no Python:** bloqueio de comandos DML/DDL e múltiplos statements, restrição explícita de acesso a schemas fora da `gold`, `statement_timeout` de 5 segundos e limite de retorno de 50 linhas.
- **Execução resiliente e opcional:** se `GEMINI_API_KEY` não estiver configurada, o pipeline pula as etapas de IA sinalizando no terminal; em caso de instabilidade externa na API, a carga de dados já realizada não é afetada.

---

## Estrutura do projeto

Uma visão simplificada da organização:

```text
payflow/
├── generator/
│   └── README.md
│
├── ingestion/
│   └── ...
│
├── transformation/
│   ├── __init__.py
│   ├── validator.py
│   └── load_silver.py
│
├── sql/
│   ├── ...
│   └── 10_create_ai_readonly_role.sql
│
├── analytics/
│   ├── queries/
│   │   ├── transactions_by_hour.sql
│   │   ├── approval_rate_by_payment.sql
│   │   ├── merchant_category_metrics.sql
│   │   ├── transactions_by_region.sql
│   │   └── refund_rate_by_category.sql
│   │
│   ├── outputs/
│   │   └── *.png
│   │
│   └── run_analysis.py
│
├── ai_assistant/
│   ├── prompts/
│   │   ├── quarantine_system.txt
│   │   ├── gold_schema_context.txt
│   │   ├── text_to_sql_system.txt
│   │   └── sql_answer_system.txt
│   │
│   ├── queries/
│   │   ├── funnel_metrics.sql
│   │   ├── rejection_summary.sql
│   │   ├── rejection_examples.sql
│   │   ├── silent_corrections_counts.sql
│   │   ├── silent_corrections_examples.sql
│   │   ├── temporal_stats.sql
│   │   └── temporal_top_files.sql
│   │
│   ├── questions/
│   │   └── *.txt
│   │
│   ├── outputs/
│   │   ├── quarantine_report.md
│   │   └── answers/
│   │       └── *.md
│   │
│   ├── llm_client.py
│   ├── quarantine_analyzer.py
│   └── gold_text_to_sql.py
│
├── docker-compose.yml
├── run_pipeline.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Configuração e execução

O projeto utiliza **Docker para executar o PostgreSQL**, portanto não é necessário ter PostgreSQL instalado localmente.

### Pré-requisitos

- Python 3 (3.11+ recomendado)
- Docker / Docker Compose
- Git
- Chave de API do Google AI Studio *(opcional — necessária apenas para executar os recursos de IA)*

### 1. Instalar as dependências Python

As dependências estão definidas em `requirements.txt`:

```text
psycopg[binary]
python-dotenv
pandas
matplotlib
google-genai
```

Instale com:

```bash
pip install -r requirements.txt
```

### 2. Configurar as variáveis de ambiente

O arquivo `.env.example` contém o modelo das variáveis necessárias.

Crie uma cópia chamada `.env` na raiz do projeto e preencha os valores desejados:

```env
POSTGRES_HOST=localhost
POSTGRES_PORT=5433
POSTGRES_DB=payflow
POSTGRES_USER=postgres
POSTGRES_PASSWORD=sua_senha

POSTGRES_AI_USER=payflow_ai_reader
POSTGRES_AI_PASSWORD=sua_senha_ai

GEMINI_API_KEY=sua_chave_google_ai_studio
GEMINI_MODEL=gemini-3.5-flash-lite
```

No PowerShell, a cópia pode ser feita com:

```powershell
Copy-Item .env.example .env
```

O `.env` é utilizado pelo Docker para configurar o PostgreSQL e pelos scripts Python para conexão com o banco (usuário principal e usuário read-only da IA) e autenticação no Gemini. Caso queira executar apenas o pipeline de dados sem IA, basta deixar `GEMINI_API_KEY` vazia.

> O arquivo `.env` contém credenciais locais e não deve ser versionado. O `.env.example` permanece no repositório apenas como referência.

### 3. Executar o pipeline

Na raiz do projeto, execute:

```bash
python run_pipeline.py
```

O script automatiza o fluxo principal:

```text
Docker / PostgreSQL
        ↓
criação dos schemas, tabelas, índices e usuário read-only da IA
        ↓
geração dos arquivos JSONL
        ↓
ingestão incremental → Bronze
        ↓
transformação incremental → Silver
        ↓
transformação incremental → Gold
        ↓
consultas analíticas e geração dos gráficos
        ↓
análise da quarentena com IA (se GEMINI_API_KEY configurada)
        ↓
prompt interativo opcional para perguntas Text-to-SQL na Gold [s/N]
```

O PostgreSQL é executado em um container Docker e o banco `payflow` é criado a partir das configurações do `.env`.

Os dados gerados são gravados em:

```text
data/incoming/
```

Os gráficos produzidos ao final do pipeline são salvos em `analytics/outputs/`, e as saídas geradas pela IA são gravadas em `ai_assistant/outputs/`.

### Execução manual das análises e do módulo de IA

Caso o banco já esteja carregado e seja necessário executar etapas específicas isoladamente:

```bash
# Gerar os gráficos da camada Gold
python analytics/run_analysis.py

# Inspecionar o dossiê da quarentena sem chamar a API do Gemini
python ai_assistant/quarantine_analyzer.py --dry-run

# Gerar o relatório da quarentena com IA
python ai_assistant/quarantine_analyzer.py

# Inspecionar perguntas e contexto Text-to-SQL sem chamar a API
python ai_assistant/gold_text_to_sql.py --dry-run

# Executar apenas uma pergunta específica na Gold
python ai_assistant/gold_text_to_sql.py --file 02_transacoes_mesmo_estado_vs_diferente.txt

# Executar em lote todas as perguntas de ai_assistant/questions/
python ai_assistant/gold_text_to_sql.py
```

### Docker

O container também pode ser iniciado manualmente com:

```bash
docker compose up -d
```

Para verificar o estado:

```bash
docker compose ps
```

Para visualizar os logs do PostgreSQL:

```bash
docker compose logs postgres
```

Para parar os containers sem apagar os dados:

```bash
docker compose down
```

---

## Decisões de projeto

Algumas decisões foram tomadas deliberadamente para manter o projeto simples, coerente e próximo de um pipeline real:

- o dado bruto não é corrigido na Bronze;
- rejeições são rastreadas em vez de apagadas;
- Bronze e Silver possuem controle explícito de arquivos processados;
- a Gold usa o próprio grão da fato para identificar novas transações;
- a Silver utiliza modelagem relacional normalizada;
- a validação estrutural na ingestão e a checagem de domínios linha a linha na Silver usam conjuntos (`set`) e dicionários (`dict`) em Python, enquanto deduplicação (`ROW_NUMBER`) e integridade relacional (`ON CONFLICT`) permanecem no SQL;
- a Gold utiliza modelagem dimensional voltada a consumo analítico;
- agregações analíticas são executadas no PostgreSQL, evitando mover dados desnecessariamente para Python — inclusive na geração do dossiê enviado à LLM;
- credenciais são separadas do código por variáveis de ambiente (separando a role de permissão `gold_readonly` em SQL das senhas no `.env`);
- o assistente Text-to-SQL acessa exclusivamente a camada Gold por meio de usuário read-only e validação defensiva de queries, isolando dados sensíveis (PII) da Silver;
- a camada de IA é desacoplada e opcional, garantindo que falhas externas de API não comprometam o carregamento das camadas de dados.

---

## Objetivo do projeto

O PayFlow foi desenvolvido como um projeto de estudo e portfólio em Engenharia de Dados.

O objetivo não é reproduzir uma plataforma de pagamentos em escala de produção, mas demonstrar de forma prática conceitos como:

- ingestão de dados em lotes;
- processamento incremental;
- qualidade de dados;
- transações no PostgreSQL;
- arquitetura Medallion;
- modelagem relacional;
- modelagem dimensional;
- SQL analítico;
- consumo de dados com Python;
- observabilidade e diagnóstico de Data Quality com LLMs;
- Text-to-SQL seguro e governança de acesso para IA sobre Star Schema;
- versionamento de código e scripts de banco de dados.