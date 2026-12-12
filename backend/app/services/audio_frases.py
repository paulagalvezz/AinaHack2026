"""Àudio de la frase (A-10): «com ho diu ell» i «com sona clar».

Dues versions de la mateixa frase que es comparen entre elles:

- **original**: el retall de l'àudio del vídeo entre `segment.inici` i `segment.fi`.
  No hi intervé cap model; és només ffmpeg i ha de ser immediat.
- **clar**: la mateixa frase llegida per Matxa, a velocitat normal.

Les dues es demanen **per separat** (una crida per versió) a propòsit: el retall triga
mil·lisegons i Matxa pot trigar segons, i una no ha d'esperar mai l'altra.

Com a A-9, el fitxer es genera un cop, es desa a `media/` i aquí només es torna la
**URL**: qui el serveix és el servidor de fitxers estàtics, que respon les peticions per
rang (CLAUDE.md §6).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.contracte import Llico, Segment
from app.llm.client_aina import ErrorModel
from app.llm.client_matxa import FORMAT, MODEL_TTS, VEU, sintetitza
from app.pipeline.ffmpeg_eines import ErrorFfmpeg, retalla_audio
from app.routers.cataleg import carrega_catalog

registre = logging.getLogger(__name__)

ARREL_REPO = Path(__file__).resolve().parents[3]
CARPETA_MITJANS = ARREL_REPO / "media"
CARPETA_RETALLS = CARPETA_MITJANS / "retalls-segments"
CARPETA_CLARES = CARPETA_MITJANS / "audio-frases"
PREFIX_RETALLS = "/media/retalls-segments"
PREFIX_CLARES = "/media/audio-frases"

# El retall surt de `retalla_audio`, que sempre escriu WAV.
EXTENSIO_RETALL = "wav"

Versio = Literal["original", "clar"]

# Els temps vénen del tall per silencis: `inici` és on arrenca la veu, i tallar-hi just
# a sobre es menja el primer fonema. Un marge petit als dos costats fa que la frase
# soni sencera sense arrossegar la del costat.
MARGE_S = 0.12

# La guia diu de Matxa que, per a textos llargs, s'enviï «una frase cada vegada»; no
# dona cap límit de caràcters, i aquí no se n'inventa cap. Això és prudència nostra: un
# segment de la canonada és una frase, i si en surt un de desmesurat (una transcripció
# que no ha trobat cap silenci) val més llegir-ne el començament que esperar una
# petició que pot esgotar el temps. Amb el catàleg actual la frase més llarga en té 209.
MAXIM_CARACTERS = 320


class AudioFrase(BaseModel):
    """URL d'una de les dues versions.

    `truncat` només pot ser cert a la versió clara: avisa que Matxa no ha llegit la
    frase sencera, perquè la pantalla ho pugui dir.
    """

    url: str
    truncat: bool = False


class ErrorSegment(Exception):
    """La lliçó o el segment demanats no existeixen. El missatge ja és en català."""

    def __init__(self, missatge: str, codi: str = "SENSE_SEGMENT") -> None:
        super().__init__(missatge)
        self.missatge = missatge
        self.codi = codi


# ───────────────────────────── localitzar el segment ──────────────────────────────


def cerca_segment(id_llico: str, index_segment: int) -> tuple[Llico, Segment]:
    """La lliçó i el segment, o `ErrorSegment`.

    Els temps i el text **surten d'aquí**, no de la petició: així el retall no pot
    demanar un tros arbitrari del vídeo i el text que llegeix Matxa és exactament el
    de la transcripció.
    """
    for llico in carrega_catalog():
        if llico.id != id_llico:
            continue
        if not 0 <= index_segment < len(llico.segments):
            raise ErrorSegment("Aquesta lliçó no té la frase que s'ha demanat.")
        return llico, llico.segments[index_segment]
    raise ErrorSegment(f"No existeix cap lliçó amb l'identificador «{id_llico}».")


def ruta_del_mitja(llico: Llico) -> Path:
    """El fitxer de `media/` que hi ha darrere de `mitja_url`.

    `mitja_url` ve del catàleg, però es comprova igualment que el camí resultant quedi
    dins de `media/`: un JSON amb `../` no ha de poder llegir res de fora.
    """
    ruta_url = llico.mitja_url.split("?", 1)[0]
    if not ruta_url.startswith("/media/"):
        raise ErrorSegment("Aquesta lliçó no té un mitjà que es pugui retallar.", "SENSE_MITJA")

    candidat = (CARPETA_MITJANS / ruta_url.removeprefix("/media/")).resolve()
    if not candidat.is_relative_to(CARPETA_MITJANS.resolve()):
        raise ErrorSegment("Aquesta lliçó no té un mitjà que es pugui retallar.", "SENSE_MITJA")
    return candidat


def talls_del_segment(llico: Llico, segment: Segment) -> tuple[float, float]:
    """`(inici, fi)` del retall, amb el marge aplicat i encaixat dins del mitjà."""
    final_maxim = llico.durada if llico.durada > 0 else segment.fi + MARGE_S
    inici = max(0.0, segment.inici - MARGE_S)
    fi = min(final_maxim, segment.fi + MARGE_S)
    return inici, fi


# ──────────────────────────────── claus i adreces ─────────────────────────────────


def _neteja(text: str) -> str:
    return " ".join(text.split())


def text_per_llegir(segment: Segment) -> tuple[str, bool]:
    """El text que se li envia a Matxa i si s'ha hagut d'escurçar.

    Es talla per l'últim espai, no enmig d'una paraula, i no s'hi afegeix cap caràcter:
    tot el que entra al model és text de la transcripció.
    """
    net = _neteja(segment.text)
    if len(net) <= MAXIM_CARACTERS:
        return net, False
    tallat = net[:MAXIM_CARACTERS]
    espai = tallat.rfind(" ")
    if espai > 0:
        tallat = tallat[:espai]
    return tallat.rstrip(" ,;:-—"), True


def clau_original(llico: Llico, segment: Segment) -> str:
    """Nom de fitxer determinista del retall.

    Hi entren el mitjà i els dos temps ja amb el marge: si algun dia canvia `MARGE_S`,
    els retalls vells no es confonen amb els nous.
    """
    inici, fi = talls_del_segment(llico, segment)
    llavor = f"{llico.mitja_url}|{inici:.3f}|{fi:.3f}|{EXTENSIO_RETALL}"
    return hashlib.sha1(llavor.encode("utf-8")).hexdigest()[:20]


def clau_clara(segment: Segment) -> str:
    """Nom de fitxer determinista de la versió de Matxa.

    Depèn **del text**, no de la lliçó: la mateixa frase a dues lliçons sona igual i es
    paga un sol cop. La puntuació sí que compta, perquè canvia l'entonació.
    """
    text, _ = text_per_llegir(segment)
    llavor = f"{MODEL_TTS}|{VEU}|{FORMAT}|{text}"
    return hashlib.sha1(llavor.encode("utf-8")).hexdigest()[:20]


def ruta_original(llico: Llico, segment: Segment, carpeta: Path | None = None) -> Path:
    return (carpeta or CARPETA_RETALLS) / f"{clau_original(llico, segment)}.{EXTENSIO_RETALL}"


def ruta_clara(segment: Segment, carpeta: Path | None = None) -> Path:
    return (carpeta or CARPETA_CLARES) / f"{clau_clara(segment)}.{FORMAT}"


def url_original(llico: Llico, segment: Segment) -> str:
    return f"{PREFIX_RETALLS}/{clau_original(llico, segment)}.{EXTENSIO_RETALL}"


def url_clara(segment: Segment) -> str:
    return f"{PREFIX_CLARES}/{clau_clara(segment)}.{FORMAT}"


# ────────────────────────────── generació amb cache ───────────────────────────────

_en_curs: dict[str, asyncio.Task[None]] = {}


async def _assegura_fitxer(ruta: Path, genera: Callable[[Path], Awaitable[None]]) -> None:
    """Deixa el fitxer a disc, i només un cop.

    Mateix patró que A-9: un fitxer buit és una escriptura interrompuda i no compta com
    a cache, i dues peticions alhora de la mateixa frase comparteixen la feina.
    """
    if ruta.exists() and ruta.stat().st_size > 0:
        return

    clau = str(ruta)
    tasca = _en_curs.get(clau)
    if tasca is None:
        tasca = asyncio.create_task(genera(ruta))
        _en_curs[clau] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(clau, None))
    # `shield`: si qui ha demanat primer tanca la targeta, la feina ja començada acaba.
    await asyncio.shield(tasca)


def _ruta_temporal(ruta: Path) -> Path:
    """Temporal **amb la mateixa extensió**: ffmpeg tria el format pel nom del fitxer."""
    return ruta.with_name(f"{ruta.stem}.{os.getpid()}.tmp{ruta.suffix}")


async def _genera_retall(llico: Llico, segment: Segment, ruta: Path) -> None:
    origen = ruta_del_mitja(llico)
    if not origen.is_file():
        raise ErrorSegment("El vídeo d'aquesta lliçó no és al servidor.", "SENSE_MITJA")

    inici, fi = talls_del_segment(llico, segment)
    if fi <= inici:
        raise ErrorSegment("Aquesta frase no té durada per retallar.", "SENSE_DURADA")

    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = _ruta_temporal(ruta)
    try:
        # ffmpeg bloqueja: va a un fil per no aturar el bucle d'esdeveniments.
        await asyncio.to_thread(retalla_audio, origen, inici, fi, temporal)
    except ErrorFfmpeg as error:
        temporal.unlink(missing_ok=True)
        registre.warning("No s'ha pogut retallar el segment: %s", error)
        raise ErrorModel(
            "No s'ha pogut retallar aquest tros del vídeo.", "SENSE_RETALL"
        ) from error
    temporal.replace(ruta)


async def _genera_clar(segment: Segment, ruta: Path) -> None:
    text, _ = text_per_llegir(segment)
    bytes_audio = await sintetitza(text)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = _ruta_temporal(ruta)
    temporal.write_bytes(bytes_audio)
    temporal.replace(ruta)


async def obte_audio_original(llico: Llico, segment: Segment) -> AudioFrase:
    """El retall de l'àudio del vídeo. Cap crida a cap model."""
    ruta = ruta_original(llico, segment)
    await _assegura_fitxer(ruta, lambda desti: _genera_retall(llico, segment, desti))
    return AudioFrase(url=url_original(llico, segment))


async def obte_audio_clar(segment: Segment) -> AudioFrase:
    """La frase llegida per Matxa, a velocitat normal."""
    _, truncat = text_per_llegir(segment)
    ruta = ruta_clara(segment)
    await _assegura_fitxer(ruta, lambda desti: _genera_clar(segment, desti))
    return AudioFrase(url=url_clara(segment), truncat=truncat)


async def obte_audio_frase(id_llico: str, index_segment: int, versio: Versio) -> AudioFrase:
    """Punt d'entrada del router: localitza el segment i genera la versió demanada."""
    llico, segment = cerca_segment(id_llico, index_segment)
    if versio == "original":
        return await obte_audio_original(llico, segment)
    return await obte_audio_clar(segment)
