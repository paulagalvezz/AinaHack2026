"""Client de CatDecide (`catdecide-1`, `POST /chat/completions`).

Font de veritat: `AINA_Hack_2026__Guia_dels_models.html`, secció «Decisió:
CatDecide-1». El que diu, i que aquí es compleix al peu de la lletra:

- Es crida a `/chat/completions` com qualsevol altre model, **però el cos amb
  `state` i `questions` viatja convertit en text JSON dins del missatge de
  l'usuari**, i la resposta torna també com a text JSON a `message.content`.
- **Sense `temperature` i sense `max_tokens`.**
- Totes les preguntes sobre un mateix `state`, **en una sola crida**.
- Tres menes de pregunta: `choice` (criteria = objecte `id: descripció`), `noul`
  (sí o no, sense criteria) i `score` (criteria = llista de nivells, de menys a més).
- Cada resposta porta `choice`, `confidence` i `decided`. `decided` és la
  comparació amb un llindar calibrat, no una confiança qualsevol: quan és fals, la
  guia diu de no actuar automàticament.
- La resposta pot tornar `{"error": {...}}` en comptes d'`answers`.

Reutilitza el client HTTP d'`client_aina` —mateixa clau, mateixa base— amb el seu
propi semàfor, com ja fa `client_matxa`: el límit de l'equip és de 60 peticions per
minut i 20 alhora **compartit entre tres persones** (CLAUDE.md §7).
"""

from __future__ import annotations

import json
import logging
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAIError
from pydantic import BaseModel, ConfigDict, Field

import asyncio

from app.llm.client_aina import ErrorModel, _missatge_segons_estat, _obte_client

registre = logging.getLogger(__name__)

MODEL_DECISIO = "catdecide-1"

# No redacta res: torna una etiqueta per pregunta. És de les crides més curtes que
# fem, i va enmig d'un qüestionari amb algú esperant davant la pantalla.
TEMPS_ESPERA_S = 45.0

# Només l'usa el qüestionari, i una persona respon una pregunta cada vegada.
MAXIM_ALHORA = 2

_semafor: asyncio.Semaphore | None = None


def _obte_semafor() -> asyncio.Semaphore:
    global _semafor
    if _semafor is None:
        _semafor = asyncio.Semaphore(MAXIM_ALHORA)
    return _semafor


class RespostaDecisio(BaseModel):
    """Una resposta de CatDecide a una de les preguntes.

    `decided` fals vol dir que la probabilitat guanyadora no arriba al llindar
    calibrat del model. Qui crida decideix què en fa; al qüestionari, un dubte de la
    màquina no pot anar en contra de qui aprèn (CLAUDE.md §7).
    """

    model_config = ConfigDict(extra="ignore")

    choice: str
    confidence: float = 0.0
    decided: bool = False


class ErrorDecisio(Exception):
    """CatDecide ha respost, però no s'ha pogut llegir la resposta."""


def _cos(resposta: Any) -> str:
    opcions = getattr(resposta, "choices", None) or []
    if not opcions:
        raise ErrorModel("El servei de decisió ha tornat una resposta buida.", "SENSE_SERVEI")
    contingut = getattr(getattr(opcions[0], "message", None), "content", None) or ""
    if not contingut.strip():
        raise ErrorModel("El servei de decisió ha tornat una resposta buida.", "SENSE_SERVEI")
    return contingut


def llegeix_respostes(contingut: str) -> dict[str, RespostaDecisio]:
    """`message.content` (text JSON) → les respostes validades, per nom de pregunta."""
    try:
        dades = json.loads(contingut)
    except (json.JSONDecodeError, ValueError) as error:
        raise ErrorDecisio("La resposta del servei de decisió no és JSON.") from error

    if not isinstance(dades, dict):
        raise ErrorDecisio("La resposta del servei de decisió no té la forma esperada.")

    if "error" in dades:
        # El missatge de dins el pot haver escrit el servei: no s'ensenya tal qual.
        registre.warning("CatDecide ha tornat un error al cos de la resposta.")
        raise ErrorModel("El servei de decisió ha rebutjat la petició.", "SENSE_SERVEI")

    respostes = dades.get("answers")
    if not isinstance(respostes, dict) or not respostes:
        raise ErrorDecisio("La resposta del servei de decisió no porta cap resposta.")

    llegides: dict[str, RespostaDecisio] = {}
    for nom, valor in respostes.items():
        if not isinstance(valor, dict):
            continue
        try:
            llegides[str(nom)] = RespostaDecisio.model_validate(valor)
        except ValueError:
            continue

    if not llegides:
        raise ErrorDecisio("Cap resposta del servei de decisió compleix l'esquema.")
    return llegides


class PreguntaDecisio(BaseModel):
    """Una pregunta tipada, tal com la vol la guia.

    `criteria` és un objecte `id: descripció` a `choice`, una llista de nivells a
    `score` i no hi és a `noul`.
    """

    model_config = ConfigDict(extra="forbid")

    type: str
    instructions: str
    criteria: dict[str, str] | list[str] | None = Field(default=None)


async def decideix(
    estat: Any,
    preguntes: dict[str, PreguntaDecisio],
) -> dict[str, RespostaDecisio]:
    """Una sola crida amb totes les preguntes sobre el mateix `state`.

    Llença `ErrorModel` (missatge ja en català, mai amb la clau) si no hi ha servei,
    i `ErrorDecisio` si el servei respon una cosa que no es pot llegir.
    """
    client = _obte_client()

    peticio = {
        "state": estat,
        "questions": {
            nom: pregunta.model_dump(exclude_none=True) for nom, pregunta in preguntes.items()
        },
    }

    try:
        async with _obte_semafor():
            resposta = await client.chat.completions.create(
                model=MODEL_DECISIO,
                # El cos sencer com a text JSON dins del missatge de l'usuari: és el
                # que diu la guia, i no és la crida normal d'un model de xat.
                messages=[{"role": "user", "content": json.dumps(peticio, ensure_ascii=False)}],
                timeout=TEMPS_ESPERA_S,
            )
    except APITimeoutError as error:
        raise ErrorModel("El servei de decisió ha trigat massa a respondre.", "TEMPS_EXHAURIT") from error
    except APIConnectionError as error:
        raise ErrorModel("No s'ha pogut contactar amb el servei de decisió.", "SENSE_SERVEI") from error
    except APIStatusError as error:
        # Es registra el codi, mai el cos: hi va la resposta de l'usuari.
        registre.warning("CatDecide ha respost amb l'estat %s", error.status_code)
        raise ErrorModel(
            _missatge_segons_estat(error.status_code).replace("de models", "de decisió"),
            "SENSE_SERVEI",
        ) from error
    except OpenAIError as error:
        registre.warning("Fallada del client de CatDecide: %s", type(error).__name__)
        raise ErrorModel("El servei de decisió no ha pogut respondre ara mateix.", "SENSE_SERVEI") from error

    return llegeix_respostes(_cos(resposta))
