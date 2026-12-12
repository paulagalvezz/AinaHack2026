"""Lògica de domini del resum de la lliçó (R-1).

Un text curt que diu de què va el vídeo, generat per ALIA a partir de la
transcripció —els `segments[]` de la `Lliçó`—, més tres o quatre idees clau.

Segueix de prop el patró de `services/explicacions.py`: una crida, un sol reintent,
plantilla per defecte honesta i cache en memòria que **només desa el que ha sortit
bé**. El mòdul no sap res de FastAPI ni d'HTTP: el router hi posa els codis d'estat.

El resum **no es desa a la `Lliçó`**: el contracte és COMPARTIT I CONGELAT
(CLAUDE.md §10) i aquesta funció no l'ha de tocar.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from collections import OrderedDict
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator

from app.contracte import Llico
from app.llm.client_aina import ErrorModel, demana_alia
from app.llm.json_tolerant import ErrorJson, extreu_json
from app.llm.prompts import max_tokens_resum, missatges_resum
from app.routers.cataleg import obte_llico

registre = logging.getLogger(__name__)

CODI_OK = "ok"
CODI_RESPOSTA_ILLEGIBLE = "resposta_illegible"

#: Com a `explicacions.py`: una fallada no es desa, perquè «Torna-ho a provar» serveixi.
CODIS_DESABLES = frozenset({CODI_OK})

# El context d'ALIA són 32 768 tokens i hi entra tot: prompt, transcripció i
# `max_tokens` de sortida. Amb vídeos de 5 minuts (fora d'abast passar-ne, CLAUDE.md §3)
# una transcripció ronda els 4 000–5 000 caràcters, així que hi cap de sobres. El topall
# és la xarxa de seguretat per si algun dia hi arriba un mitjà més llarg: 16 000
# caràcters en català són uns 5 000 tokens, molt lluny del sostre fins i tot sumant-hi
# el prompt i la resposta.
MAXIM_CARACTERS_TRANSCRIPCIO = 16_000


class ErrorResum(Exception):
    """No hi ha de què fer el resum. El missatge ja és en català i es pot ensenyar.

    - `SENSE_LLICO`: no existeix cap lliçó amb aquell identificador → 404.
    - `SENSE_TRANSCRIPCIO`: la lliçó existeix però encara no té segments → 422.
    """

    def __init__(self, missatge: str, codi: str = "SENSE_LLICO") -> None:
        super().__init__(missatge)
        self.missatge = missatge
        self.codi = codi


class Resum(BaseModel):
    """El que arriba al plafó: un paràgraf i una llista d'idees clau."""

    resum: str
    punts: list[str] = Field(default_factory=list)


class PuntCru(BaseModel):
    cita: str
    idea: str


class ResumCru(BaseModel):
    """Les cites serveixen per filtrar les idees abans de mostrar-les."""

    resum: str
    punts: list[PuntCru] = Field(default_factory=list)

    @field_validator("resum")
    @classmethod
    def _no_buit(cls, valor: str) -> str:
        valor = " ".join(valor.split())
        if not valor:
            raise ValueError("resum buit")
        return valor

    @field_validator("punts", mode="before")
    @classmethod
    def _llista(cls, valor: Any) -> list[PuntCru]:
        if not isinstance(valor, list):
            return []
        punts = []
        for punt in valor:
            try:
                punts.append(PuntCru.model_validate(punt))
            except ValueError:
                continue
        return punts


# ---------------------------------------------------------------------------
# Llegir la resposta del model
# ---------------------------------------------------------------------------


def llegeix_resum(text: str) -> ResumCru:
    """Text cru d'ALIA → `ResumCru` validat. Llença `ErrorJson` si no s'hi arriba.

    S'accepta l'array d'un element que demana el prompt, i també un objecte sol o un
    embolcall amb la llista a dins, per si el model s'aparta del format.
    """
    dades = extreu_json(text)

    if isinstance(dades, dict):
        if "resum" not in dades:
            llistes = [valor for valor in dades.values() if isinstance(valor, list)]
            dades = llistes[0] if llistes else [dades]
        else:
            dades = [dades]

    if not isinstance(dades, list):
        raise ErrorJson("La resposta del model no té la forma d'un resum.")

    for element in dades:
        if not isinstance(element, dict):
            continue
        try:
            return ResumCru.model_validate(element)
        except ValueError:
            continue

    raise ErrorJson("El resum del model no compleix l'esquema.")


MAXIM_PUNTS = 4


def _paraules(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _te_fragment(cita: str, transcripcio: str) -> bool:
    """ALIA sovint reformula els extrems de la cita. Exigim vuit paraules seguides
    del text original, o la cita sencera si és més curta. Ignorem la puntuació.
    """
    mots = _paraules(cita)
    if len(mots) < 3:
        return False
    mida = min(8, len(mots))
    return any(
        " " + " ".join(mots[i : i + mida]) + " " in transcripcio
        for i in range(len(mots) - mida + 1)
    )


def munta_resum(cru: ResumCru, transcripcio: str) -> Resum:
    """Descarta les idees repetides o sense cap fragment de la transcripció."""
    font = " " + " ".join(_paraules(transcripcio)) + " "
    punts: list[str] = []
    for punt in cru.punts:
        idea = " ".join(punt.idea.split())
        if idea and idea not in punts and _te_fragment(punt.cita, font):
            punts.append(idea)
            if len(punts) == MAXIM_PUNTS:
                break
    return Resum(resum=cru.resum, punts=punts)


# ---------------------------------------------------------------------------
# Plantilla per defecte: honesta, mai inventada
# ---------------------------------------------------------------------------

TEXT_PLANTILLA = (
    "No s'ha pogut generar el resum d'aquesta lliçó: el servei de models ha respost, "
    "però la resposta no s'ha pogut llegir."
)


def plantilla_per_defecte() -> Resum:
    return Resum(resum=TEXT_PLANTILLA, punts=[])


# ---------------------------------------------------------------------------
# La transcripció
# ---------------------------------------------------------------------------


def text_transcripcio(llico: Llico) -> tuple[str, bool]:
    """El text dels segments en un sol bloc, i si s'ha hagut de retallar.

    Es talla per l'últim espai, no enmig d'una paraula, i no s'hi afegeix cap caràcter:
    tot el que entra al model és text de la transcripció.
    """
    sencer = " ".join(" ".join(segment.text.split()) for segment in llico.segments).strip()
    if len(sencer) <= MAXIM_CARACTERS_TRANSCRIPCIO:
        return sencer, False

    tallat = sencer[:MAXIM_CARACTERS_TRANSCRIPCIO]
    espai = tallat.rfind(" ")
    if espai > 0:
        tallat = tallat[:espai]
    return tallat.rstrip(" ,;:-—"), True


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


def clau_cache(id_llico: str, transcripcio: str) -> str:
    """Lliçó + resum de la transcripció: si la canonada la regenera, la clau canvia."""
    empremta = hashlib.sha1(transcripcio.encode("utf-8")).hexdigest()[:16]
    return f"{id_llico}#resum:{empremta}"


# Un resum per lliçó: amb 20 del catàleg i les que porta la gent, el topall només hi és
# perquè la memòria no creixi sense fre en una sessió llarga.
_MIDA_CACHE = 200
_memoria: OrderedDict[str, tuple[Resum, str]] = OrderedDict()
_en_curs: dict[str, asyncio.Task[tuple[Resum, str]]] = {}


def _desa(clau: str, resum: Resum, codi: str) -> None:
    _memoria[clau] = (resum, codi)
    _memoria.move_to_end(clau)
    while len(_memoria) > _MIDA_CACHE:
        _memoria.popitem(last=False)


def buida_cache() -> None:
    """Només per a les proves."""
    _memoria.clear()


async def _amb_cache(
    clau: str,
    fabrica: Callable[[], Coroutine[None, None, tuple[Resum, str]]],
) -> tuple[Resum, str]:
    """Mateix mecanisme que a `explicacions.py`.

    Dues obertures alhora del mateix plafó comparteixen la crida, i **només es desa el
    que ha sortit bé**: si el model no s'ha deixat llegir, «Torna-ho a provar» ha de
    poder tornar a demanar-ho de veritat.
    """
    desat = _memoria.get(clau)
    if desat is not None:
        _memoria.move_to_end(clau)
        return desat

    tasca = _en_curs.get(clau)
    if tasca is None:
        tasca = asyncio.create_task(fabrica())
        _en_curs[clau] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(clau, None))

    # `shield`: si qui ha obert el plafó el tanca, la crida ja pagada acaba igualment.
    resum, codi = await asyncio.shield(tasca)
    if codi in CODIS_DESABLES:
        _desa(clau, resum, codi)
    return resum, codi


# ---------------------------------------------------------------------------
# Orquestració
# ---------------------------------------------------------------------------


async def _genera(transcripcio: str) -> tuple[Resum, str]:
    """Una crida, **un sol** reintent, i després la resposta honesta (CLAUDE.md §7)."""
    reintent = False

    for intent in (0, 1):
        ultim = intent == 1
        text = await demana_alia(
            missatges_resum(transcripcio, reintent=reintent),
            max_tokens=max_tokens_resum(),
        )

        try:
            cru = llegeix_resum(text)
        except ErrorJson:
            if ultim:
                registre.warning("El resum d'ALIA no s'ha pogut llegir dues vegades.")
                return plantilla_per_defecte(), CODI_RESPOSTA_ILLEGIBLE
            reintent = True
            continue

        return munta_resum(cru, transcripcio), CODI_OK

    raise AssertionError("inabastable: el bucle sempre surt per un dels dos intents")


def _carrega_llico(id_llico: str) -> Llico:
    """La lliçó del catàleg, o `ErrorResum`.

    `obte_llico` és una funció de router i llença `HTTPException` amb un `detail` de
    text; aquí es converteix en l'error del domini perquè el router de R-1 el pugui
    tornar amb la mateixa forma `{codi, missatge}` que la resta d'endpoints.
    """
    try:
        return obte_llico(id_llico)
    except HTTPException as error:
        raise ErrorResum(
            f"No existeix cap lliçó amb l'identificador «{id_llico}».", "SENSE_LLICO"
        ) from error


async def obte_resum(id_llico: str) -> tuple[Resum, str]:
    """El resum d'una lliçó. Llença `ErrorResum` o `ErrorModel` si no es pot fer."""
    llico = _carrega_llico(id_llico)

    transcripcio, retallada = text_transcripcio(llico)
    if not transcripcio:
        raise ErrorResum(
            "Aquesta lliçó encara no té transcripció, així que no se'n pot fer el resum.",
            "SENSE_TRANSCRIPCIO",
        )
    if retallada:
        registre.info(
            "La transcripció de «%s» s'ha retallat a %d caràcters per al resum.",
            id_llico,
            MAXIM_CARACTERS_TRANSCRIPCIO,
        )

    return await _amb_cache(clau_cache(id_llico, transcripcio), lambda: _genera(transcripcio))


__all__ = [
    "CODI_OK",
    "CODI_RESPOSTA_ILLEGIBLE",
    "MAXIM_CARACTERS_TRANSCRIPCIO",
    "TEXT_PLANTILLA",
    "ErrorModel",
    "ErrorResum",
    "Resum",
    "ResumCru",
    "buida_cache",
    "clau_cache",
    "llegeix_resum",
    "munta_resum",
    "obte_resum",
    "plantilla_per_defecte",
    "text_transcripcio",
]
