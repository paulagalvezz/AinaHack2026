"""Client asíncron dels models Aina.

Font de veritat per a endpoints, paràmetres i límits:
`AINA_Hack_2026__Guia_dels_models.html` (CLAUDE.md §7). Res d'aquí no s'escriu de
memòria ni per analogia amb l'API d'OpenAI.

La clau surt de `AINA_API_KEY` i no apareix mai ni als registres ni als missatges
d'error: els errors que surten d'aquí es poden ensenyar a l'usuari tal com són.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI, OpenAIError

registre = logging.getLogger(__name__)

URL_BASE = "https://hackathon-api.applied-intelligence.bsc.es/v1"

MODEL_LLM = "alia-40b"
MODEL_TRADUCCIO = "salamandra-ta-7b"

# Perfil ràpid d'ALIA segons la guia: sense raonament, temperature 0.1.
TEMPERATURA_RAPIDA = 0.1

# El límit de l'equip és de 60 peticions per minut i 20 alhora, i el compartim entre
# tres persones (CLAUDE.md §7). Amb 4 alhora n'hi ha de sobres per al clic a la
# paraula i queda marge per a qui estigui precalculant.
MAXIM_ALHORA = 4

# Les explicacions d'una paraula són curtes; amb aquest temps no cal streaming, que la
# guia només fa imprescindible per sobre dels ~2 minuts.
TEMPS_ESPERA_S = 90.0

ARREL_REPO = Path(__file__).resolve().parents[3]


class ErrorModel(Exception):
    """El servei de models no ha pogut respondre.

    `missatge` ja està escrit en català i pensat per ensenyar-lo: mai no hi va la
    clau ni el cos cru de la resposta.
    """

    def __init__(self, missatge: str, codi: str = "SENSE_SERVEI") -> None:
        super().__init__(missatge)
        self.missatge = missatge
        self.codi = codi


_client: AsyncOpenAI | None = None
_semafor: asyncio.Semaphore | None = None
_dotenv_carregat = False


def _clau_api() -> str:
    global _dotenv_carregat
    if not _dotenv_carregat:
        # El `.env` de l'arrel és el que comparteix l'equip (CLAUDE.md §7).
        load_dotenv(ARREL_REPO / ".env")
        _dotenv_carregat = True

    clau = (os.environ.get("AINA_API_KEY") or "").strip()
    if not clau:
        raise ErrorModel(
            "El servidor no té configurada la clau del servei de models.",
            codi="SENSE_CLAU",
        )
    return clau


def _obte_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            base_url=URL_BASE,
            api_key=_clau_api(),
            timeout=TEMPS_ESPERA_S,
            # Un sol reintent de transport: els reintents de contingut els decideix
            # qui crida, i la clau és compartida.
            max_retries=1,
        )
    return _client


def _obte_semafor() -> asyncio.Semaphore:
    global _semafor
    if _semafor is None:
        _semafor = asyncio.Semaphore(MAXIM_ALHORA)
    return _semafor


def _missatge_segons_estat(estat: int) -> str:
    if estat == 429:
        return "El servei de models està saturat ara mateix. Torna-ho a provar d'aquí a uns segons."
    if estat in (401, 403):
        return "El servei de models ha rebutjat la petició del servidor."
    if estat == 408:
        return "El servei de models ha trigat massa a respondre."
    return "El servei de models no ha pogut respondre ara mateix."


async def demana_alia(
    missatges: list[dict[str, str]],
    *,
    max_tokens: int = 900,
    temperatura: float = TEMPERATURA_RAPIDA,
) -> str:
    """Una crida a ALIA en mode ràpid. Torna `message.content` tal com arriba.

    El raonament es desactiva amb `chat_template_kwargs` dins d'`extra_body`, que és
    com ho documenta la guia per a l'SDK d'OpenAI; quan està actiu, el text arriba a
    `message.reasoning_content` i aquí no el volem.
    """
    return await _completa(
        model=MODEL_LLM,
        messages=missatges,
        temperature=temperatura,
        max_tokens=max_tokens,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )


async def demana_traduccio(prompt: str) -> str:
    return await _completa(
        model=MODEL_TRADUCCIO,
        messages=[{"role": "system", "content": ""}, {"role": "user", "content": prompt}],
        temperature=0.0,
        max_tokens=1024,
    )


async def _completa(**parametres: Any) -> str:
    client = _obte_client()

    try:
        async with _obte_semafor():
            resposta = await client.chat.completions.create(**parametres)
    except APITimeoutError as error:
        raise ErrorModel("El servei de models ha trigat massa a respondre.", "TEMPS_EXHAURIT") from error
    except APIConnectionError as error:
        raise ErrorModel("No s'ha pogut contactar amb el servei de models.", "SENSE_SERVEI") from error
    except APIStatusError as error:
        # Es registra el codi, mai el cos: hi podria anar la petició sencera.
        registre.warning("ALIA ha respost amb l'estat %s", error.status_code)
        raise ErrorModel(_missatge_segons_estat(error.status_code), "SENSE_SERVEI") from error
    except OpenAIError as error:
        registre.warning("Fallada del client d'ALIA: %s", type(error).__name__)
        raise ErrorModel("El servei de models no ha pogut respondre ara mateix.", "SENSE_SERVEI") from error

    return _text_de(resposta)


def _text_de(resposta: Any) -> str:
    opcions = getattr(resposta, "choices", None) or []
    if not opcions:
        raise ErrorModel("El servei de models ha tornat una resposta buida.", "SENSE_SERVEI")

    missatge = getattr(opcions[0], "message", None)
    contingut = getattr(missatge, "content", None) or ""
    if not contingut.strip():
        # Amb el raonament desactivat això no hauria de passar; si passa, la guia diu
        # que normalment és que els tokens se'ls ha menjat el raonament.
        raise ErrorModel("El servei de models ha tornat una resposta buida.", "SENSE_SERVEI")
    return contingut
