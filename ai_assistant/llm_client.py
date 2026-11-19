import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DEFAULT_MODEL = "gemini-3.5-flash-lite"

load_dotenv(PROJECT_ROOT / ".env")


def get_gemini_config():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    return api_key, model


def generate_text(system_prompt, user_prompt):
    api_key, model = get_gemini_config()

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada no arquivo .env.")

    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(system_instruction=system_prompt)

    try:
        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=config,
        )
    except errors.APIError as exc:
        raise RuntimeError(
            f"Erro na API do Gemini (HTTP {exc.code}): {exc.message}"
        ) from exc

    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("O modelo retornou uma resposta vazia.")

    return {"text": text, "model": model}