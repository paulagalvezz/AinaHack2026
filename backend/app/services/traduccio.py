"""Traducció completa, per paràgrafs, amb temps originals i cache persistent."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.contracte import Segment
from app.llm.client_aina import ErrorModel
from app.llm.client_salamandra import ErrorTraduccioTallada, demana_traduccio
from app.services import idiomes

registre = logging.getLogger(__name__)
VERSIO = "salamandra-ta-7b-segments-v2"
VERSIO_TEXT = "salamandra-ta-7b-text-v1"
# Pressupost conservador en bytes UTF-8: com a màxim un token per byte, més
# el prompt i 4096 de sortida. El context total queda per sota de 8192.
MAX_BYTES_TEXT = 2800
RUTA_BD = Path(os.environ.get("AINAHACK_BD_TRANSCRIPCIONS") or Path(__file__).resolve().parents[3] / "data" / "transcripcions.db")
_en_curs: dict[tuple[int, str], asyncio.Task] = {}


class ErrorTraduccio(Exception):
    def __init__(self, missatge: str, codi: str) -> None:
        super().__init__(missatge)
        self.missatge, self.codi = missatge, codi


class Traduccio(BaseModel):
    idioma: str
    segments: list[Segment]
    codi: Literal["ok"] = "ok"


def idiomes_disponibles() -> list[dict[str, str]]:
    return idiomes.llista()


def _carrega_llico(ident: str):
    # Import local: el router de catàleg no depèn del router que exposa traducció.
    from app.routers.cataleg import carrega_catalog
    return next((l for l in carrega_catalog() if l.id == ident), None)


def _clau(llico, idioma: str) -> str:
    cos = json.dumps([VERSIO, llico.id, idioma,
                      [s.model_dump() for s in llico.segments]], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(cos.encode("utf-8")).hexdigest()


def _llegeix(clau: str) -> str | None:
    if not RUTA_BD.is_file():
        return None
    try:
        with closing(sqlite3.connect(f"{RUTA_BD.resolve().as_uri()}?mode=ro", uri=True)) as con:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name='traduccions'").fetchone():
                return None
            fila = con.execute("SELECT resposta FROM traduccions WHERE clau=?", (clau,)).fetchone()
    except (sqlite3.Error, OSError):
        registre.warning("No s'ha pogut llegir la cache de traduccions.")
        return None
    return fila[0] if fila else None


def _llegeix_cache(clau: str, llico, idioma: str) -> Traduccio | None:
    desada = _llegeix(clau)
    if desada is None:
        return None
    try:
        resposta = Traduccio.model_validate_json(desada)
        if resposta.idioma != idioma or len(resposta.segments) != len(llico.segments):
            return None
        if any((a.inici, a.fi) != (b.inici, b.fi) or not b.text.strip()
               for a, b in zip(llico.segments, resposta.segments)):
            return None
        return resposta
    except ValueError:
        registre.warning("No s'ha pogut llegir la cache de traduccions.")
        return None


def _desa(clau: str, valor: str) -> None:
    try:
        RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(RUTA_BD, timeout=5)) as con:
            con.execute("CREATE TABLE IF NOT EXISTS traduccions (clau TEXT PRIMARY KEY,resposta TEXT NOT NULL)")
            con.execute("INSERT OR REPLACE INTO traduccions VALUES (?,?)", (clau, valor))
            con.commit()
    except (sqlite3.Error, OSError):
        registre.warning("No s'ha pogut desar la cache de traduccions.")


def _desa_cache(clau: str, resposta: Traduccio) -> None:
    _desa(clau, resposta.model_dump_json())


def trosseja(text: str, maxim: int = MAX_BYTES_TEXT) -> list[str]:
    """Parteix sense perdre caràcters, també quan una sola paraula és massa llarga."""
    trossos = []
    while len(text.encode("utf-8")) > maxim:
        mida = 0
        for i, caracter in enumerate(text):
            mida += len(caracter.encode("utf-8"))
            if mida > maxim:
                break
        tall = max(text.rfind("\n", 0, i), text.rfind(" ", 0, i))
        if tall < i // 2:
            tall = i
        trossos.append(text[:tall])
        text = text[tall:]
    if text:
        trossos.append(text)
    return trossos


async def _tradueix_bloc(textos: list[str], desti: str) -> list[str]:
    try:
        traduit = await demana_traduccio("\n\n".join(textos), desti)
    except ErrorTraduccioTallada:
        if len(textos) == 1:
            text = textos[0]
            if len(text) < 80:
                raise
            parts = trosseja(text, max(8, len(text.encode("utf-8")) // 2))
            traduïdes = [await _tradueix_bloc([part], desti) for part in parts]
            return [" ".join(part for lot in traduïdes for part in lot)]
    else:
        parts = re.split(r"\n\s*\n", traduit)
        if len(parts) == len(textos) and all(p.strip() for p in parts):
            return [p.strip() for p in parts]
        if len(textos) == 1:
            return [traduit]
    # La traducció va sota el subtítol original: si el model no conserva els
    # paràgrafs, es redueix el lot fins a traduir cada fragment individualment.
    mig = len(textos) // 2
    return await _tradueix_bloc(textos[:mig], desti) + await _tradueix_bloc(textos[mig:], desti)


async def _genera(llico, idioma: str, clau: str) -> Traduccio:
    unitats = [(i, tros) for i, s in enumerate(llico.segments)
               for tros in trosseja(" ".join(s.text.split()))]
    traduïdes: list[list[str]] = [[] for _ in llico.segments]
    pos = 0
    while pos < len(unitats):
        lot, mida = [], 0
        while pos < len(unitats):
            unitat = unitats[pos]
            cost = len(unitat[1].encode("utf-8")) + (2 if lot else 0)
            if lot and mida + cost > MAX_BYTES_TEXT:
                break
            lot.append(unitat)
            mida += cost
            pos += 1
        lot_traduit = await _tradueix_bloc([text for _, text in lot], idiomes.NOMS_SALAMANDRA[idioma])
        for (i, _), text in zip(lot, lot_traduit):
            traduïdes[i].append(text)
    resposta = Traduccio(idioma=idioma, segments=[
        Segment(inici=s.inici, fi=s.fi, text=" ".join(parts))
        for s, parts in zip(llico.segments, traduïdes)
    ])
    if any(not s.text.strip() for s in resposta.segments):
        raise ErrorModel("No s'ha pogut traduir tota la transcripció.", "TRADUCCIO_INCOMPLETA")
    await asyncio.to_thread(_desa_cache, clau, resposta)
    return resposta


async def tradueix_text(text: str, idioma: str) -> str:
    if not idiomes.es_suportat(idioma):
        raise ErrorTraduccio("Aquest idioma de traducció no està disponible.", "IDIOMA_NO_ADMES")
    clau = hashlib.sha256(json.dumps([VERSIO_TEXT, idioma, text], ensure_ascii=False).encode("utf-8")).hexdigest()
    desada = await asyncio.to_thread(_llegeix, clau)
    if desada is not None:
        return desada
    traduccio = " ".join(await _tradueix_bloc(trosseja(text), idiomes.NOMS_SALAMANDRA[idioma]))
    await asyncio.to_thread(_desa, clau, traduccio)
    return traduccio


async def obte_traduccio(id_llico: str, idioma: str) -> Traduccio:
    if not idiomes.es_suportat(idioma):
        raise ErrorTraduccio("Aquest idioma de traducció no està disponible.", "IDIOMA_NO_ADMES")
    llico = await asyncio.to_thread(_carrega_llico, id_llico)
    if llico is None:
        raise ErrorTraduccio("No existeix cap lliçó amb aquest identificador.", "SENSE_LLICO")
    if not llico.segments or any(not s.text.strip() for s in llico.segments):
        raise ErrorTraduccio("La lliçó encara no té una transcripció completa.", "SENSE_TRANSCRIPCIO")
    clau = _clau(llico, idioma)
    existent = await asyncio.to_thread(_llegeix_cache, clau, llico, idioma)
    if existent is not None:
        return existent
    identificador = (id(asyncio.get_running_loop()), clau)
    tasca = _en_curs.get(identificador)
    if tasca is None:
        tasca = asyncio.create_task(_genera(llico, idioma, clau))
        _en_curs[identificador] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(identificador, None))
    return await asyncio.shield(tasca)
