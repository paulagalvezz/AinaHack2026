"""Àudio de la paraula (A-9): dues versions, normal i lenta, amb cache a disc.

El fitxer es genera un cop amb Matxa i es desa a `media/audio-paraules/`; el servidor
de fitxers estàtics (`/media`) el serveix amb peticions per rang i cache, així que
aquí només es torna la **URL**, mai els bytes (CLAUDE.md §6).

El mòdul no sap res de FastAPI: el router hi posa els codis d'estat.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
from pathlib import Path

from pydantic import BaseModel

from app.llm.client_matxa import FORMAT, MODEL_TTS, VEU, sintetitza
from app.services.explicacions import normalitza_paraula

registre = logging.getLogger(__name__)

ARREL_REPO = Path(__file__).resolve().parents[3]
CARPETA_AUDIO = ARREL_REPO / "media" / "audio-paraules"
PREFIX_URL = "/media/audio-paraules"

VELOCITAT_NORMAL = 1.0
# Provat contra l'API: amb 0,7 el fitxer dura ~42% més i es nota prou per encaixar
# cada síl·laba sense que soni arrossegat.
VELOCITAT_LENTA = 0.7


class AudiosParaula(BaseModel):
    """URLs de les dues versions. Una és `None` si no s'ha pogut generar."""

    normal_url: str | None
    lent_url: str | None


def clau_audio(paraula: str, velocitat: float) -> str:
    """Nom de fitxer determinista a partir de la paraula i la velocitat.

    Entra també el model, la veu i el format: si algun dia canvien, els fitxers vells no
    es confonen amb els nous. «Delicte,» i «delicte» són el mateix so, i per això es
    normalitza.
    """
    net = " ".join(normalitza_paraula(paraula).split())
    llavor = f"{MODEL_TTS}|{VEU}|{FORMAT}|{velocitat:.2f}|{net}"
    return hashlib.sha1(llavor.encode("utf-8")).hexdigest()[:20]


def ruta_audio(paraula: str, velocitat: float, carpeta: Path | None = None) -> Path:
    return (carpeta or CARPETA_AUDIO) / f"{clau_audio(paraula, velocitat)}.{FORMAT}"


def url_audio(paraula: str, velocitat: float) -> str:
    return f"{PREFIX_URL}/{clau_audio(paraula, velocitat)}.{FORMAT}"


_en_curs: dict[str, asyncio.Task[None]] = {}


async def _assegura_fitxer(paraula: str, velocitat: float, carpeta: Path | None = None) -> None:
    """Deixa el fitxer a disc. Si ja hi és **no crida Matxa**."""
    ruta = ruta_audio(paraula, velocitat, carpeta)
    # Un fitxer buit seria d'una escriptura interrompuda: no compta.
    if ruta.exists() and ruta.stat().st_size > 0:
        return

    clau = str(ruta)
    tasca = _en_curs.get(clau)
    if tasca is None:
        tasca = asyncio.create_task(_genera(paraula, velocitat, ruta))
        _en_curs[clau] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(clau, None))
    # `shield`: si qui ha demanat primer tanca la pestanya, la crida ja pagada acaba.
    await asyncio.shield(tasca)


async def _genera(paraula: str, velocitat: float, ruta: Path) -> None:
    text = paraula.strip()
    bytes_audio = await sintetitza(text, velocitat=velocitat)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # Es escriu a un temporal i es reanomena: el servidor estàtic no ha de veure mai un
    # fitxer a mitges.
    temporal = ruta.with_name(f"{ruta.name}.{os.getpid()}.tmp")
    temporal.write_bytes(bytes_audio)
    temporal.replace(ruta)


async def obte_audios(paraula: str) -> AudiosParaula:
    """Les dues versions de la paraula, generades en paral·lel.

    Si una falla i l'altra no, torna la que hi ha: el control de la targeta només
    s'activa per a la que existeix. Si fallen les dues, llença l'error de la primera.
    """
    net = paraula.strip()
    versions = (VELOCITAT_NORMAL, VELOCITAT_LENTA)
    resultats = await asyncio.gather(
        *(_assegura_fitxer(net, v) for v in versions),
        return_exceptions=True,
    )

    urls: list[str | None] = []
    primer_error: BaseException | None = None
    for velocitat, resultat in zip(versions, resultats, strict=True):
        if isinstance(resultat, BaseException):
            primer_error = primer_error or resultat
            urls.append(None)
        else:
            urls.append(url_audio(net, velocitat))

    if all(u is None for u in urls) and primer_error is not None:
        raise primer_error
    if primer_error is not None:
        registre.warning("Només s'ha generat una de les dues versions de l'àudio")
    return AudiosParaula(normal_url=urls[0], lent_url=urls[1])
