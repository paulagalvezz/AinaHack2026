import getpass
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# El .env esta en la raiz del repositorio, no dentro de backend/
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

BASE_URL = "https://hackathon-api.applied-intelligence.bsc.es/v1"

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.environ.get("AINA_API_KEY") or getpass.getpass("AINA_API_KEY: ")
        _client = OpenAI(base_url=BASE_URL, api_key=api_key, timeout=180, max_retries=6)
    return _client


def alia(messages: list[dict], max_tokens: int = 2048, temperature: float = 0.1) -> str:
    r = get_client().chat.completions.create(
        model="alia-40b",
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    return r.choices[0].message.content


def extreu_json(text: str):
    # ALIA a veces envuelve el JSON en ```json ... ``` o añade texto alrededor
    text = re.sub(r"```(?:json)?", "", text)
    inici, fi = text.find("{"), text.rfind("}")
    if inici == -1 or fi == -1:
        raise ValueError(f"No hay JSON en la respuesta:\n{text}")
    return json.loads(text[inici:fi + 1])


def alia_json(messages: list[dict], intents: int = 2, **kw):
    for i in range(intents):
        resposta = alia(messages, **kw)
        try:
            return extreu_json(resposta)
        except (ValueError, json.JSONDecodeError):
            if i == intents - 1:
                raise
