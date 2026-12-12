"""SalamandraTA segons §traduccio de la guia local dels models Aina."""

from __future__ import annotations

import asyncio
import time

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAIError

from app.llm.client_aina import ErrorModel, _missatge_segons_estat, _obte_client, _obte_semafor

MODEL_TRADUCCIO = "salamandra-ta-7b"
MAX_TOKENS = 4096
PAUSA_PETICIONS_S = 1.05
_pany: asyncio.Lock | None = None
_ultima_peticio = 0.0


class ErrorTraduccioTallada(ErrorModel):
    def __init__(self) -> None:
        super().__init__("El servei ha tornat una traducció incompleta. Torna-ho a provar.", "TRADUCCIO_INCOMPLETA")


async def _espera_torn() -> None:
    global _pany, _ultima_peticio
    if _pany is None:
        _pany = asyncio.Lock()
    async with _pany:
        espera = PAUSA_PETICIONS_S - (time.monotonic() - _ultima_peticio)
        if espera > 0:
            await asyncio.sleep(espera)
        _ultima_peticio = time.monotonic()


async def demana_traduccio(text: str, desti: str) -> str:
    """Una petició, sense opcions d'ALIA ni penalitzacions no admeses."""
    client = _obte_client()
    try:
        async with _obte_semafor():
            await _espera_torn()
            resposta = await client.chat.completions.create(
                model=MODEL_TRADUCCIO,
                messages=[
                    {"role": "system", "content": ""},
                    {"role": "user", "content": f"Translate the following text from Catalan into {desti}.\nCatalan: {text} \n{desti}: "},
                ],
                temperature=0.0,
                max_tokens=MAX_TOKENS,
            )
    except APITimeoutError as error:
        raise ErrorModel("La traducció ha trigat massa a respondre.", "TEMPS_EXHAURIT") from error
    except APIConnectionError as error:
        raise ErrorModel("No s'ha pogut contactar amb el servei de traducció.") from error
    except APIStatusError as error:
        raise ErrorModel(_missatge_segons_estat(error.status_code)) from error
    except OpenAIError as error:
        raise ErrorModel("El servei de traducció no ha pogut respondre ara mateix.") from error
    opcions = getattr(resposta, "choices", None) or []
    if not opcions:
        raise ErrorModel("El servei de traducció ha tornat una resposta buida.")
    if getattr(opcions[0], "finish_reason", None) != "stop":
        raise ErrorTraduccioTallada()
    text_traduit = getattr(getattr(opcions[0], "message", None), "content", None)
    if not isinstance(text_traduit, str) or not text_traduit.strip():
        raise ErrorModel("El servei de traducció ha tornat una resposta buida.")
    return text_traduit.strip()
