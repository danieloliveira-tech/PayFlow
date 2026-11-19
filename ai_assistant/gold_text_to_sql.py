import argparse
import os
import re
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

try:
    from llm_client import generate_text
except ImportError:
    from ai_assistant.llm_client import generate_text


BASE_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = BASE_DIR / "prompts"
QUESTIONS_DIR = BASE_DIR / "questions"
PROJECT_ROOT = BASE_DIR.parent

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|COPY|VACUUM|MERGE)\b",
    re.IGNORECASE,
)
FORBIDDEN_SCHEMA_PATTERN = re.compile(
    r"\b(bronze|silver|pipeline)\s*\.",
    re.IGNORECASE,
)

load_dotenv(PROJECT_ROOT / ".env")


def get_ai_connection():
    ai_user = os.getenv("POSTGRES_AI_USER", "payflow_ai_reader").strip() or "payflow_ai_reader"
    ai_password = os.getenv("POSTGRES_AI_PASSWORD", "").strip()

    if not ai_password:
        raise RuntimeError("POSTGRES_AI_PASSWORD não configurada no arquivo .env.")

    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "payflow"),
        user=ai_user,
        password=ai_password,
    )


def load_prompt(filename):
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def load_questions(selected_file=None):
    if not QUESTIONS_DIR.exists():
        raise FileNotFoundError(f"Pasta de perguntas não encontrada: {QUESTIONS_DIR}")

    if selected_file:
        path = QUESTIONS_DIR / selected_file
        if not path.exists():
            raise FileNotFoundError(f"Arquivo de pergunta não encontrado: {path}")
        files = [path]
    else:
        files = sorted(QUESTIONS_DIR.glob("*.txt"))

    if not files:
        raise RuntimeError(f"Nenhum arquivo .txt encontrado em: {QUESTIONS_DIR}")

    questions = []
    for path in files:
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"O arquivo de pergunta está vazio: {path.name}")
        questions.append(
            {
                "filename": path.name,
                "stem": path.stem,
                "question": text,
            }
        )

    return questions


def build_sql_system_prompt():
    rules = load_prompt("text_to_sql_system.txt").strip()
    schema_context = load_prompt("gold_schema_context.txt").strip()
    return f"{rules}\n\n{schema_context}"


def clean_llm_sql(raw_text):
    text = raw_text.strip()

    fence_match = re.search(
        r"```(?:sql)?\s*(.*?)```",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fence_match:
        text = fence_match.group(1).strip()

    if text.upper().startswith("IMPOSSIVEL:"):
        return "IMPOSSIVEL", text

    text = text.rstrip(";").strip()
    return "SQL", text


def validate_safe_sql(sql_text):
    lines = [
        line for line in sql_text.splitlines()
        if line.strip() and not line.strip().startswith("--")
    ]
    normalized = "\n".join(lines).strip()

    if not normalized:
        raise ValueError("O modelo gerou uma query SQL vazia.")

    if ";" in normalized:
        raise ValueError("Múltiplos comandos SQL não são permitidos.")

    if not re.match(r"^(SELECT|WITH)\b", normalized, re.IGNORECASE):
        raise ValueError("Apenas consultas iniciadas por SELECT ou WITH são permitidas.")

    if FORBIDDEN_SQL_PATTERN.search(normalized):
        raise ValueError("Comando SQL não permitido detectado na consulta gerada.")

    if FORBIDDEN_SCHEMA_PATTERN.search(normalized):
        raise ValueError("Acesso permitido exclusivamente ao schema gold.")

    return normalized


def execute_readonly_sql(conn, sql_text, max_rows=50):
    try:
        with conn.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '5000';")
            cursor.execute(sql_text)
            if cursor.description is None:
                conn.rollback()
                return {"columns": [], "rows": [], "truncated": False}
            columns = [col.name for col in cursor.description]
            rows = cursor.fetchmany(max_rows + 1)
        conn.rollback()
    except psycopg.Error:
        conn.rollback()
        raise

    truncated = len(rows) > max_rows
    if truncated:
        rows = rows[:max_rows]

    return {
        "columns": columns,
        "rows": rows,
        "truncated": truncated,
    }


def print_result_preview(result):
    columns = result["columns"]
    rows = result["rows"]

    if not columns:
        print("Nenhum dado retornado.")
        return

    print("Colunas:", " | ".join(columns))
    if not rows:
        print("(0 linhas retornadas)")
        return

    for row in rows:
        print("  ", " | ".join(str(val) for val in row))

    if result["truncated"]:
        print("  ... (resultado limitado às primeiras 50 linhas)")


def main():
    parser = argparse.ArgumentParser(
        description="Assistente Text-to-SQL na camada Gold (PayFlow)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mostra o prompt e as perguntas encontradas sem chamar a API do Gemini.",
    )
    parser.add_argument(
        "--file",
        dest="selected_file",
        help="Executa apenas um arquivo específico dentro de ai_assistant/questions/.",
    )
    args = parser.parse_args()

    try:
        questions = load_questions(args.selected_file)
        system_prompt = build_sql_system_prompt()

        if args.dry_run:
            print("=== DRY RUN: TEXT-TO-SQL (CAMADA GOLD) ===\n")
            print("--- SYSTEM PROMPT (primeiras 12 linhas) ---")
            for line in system_prompt.splitlines()[:12]:
                print(line)
            print("...\n")
            print(f"Perguntas encontradas ({len(questions)}):")
            for item in questions:
                print(f"- [{item['filename']}] {item['question']}")
            return

        with get_ai_connection() as conn:
            for item in questions:
                print(f"\n{'=' * 70}")
                print(f"Arquivo : {item['filename']}")
                print(f"Pergunta: {item['question']}")
                print(f"{'=' * 70}")

                user_prompt = f"Pergunta analítica:\n{item['question']}"
                llm_response = generate_text(system_prompt, user_prompt)
                kind, content = clean_llm_sql(llm_response["text"])

                if kind == "IMPOSSIVEL":
                    print(f"Consulta recusada pelo modelo: {content}")
                    continue

                safe_sql = validate_safe_sql(content)
                print("\nSQL gerado:")
                print(safe_sql)

                query_result = execute_readonly_sql(conn, safe_sql)
                print("\nResultado no PostgreSQL (payflow_ai_reader):")
                print_result_preview(query_result)

        print("\nEtapa 3 concluída (Etapa 4 adicionará autocorreção, resposta em pt-BR e arquivos .md).")

    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()