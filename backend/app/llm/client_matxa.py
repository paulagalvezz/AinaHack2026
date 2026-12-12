"""Client de Matxa (`matxa-tts-ca`, `POST /audio/speech`).

Font de veritat: `AINA_Hack_2026__Guia_dels_models.html`. `voice` és una cadena de
`"0"` a `"7"`, una frase (o paraula) per petició, i la resposta són els bytes de l'àudio,
no un JSON. Només parla català.

Reutilitza el client HTTP d'`client_aina` (mateixa clau, mateixa base) però té el seu
propi semàfor i la seva pròpia finestra de peticions per minut: el límit de l'equip és
de 60/min i 20 alhora **compartit entre tres persones**, i aquí només en reclamem una
part perquè ALIA i qui estigui precalculant no es quedin sense.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAIError

from app.llm.client_aina import ErrorModel, _missatge_segons_estat, _obte_client

registre = logging.getLogger(__name__)

MODEL_TTS = "matxa-tts-ca"
VEU = "0"
FORMAT = "wav"

# Una paraula sola triga ~0,8 s; amb 30 s n'hi ha de sobres.
TEMPS_ESPERA_S = 30.0

MAXIM_ALHORA = 3
# Del límit de 60/min de l'equip en reclamem 20: les dues versions d'una paraula
# són 2 crides i, amb la cache a disc, només es paguen un cop per paraula.
MAXIM_PER_MINUT = 20
_FINESTRA_S = 60.0

_semafor: asyncio.Semaphore | None = None
_instants: deque[float] = deque()


def _obte_semafor() -> asyncio.Semaphore:
    global _semafor
    if _semafor is None:
        _semafor = asyncio.Semaphore(MAXIM_ALHORA)
    return _semafor


def _reserva_lloc() -> None:
    """Comptabilitza una petició a la finestra d'un minut o diu que no n'hi ha de lliures.

    No espera: fer esperar el clic d'un usuari fins a un minut és pitjor que dir-li que
    el so no està disponible ara; el text de la targeta ja s'ha vist.
    """
    ara = time.monotonic()
    while _instants and ara - _instants[0] > _FINESTRA_S:
        _instants.popleft()
    if len(_instants) >= MAXIM_PER_MINUT:
        raise ErrorModel(
            "S'han demanat massa sons en poc temps. Torna-ho a provar d'aquí a uns segons.",
            "SATURAT",
        )
    _instants.append(ara)


def reinicia_limit() -> None:
    """Només per a les proves."""
    _instants.clear()


async def sintetitza(text: str, *, velocitat: float = 1.0) -> bytes:
    """Els bytes del `wav` de `text`. Llença `ErrorModel` (en català) si no hi ha servei."""
    client = _obte_client()
    _reserva_lloc()

    parametres: dict[str, object] = {
        "model": MODEL_TTS,
        "voice": VEU,
        "input": text,
        "response_format": FORMAT,
    }
    # 1 és la velocitat normal: no s'envia, perquè és el valor per defecte de la guia.
    if velocitat != 1.0:
        parametres["speed"] = velocitat

    try:
        async with _obte_semafor():
            resposta = await client.audio.speech.create(timeout=TEMPS_ESPERA_S, **parametres)  # type: ignore[arg-type]
            contingut = resposta.content
    except APITimeoutError as error:
        raise ErrorModel("El servei de veu ha trigat massa a respondre.", "TEMPS_EXHAURIT") from error
    except APIConnectionError as error:
        raise ErrorModel("No s'ha pogut contactar amb el servei de veu.", "SENSE_SERVEI") from error
    except APIStatusError as error:
        # Es registra el codi, mai el cos.
        registre.warning("Matxa ha respost amb l'estat %s", error.status_code)
        raise ErrorModel(
            _missatge_segons_estat(error.status_code).replace("de models", "de veu"),
            "SENSE_SERVEI",
        ) from error
    except OpenAIError as error:
        registre.warning("Fallada del client de Matxa: %s", type(error).__name__)
        raise ErrorModel("El servei de veu no ha pogut respondre ara mateix.", "SENSE_SERVEI") from error

    if not contingut or not contingut.startswith(b"RIFF"):
        raise ErrorModel("El servei de veu ha tornat un àudio que no es pot reproduir.", "SENSE_SERVEI")
    return contingut
