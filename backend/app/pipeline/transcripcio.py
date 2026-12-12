"""Transcripció dels trossos amb el Whisper català d'Aina.

Escrit seguint `AINA_Hack_2026__Guia_dels_models.html`, que és l'única font de veritat
per a aquesta crida: `POST /audio/transcriptions`, `multipart/form-data` amb `model`,
`language` i `file`, i **mai** `response_format=verbose_json` (torna el text buit).

⚠️ AVÍS: aquest mòdul no s'ha executat mai contra l'API. A la màquina no hi ha
`AINA_API_KEY`, així que el camí de xarxa no està verificat.
"""

from __future__ import annotations

import asyncio
import os
import random
import re
import string
import time
from collections.abc import Callable, Mapping
from pathlib import Path

import httpx

URL_BASE_PER_DEFECTE = "https://hackathon-api.applied-intelligence.bsc.es/v1"
MODEL_ASR = "whisper-large-v3-ca"
IDIOMA = "ca"

# Límits del servei: 60 peticions per minut i 20 alhora **per equip**, i la clau la
# compartim tres persones. Per això el valor per defecte és conservador.
SIMULTANIES_PER_DEFECTE = 5
PAUSA_ENTRE_PETICIONS_S = 1.5

INTENTS_MAXIMS = 4
ESPERA_INICIAL_S = 3.0
TEMPS_MAXIM_PETICIO_S = 180.0

_NOMES_PUNTUACIO = re.compile(rf"^[\s{re.escape(string.punctuation)}¿¡«»—–…·]*$")


class ErrorTranscripcio(RuntimeError):
    """Fallada en transcriure, amb el missatge ja en català."""


class ClauApiAbsent(ErrorTranscripcio):
    """Falta `AINA_API_KEY`. És un cas a part perquè es detecta abans de començar."""


_env_carregat = False


def _carrega_env() -> None:
    """Llegeix el `.env` de l'arrel del repositori si hi és.

    En aquest projecte el `.env` es versiona a posta (CLAUDE.md §7), així que la clau
    pot ser-hi encara que no estigui a l'entorn de la sessió. El que ja hi ha a
    l'entorn mana: `setdefault` no el trepitja.
    """
    global _env_carregat
    if _env_carregat:
        return
    _env_carregat = True
    fitxer = Path(__file__).resolve().parents[3] / ".env"
    if not fitxer.is_file():
        return
    for ratlla in fitxer.read_text(encoding="utf-8", errors="replace").splitlines():
        ratlla = ratlla.strip()
        if not ratlla or ratlla.startswith("#") or "=" not in ratlla:
            continue
        nom, _, valor = ratlla.partition("=")
        os.environ.setdefault(nom.strip(), valor.strip().strip("'\""))


def url_base() -> str:
    """La URL base del servei: la del `.env` si n'hi ha, si no la de la guia."""
    _carrega_env()
    return (os.environ.get("AINA_BASE_URL") or "").strip().strip("'\"") or URL_BASE_PER_DEFECTE


def obte_clau_api() -> str:
    """La clau, o un error entenedor abans de posar-se a treballar.

    Es crida al principi de tot perquè no es perdi mitja hora de talls i de crides
    per descobrir al final que no hi ha clau.
    """
    _carrega_env()
    clau = (os.environ.get("AINA_API_KEY") or "").strip().strip("'\"")
    if not clau:
        raise ClauApiAbsent(
            "Falta la clau de l'API d'Aina.\n"
            "  La canonada necessita la variable d'entorn AINA_API_KEY per cridar "
            f"{MODEL_ASR}.\n"
            "  Posa-la en aquesta sessió de PowerShell:\n"
            '      $env:AINA_API_KEY = "la-clau-de-l-equip"\n'
            "  o deixa-la al fitxer .env de l'arrel del repositori:\n"
            "      AINA_API_KEY=la-clau-de-l-equip\n"
            "  Si encara no la tens, executa l'ordre amb --sense-transcripcio: fa tot "
            "el tall i deixa els segments amb els temps reals i el text buit."
        )
    return clau


def text_es_buit(text: str) -> bool:
    """Cert si el que ha tornat el model no val la pena guardar."""
    return not text or bool(_NOMES_PUNTUACIO.match(text))


def _missatge_segons_codi(codi: int, cos: str) -> str:
    retalls = cos.strip()[:300]
    if codi == 401:
        return (
            "401: la clau de l'API no és vàlida. Comprova que AINA_API_KEY està ben "
            "escrita (sense cometes ni espais) i que és la clau d'aquest hackató."
        )
    if codi == 403:
        return (
            f"403: el model «{MODEL_ASR}» no està disponible per a aquesta clau. "
            "Comprova l'identificador exacte a GET /v1/models."
        )
    if codi == 400:
        return (
            "400: el servei ha rebutjat l'àudio (massa llarg o massa pesat). "
            f"Els trossos han de quedar molt per sota dels 10 minuts. Resposta: {retalls}"
        )
    return f"{codi}: resposta inesperada del servei. {retalls}"


class _Regulador:
    """Separa en el temps l'inici de les peticions, a banda del semàfor.

    El semàfor limita quantes n'hi ha alhora; això limita cada quant en surt una de
    nova, que és el que mira el límit de 60 per minut.
    """

    def __init__(self, pausa: float) -> None:
        self._pausa = pausa
        self._pany = asyncio.Lock()
        self._seguent = 0.0

    async def espera(self) -> None:
        async with self._pany:
            ara = time.monotonic()
            if ara < self._seguent:
                await asyncio.sleep(self._seguent - ara)
            self._seguent = max(ara, self._seguent) + self._pausa


async def _transcriu_un(
    client: httpx.AsyncClient,
    ruta: Path,
    capcaleres: Mapping[str, str],
    regulador: _Regulador,
) -> str:
    dades = ruta.read_bytes()
    espera = ESPERA_INICIAL_S
    ultim_error = ""

    for intent in range(1, INTENTS_MAXIMS + 1):
        await regulador.espera()
        try:
            resposta = await client.post(
                "/audio/transcriptions",
                headers=dict(capcaleres),
                data={"model": MODEL_ASR, "language": IDIOMA},
                files={"file": (ruta.name, dades, "audio/wav")},
            )
        except (httpx.TimeoutException, httpx.TransportError) as error:
            ultim_error = f"error de xarxa: {error}"
        else:
            if resposta.status_code == 200:
                try:
                    return str(resposta.json().get("text", "")).strip()
                except ValueError as error:
                    raise ErrorTranscripcio(
                        f"La resposta de «{ruta.name}» no és JSON: {error}"
                    ) from error
            if resposta.status_code in (401, 403, 400):
                raise ErrorTranscripcio(
                    _missatge_segons_codi(resposta.status_code, resposta.text)
                )
            if resposta.status_code == 429 or resposta.status_code >= 500:
                ultim_error = _missatge_segons_codi(resposta.status_code, resposta.text)
                reintent = resposta.headers.get("retry-after")
                if reintent:
                    try:
                        espera = max(espera, float(reintent))
                    except ValueError:
                        pass
            else:
                raise ErrorTranscripcio(
                    _missatge_segons_codi(resposta.status_code, resposta.text)
                )

        if intent < INTENTS_MAXIMS:
            # Retard creixent amb una mica d'atzar perquè les peticions que han xocat
            # alhora no tornin a xocar alhora.
            await asyncio.sleep(espera + random.uniform(0, 1))
            espera *= 2

    raise ErrorTranscripcio(
        f"No s'ha pogut transcriure «{ruta.name}» després de {INTENTS_MAXIMS} intents. "
        f"Últim error: {ultim_error}"
    )


async def transcriu_trossos(
    rutes: Mapping[int, Path],
    simultanies: int = SIMULTANIES_PER_DEFECTE,
    pausa: float = PAUSA_ENTRE_PETICIONS_S,
    en_acabar: Callable[[int, str], None] | None = None,
) -> dict[int, str]:
    """Transcriu els trossos pendents i en retorna el text per índex.

    `en_acabar` es crida després de cada tros; serveix per desar el progrés a disc i
    no haver de recomençar pel tros 1 si peta al 30.
    """
    if not rutes:
        return {}

    clau = obte_clau_api()
    capcaleres = {"Authorization": f"Bearer {clau}"}
    semafor = asyncio.Semaphore(max(1, simultanies))
    regulador = _Regulador(max(0.0, pausa))
    resultats: dict[int, str] = {}
    pany = asyncio.Lock()

    async with httpx.AsyncClient(base_url=url_base(), timeout=TEMPS_MAXIM_PETICIO_S) as client:

        async def treballa(index: int, ruta: Path) -> None:
            async with semafor:
                text = await _transcriu_un(client, ruta, capcaleres, regulador)
            async with pany:
                resultats[index] = text
                if en_acabar is not None:
                    en_acabar(index, text)

        tasques = [
            asyncio.create_task(treballa(index, ruta))
            for index, ruta in sorted(rutes.items())
        ]
        try:
            await asyncio.gather(*tasques)
        except BaseException:
            for tasca in tasques:
                tasca.cancel()
            await asyncio.gather(*tasques, return_exceptions=True)
            raise

    return resultats
