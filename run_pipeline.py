import os
import subprocess
import sys
import time
from pathlib import Path

import psycopg
from psycopg import sql as pg_sql
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent
SQL_DIR = PROJECT_ROOT / "sql"
DATA_INCOMING_DIR = PROJECT_ROOT / "data" / "incoming"

GENERATOR_SCRIPT = PROJECT_ROOT / "generator" / "generate.py"
INGESTION_SCRIPT = PROJECT_ROOT / "ingestion" / "ingestion.py"
SILVER_SCRIPT = PROJECT_ROOT / "transformation" / "load_silver.py"
ANALYTICS_SCRIPT = PROJECT_ROOT / "analytics" / "run_analysis.py"
AI_ANALYZER_SCRIPT = PROJECT_ROOT / "ai_assistant" / "quarantine_analyzer.py"
AI_TEXT_TO_SQL_SCRIPT = PROJECT_ROOT / "ai_assistant" / "gold_text_to_sql.py"
AI_QUESTIONS_DIR = PROJECT_ROOT / "ai_assistant" / "questions"

# Mantém os nomes atuais dos seus arquivos.
# 05 e 09 são scripts de carga, então rodam nas fases corretas do pipeline.
STRUCTURE_SQL_FILES = [
    "01_create_schemas.sql",
    "02_create_bronze_tables.sql",
    "03_create_pipeline_tables.sql",
    "04_create_silver_tables.sql",
    "06_insert_region_table.sql",
    "07_create_gold_tables.sql",
    "08_create_gold_index.sql",
    "10_create_ai_readonly_role.sql",
]

GOLD_LOAD_SQL = "09_load_gold.sql"

load_dotenv(PROJECT_ROOT / ".env")


def print_step(message):
    print(f"\n{'=' * 70}")
    print(message)
    print(f"{'=' * 70}")


def get_connection(*, autocommit=False):
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "payflow"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD"),
        autocommit=autocommit,
    )


def run_command(command, *, cwd=PROJECT_ROOT):
    subprocess.run(command, cwd=cwd, check=True)


def start_postgres():
    print_step("1/8 - Iniciando PostgreSQL com Docker")
    run_command(["docker", "compose", "up", "-d"])


def wait_for_postgres(max_attempts=30, delay_seconds=2):
    print("Aguardando PostgreSQL ficar disponível...")

    for attempt in range(1, max_attempts + 1):
        try:
            with get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT 1;")
                    cursor.fetchone()

            print("PostgreSQL disponível.")
            return

        except psycopg.OperationalError:
            print(f"Tentativa {attempt}/{max_attempts}...")
            time.sleep(delay_seconds)

    raise RuntimeError(
        "Não foi possível conectar ao PostgreSQL. "
        "Confira 'docker compose logs postgres' e o arquivo .env."
    )


def execute_sql_file(filename):
    path = SQL_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"SQL não encontrado: {path}")

    print(f"Executando {filename}...")
    sql = path.read_text(encoding="utf-8")

    # Os scripts 05 e 09 já possuem BEGIN/COMMIT próprios.
    with get_connection(autocommit=True) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql)


def setup_ai_readonly_user():
    ai_user = os.getenv("POSTGRES_AI_USER", "payflow_ai_reader").strip() or "payflow_ai_reader"
    ai_password = os.getenv("POSTGRES_AI_PASSWORD", "").strip()
    admin_user = os.getenv("POSTGRES_USER", "postgres").strip()

    if not ai_password:
        print(
            "POSTGRES_AI_PASSWORD não configurada no .env. "
            "Provisionamento do usuário read-only de IA ignorado."
        )
        return

    if ai_user == admin_user:
        raise ValueError(
            "POSTGRES_AI_USER não pode ser igual ao usuário administrador POSTGRES_USER."
        )

    with get_connection(autocommit=True) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM pg_roles WHERE rolname = %s;",
                (ai_user,),
            )
            exists = cursor.fetchone() is not None

            if not exists:
                cursor.execute(
                    pg_sql.SQL(
                        "CREATE ROLE {} WITH LOGIN PASSWORD {} IN ROLE gold_readonly;"
                    ).format(
                        pg_sql.Identifier(ai_user),
                        pg_sql.Literal(ai_password),
                    )
                )
                print(f"Usuário read-only '{ai_user}' criado com sucesso.")
            else:
                cursor.execute(
                    pg_sql.SQL(
                        "ALTER ROLE {} WITH LOGIN PASSWORD {};"
                    ).format(
                        pg_sql.Identifier(ai_user),
                        pg_sql.Literal(ai_password),
                    )
                )
                cursor.execute(
                    pg_sql.SQL("GRANT gold_readonly TO {};").format(
                        pg_sql.Identifier(ai_user)
                    )
                )
                print(f"Usuário read-only '{ai_user}' atualizado com sucesso.")



def initialize_database():
    print_step("2/8 - Criando estrutura do banco")

    for filename in STRUCTURE_SQL_FILES:
        execute_sql_file(filename)

    setup_ai_readonly_user()
    print("Estrutura do banco pronta.")


def generate_data():
    print_step("3/8 - Gerando dados sintéticos")

    DATA_INCOMING_DIR.mkdir(parents=True, exist_ok=True)

    if not GENERATOR_SCRIPT.exists():
        raise FileNotFoundError(
            f"Gerador não encontrado: {GENERATOR_SCRIPT}"
        )

    run_command(
        [
            sys.executable,
            str(GENERATOR_SCRIPT),
            "--output-dir",
            str(DATA_INCOMING_DIR),
        ],
        cwd=PROJECT_ROOT,
    )

    print(f"Dados disponíveis em: {DATA_INCOMING_DIR}")


def run_ingestion():
    print_step("4/8 - Ingestão incremental: JSONL -> Bronze")

    if not INGESTION_SCRIPT.exists():
        raise FileNotFoundError(
            f"Script de ingestão não encontrado: {INGESTION_SCRIPT}\n"
            "Se o seu arquivo tiver outro nome, altere INGESTION_SCRIPT "
            "no início de run_pipeline.py."
        )

    run_command(
        [sys.executable, str(INGESTION_SCRIPT)],
        cwd=PROJECT_ROOT,
    )


def load_silver():
    print_step("5/8 - Transformação incremental: Bronze -> Silver")

    if not SILVER_SCRIPT.exists():
        raise FileNotFoundError(
            f"Script da Silver não encontrado: {SILVER_SCRIPT}"
        )

    run_command(
        [sys.executable, str(SILVER_SCRIPT)],
        cwd=PROJECT_ROOT,
    )


def load_gold():
    print_step("6/8 - Transformação incremental: Silver -> Gold")
    execute_sql_file(GOLD_LOAD_SQL)


def run_analytics():
    print_step("7/8 - Executando análises da Gold")

    if not ANALYTICS_SCRIPT.exists():
        raise FileNotFoundError(
            f"Script de analytics não encontrado: {ANALYTICS_SCRIPT}"
        )

    run_command(
        [sys.executable, str(ANALYTICS_SCRIPT)],
        cwd=PROJECT_ROOT,
    )


def run_ai_analysis():
    print_step("8/8 - Analisando qualidade dos dados com IA")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(
            "GEMINI_API_KEY não configurada no .env. "
            "Etapa de análise com IA ignorada."
        )
        return False

    if not AI_ANALYZER_SCRIPT.exists():
        print(
            f"AVISO: Script de IA não encontrado em {AI_ANALYZER_SCRIPT}. "
            "Etapa ignorada."
        )
        return False

    try:
        run_command(
            [sys.executable, str(AI_ANALYZER_SCRIPT)],
            cwd=PROJECT_ROOT,
        )
        return True
    except subprocess.CalledProcessError as exc:
        print(
            f"AVISO: A análise com IA falhou (código {exc.returncode}). "
            "O restante do pipeline foi concluído normalmente.",
            file=sys.stderr,
        )
        return False


def run_gold_questions():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    ai_password = os.getenv("POSTGRES_AI_PASSWORD", "").strip()

    if not api_key or not ai_password:
        print(
            "\nPerguntas analíticas na Gold ignoradas "
            "(verifique GEMINI_API_KEY e POSTGRES_AI_PASSWORD no .env)."
        )
        return

    if not AI_TEXT_TO_SQL_SCRIPT.exists():
        print(f"\nAVISO: Script Text-to-SQL não encontrado em {AI_TEXT_TO_SQL_SCRIPT}.")
        return

    question_files = (
        list(AI_QUESTIONS_DIR.glob("*.txt")) if AI_QUESTIONS_DIR.exists() else []
    )
    if not question_files:
        print(f"\nNenhuma pergunta .txt encontrada em {AI_QUESTIONS_DIR}.")
        return

    if not sys.stdin.isatty():
        print("\nTerminal não interativo — perguntas analíticas ignoradas.")
        return

    try:
        choice = input(
            f"\nDeseja executar as {len(question_files)} perguntas analíticas "
            "na camada Gold? [s/N]: "
        ).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\nPerguntas analíticas canceladas.")
        return

    if choice not in ("s", "sim", "y", "yes"):
        print("Perguntas analíticas ignoradas.")
        return

    print_step("Extra - Executando perguntas analíticas na camada Gold (Text-to-SQL)")
    try:
        run_command(
            [sys.executable, str(AI_TEXT_TO_SQL_SCRIPT)],
            cwd=PROJECT_ROOT,
        )
    except subprocess.CalledProcessError as exc:
        print(
            f"AVISO: As perguntas analíticas falharam (código {exc.returncode}). "
            "O restante do pipeline foi concluído normalmente.",
            file=sys.stderr,
        )


def show_summary(ai_ran=False):
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM bronze.transactions_raw;")
            bronze_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM silver.transactions;")
            silver_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM silver.rejected_transactions;")
            rejected_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM gold.fact_transaction;")
            gold_count = cursor.fetchone()[0]

    print_step("Pipeline concluído")
    print(f"Bronze - registros físicos : {bronze_count}")
    print(f"Silver - transações válidas: {silver_count}")
    print(f"Silver - rejeitadas         : {rejected_count}")
    print(f"Gold   - fatos              : {gold_count}")
    print("\nGráficos gerados em analytics/outputs/")
    if ai_ran:
        print("Relatório da quarentena gerado em ai_assistant/outputs/quarantine_report.md")


def main():
    try:
        start_postgres()
        wait_for_postgres()
        initialize_database()
        generate_data()
        run_ingestion()
        load_silver()
        load_gold()
        run_analytics()
        ai_ran = run_ai_analysis()
        show_summary(ai_ran=ai_ran)
        run_gold_questions()

    except subprocess.CalledProcessError as exc:
        print(
            f"\nERRO: um comando externo terminou com código {exc.returncode}.",
            file=sys.stderr,
        )
        sys.exit(exc.returncode)

    except Exception as exc:
        print(f"\nERRO: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
