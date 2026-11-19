import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import psycopg
from dotenv import load_dotenv

try:
    from llm_client import generate_text
except ImportError:
    from ai_assistant.llm_client import generate_text


BASE_DIR = Path(__file__).resolve().parent
QUERIES_DIR = BASE_DIR / "queries"
PROMPTS_DIR = BASE_DIR / "prompts"
OUTPUTS_DIR = BASE_DIR / "outputs"
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")


def get_connection():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "payflow"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )


def load_query(filename):
    return (QUERIES_DIR / filename).read_text(encoding="utf-8")


def load_prompt(filename):
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def save_report(report_text, model_name):
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header = (
        "# Relatório de Qualidade de Dados — Quarentena PayFlow\n\n"
        f"> Gerado automaticamente em **{generated_at}** | Modelo: **`{model_name}`**\n\n"
    )
    output_path = OUTPUTS_DIR / "quarantine_report.md"
    output_path.write_text(header + report_text.strip() + "\n", encoding="utf-8")
    return output_path


def execute_query(conn, filename):
    query = load_query(filename)
    with conn.cursor() as cursor:
        cursor.execute(query)
        return cursor.fetchall()


def pct(part, total):
    if not total:
        return 0.0
    return round((part / total) * 100.0, 2)


def fetch_funnel_metrics(conn):
    bronze_total, silver_valid, silver_rejected, duplicates = execute_query(
        conn, "funnel_metrics.sql"
    )[0]
    return {
        "bronze_total": bronze_total,
        "silver_valid": silver_valid,
        "silver_rejected": silver_rejected,
        "duplicates": duplicates,
    }


def fetch_rejection_summary(conn):
    rows = execute_query(conn, "rejection_summary.sql")
    return [{"rejection_reason": reason, "count": count} for reason, count in rows]


def fetch_rejection_examples(conn):
    rows = execute_query(conn, "rejection_examples.sql")
    return [
        {
            "rejection_reason": row[0],
            "source_file": row[1],
            "transaction_id": row[2],
            "transaction_amount": row[3],
            "transaction_status": row[4],
            "customer_id": row[5],
        }
        for row in rows
    ]


def fetch_silent_corrections(conn):
    cw_cnt, email_cnt, reg_cnt, pay_cnt = execute_query(
        conn, "silent_corrections_counts.sql"
    )[0]
    example_rows = execute_query(conn, "silent_corrections_examples.sql")

    examples = []
    for correction_type, source_file, transaction_id, detail in example_rows:
        tid = "NULL" if transaction_id is None else transaction_id
        examples.append(
            f"[{correction_type}] source_file={source_file} | "
            f"transaction_id={tid} | {detail}"
        )

    return {
        "counts": {
            "case_whitespace": cw_cnt,
            "email_format": email_cnt,
            "region_mismatch": reg_cnt,
            "invalid_payment_type": pay_cnt,
        },
        "examples": examples,
    }


def fetch_temporal_summary(conn):
    total_files, files_with_rej, avg_rej, min_rej, max_rej = execute_query(
        conn, "temporal_stats.sql"
    )[0]
    top_rows = execute_query(conn, "temporal_top_files.sql")

    top_files = [
        {
            "source_file": row[0],
            "total_rows": row[1],
            "rejected_count": row[2],
            "rejection_rate_pct": float(row[3]),
        }
        for row in top_rows
    ]

    return {
        "total_files": total_files,
        "files_with_rejections": files_with_rej,
        "avg_rejections_per_file": float(avg_rej),
        "min_rejections_per_file": min_rej,
        "max_rejections_per_file": max_rej,
        "top_files": top_files,
    }


def build_dossier(funnel, rejections, rej_examples, silent, temporal):
    bronze_total = funnel["bronze_total"]
    silver_valid = funnel["silver_valid"]
    silver_rejected = funnel["silver_rejected"]
    duplicates = funnel["duplicates"]

    lines = [
        "=== 1. FUNIL GERAL (BRONZE -> SILVER) ===",
        f"- Total de registros físicos (bronze.transactions_raw): {bronze_total}",
        f"- Transações válidas carregadas (silver.transactions): {silver_valid} ({pct(silver_valid, bronze_total)}%)",
        f"- Transações rejeitadas (silver.rejected_transactions): {silver_rejected} ({pct(silver_rejected, bronze_total)}%)",
        f"- Duplicatas exatas absorvidas pela Silver: {duplicates} ({pct(duplicates, bronze_total)}%)",
        "",
        "=== 2. REJEIÇÕES NA QUARENTENA (silver.rejected_transactions) ===",
        "Contagem por rejection_reason:",
    ]

    if rejections:
        for item in rejections:
            reason = item["rejection_reason"]
            count = item["count"]
            lines.append(
                f"- {reason}: {count} "
                f"({pct(count, silver_rejected)}% das rejeições | "
                f"{pct(count, bronze_total)}% da Bronze)"
            )
    else:
        lines.append("- Nenhuma transação rejeitada encontrada.")

    lines.append("")
    lines.append("Exemplos reais coletados na Bronze (1 por motivo):")
    if rej_examples:
        for ex in rej_examples:
            tid = "NULL" if ex["transaction_id"] is None else ex["transaction_id"]
            cid = "NULL" if ex["customer_id"] is None else ex["customer_id"]
            lines.append(
                f"- [{ex['rejection_reason']}] source_file={ex['source_file']} | "
                f"transaction_id={tid} | transaction_amount={ex['transaction_amount']} | "
                f"transaction_status={ex['transaction_status']} | customer_id={cid}"
            )
    else:
        lines.append("- Nenhum exemplo encontrado.")

    counts = silent["counts"]
    lines.extend(
        [
            "",
            "=== 3. CORREÇÕES SILENCIOSAS (ABSORVIDAS PELA SILVER) ===",
            f"- Padronização de caixa/espaços (case_whitespace): {counts['case_whitespace']} ocorrências ({pct(counts['case_whitespace'], bronze_total)}% da Bronze)",
            f"- Padronização de e-mail (email_format): {counts['email_format']} ocorrências ({pct(counts['email_format'], bronze_total)}% da Bronze)",
            f"- Região divergente da UF corrigida via state_region (region_mismatch): {counts['region_mismatch']} ocorrências ({pct(counts['region_mismatch'], bronze_total)}% da Bronze)",
            f"- payment_method_type inválido recuperado via payment_methods (invalid_payment_type): {counts['invalid_payment_type']} ocorrências ({pct(counts['invalid_payment_type'], bronze_total)}% da Bronze)",
            "",
            "Exemplos reais na Bronze (antes da limpeza da Silver):",
        ]
    )

    if silent["examples"]:
        for ex_line in silent["examples"]:
            lines.append(f"- {ex_line}")
    else:
        lines.append("- Nenhuma correção silenciosa detectada.")

    lines.extend(
        [
            "",
            "=== 4. DISTRIBUIÇÃO TEMPORAL POR ARQUIVO (source_file) ===",
            f"- Total de arquivos ingeridos na Bronze: {temporal['total_files']}",
            f"- Arquivos com pelo menos 1 rejeição: {temporal['files_with_rejections']} de {temporal['total_files']}",
            (
                f"- Rejeições por arquivo: média = {temporal['avg_rejections_per_file']} | "
                f"mínimo = {temporal['min_rejections_per_file']} | "
                f"máximo = {temporal['max_rejections_per_file']}"
            ),
            "- Top 5 arquivos com mais rejeições:",
        ]
    )

    if temporal["top_files"]:
        for idx, item in enumerate(temporal["top_files"], start=1):
            lines.append(
                f"  {idx}. {item['source_file']}: {item['rejected_count']} rejeições "
                f"em {item['total_rows']} linhas ({item['rejection_rate_pct']}%)"
            )
    else:
        lines.append("  - Nenhum arquivo com rejeições.")

    return "\n".join(lines)


def collect_dossier():
    with get_connection() as conn:
        funnel = fetch_funnel_metrics(conn)
        if funnel["bronze_total"] == 0:
            raise RuntimeError(
                "A tabela bronze.transactions_raw está vazia. "
                "Execute o pipeline antes de rodar o analisador."
            )
        rejections = fetch_rejection_summary(conn)
        rej_examples = fetch_rejection_examples(conn)
        silent = fetch_silent_corrections(conn)
        temporal = fetch_temporal_summary(conn)

    return build_dossier(funnel, rejections, rej_examples, silent, temporal)


def main():
    parser = argparse.ArgumentParser(
        description="Analisador de Qualidade de Dados da Quarentena (PayFlow)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Coleta os dados do PostgreSQL e imprime o dossiê no terminal sem chamar a API do Gemini.",
    )
    args = parser.parse_args()

    try:
        dossier = collect_dossier()

        if args.dry_run:
            print("=== DRY RUN: DOSSIÊ QUE SERÁ ENVIADO AO GEMINI ===\n")
            print(dossier)
            return
        
        print("Enviando dossiê para o Gemini...")
        system_prompt = load_prompt("quarantine_system.txt")
        result = generate_text(system_prompt, dossier)
        output_path = save_report(result["text"], result["model"])
        print(f"Relatório gerado com sucesso em: {output_path}")

    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()