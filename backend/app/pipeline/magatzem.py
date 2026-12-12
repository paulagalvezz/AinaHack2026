"""Magatzem de les lliçons que la canonada genera en calent — B-15a i B-16.

Les lliçons precalculades viuen a `catalog/`, que **es versiona**: són les que
l'equip tria, revisa i porta a la demo. Les que surten d'un enllaç que ha enganxat
un usuari no hi poden anar o acabarien al repositori, així que viuen aquí, a
`data/llicons/<id>.json`, que no es versiona.

La transcripció es desa primer a SQLite i després al JSON. Si el JSON falla o es
perd, SQLite conserva els temps i el text i permet recuperar la lliçó sense
tornar a transcriure, també després de reiniciar el servidor (B-16).

⚠️ **Res d'aquí pot tombar el catàleg.** El catàleg precalculat és la xarxa de
seguretat de la demo (CLAUDE.md §4, decisió 3): si la carpeta no existeix, és buida
o té un JSON corromput, `carrega_generades()` torna el que pot i ho avisa al
registre. D'aquest mòdul no en surt mai cap excepció cap al router.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from pydantic import ValidationError

from app.contracte import Llico
from app.services import transcripcions

ARREL_REPO = Path(__file__).resolve().parents[3]
CARPETA_LLICONS = ARREL_REPO / "data" / "llicons"


def _avisa(missatge: str) -> None:
    """Avís al registre que no pot petar per la codificació de la consola.

    A Windows la consola és cp1252 i aquí s'hi escriuen noms de fitxer i textos
    d'error que no sempre hi caben. Un avís no pot ser mai el que trenca res.
    """
    flux = sys.stdout
    if flux is None:
        return
    codificacio = getattr(flux, "encoding", None) or "utf-8"
    try:
        flux.write(
            missatge.encode(codificacio, "replace").decode(codificacio, "replace") + "\n"
        )
    except Exception:  # noqa: BLE001
        pass


def _identificador_valid(id_llico: str) -> bool:
    """Un identificador que no pugui sortir de la carpeta.

    Els identificadors els fabrica `fes_identificador()` i ja són lletres, xifres i
    guions, però aquí hi arriben valors que vénen d'una URL: val més comprovar-ho
    que confiar-hi.
    """
    net = id_llico.strip()
    return bool(net) and net not in {".", ".."} and not set(net) & set("/\\:*?\"<>|")


def ruta_llico(id_llico: str) -> Path | None:
    if not _identificador_valid(id_llico):
        return None
    return CARPETA_LLICONS / f"{id_llico.strip()}.json"


def desa_llico(llico: Llico) -> Path | None:
    """Escriu la lliçó validada, primer a SQLite i després al JSON atòmic.

    Es valida abans d'escriure perquè el router descarta en silenci qualsevol JSON
    que no passi el contracte, i descobrir-ho al navegador és molt pitjor que
    descobrir-ho aquí. S'escriu a un fitxer provisional i es mou: un tall al mig no
    pot deixar mitja lliçó al disc. Retorna la ruta de SQLite si només s'ha pogut
    desar allà: la lliçó continua sent recuperable pel catàleg.
    """
    desti = ruta_llico(llico.id)
    if desti is None:
        _avisa(f"[magatzem] Identificador no vàlid, no es desa la lliçó: {llico.id!r}")
        return None
    bd = transcripcions.ruta_bd(CARPETA_LLICONS)
    desada_bd = False
    try:
        validada = Llico.model_validate(llico.model_dump())
        try:
            desada_bd = transcripcions.desa(validada, bd)
        except (sqlite3.Error, OSError, ValueError) as error:
            _avisa(f"[magatzem] No s'ha pogut desar la transcripció a SQLite: {error}")
        CARPETA_LLICONS.mkdir(parents=True, exist_ok=True)
        provisional = desti.with_suffix(".json.tmp")
        provisional.write_text(
            validada.model_dump_json(indent=2, exclude_none=False), encoding="utf-8"
        )
        provisional.replace(desti)
    except (ValidationError, OSError) as error:
        _avisa(f"[magatzem] No s'ha pogut desar la lliçó «{llico.id}»: {error}")
        return bd if desada_bd else None
    return desti


def llegeix_llico(id_llico: str) -> Llico | None:
    """Recupera el JSON o SQLite; migra els JSON anteriors en llegir-los."""
    ruta = ruta_llico(id_llico)
    if ruta is None:
        return None
    llico = _carrega_fitxer(ruta) if ruta.is_file() else None
    bd = transcripcions.ruta_bd(CARPETA_LLICONS)
    try:
        if llico is not None:
            transcripcions.desa(llico, bd)
            return llico
        return transcripcions.carrega(id_llico, bd)
    except (sqlite3.Error, OSError, ValueError) as error:
        _avisa(f"[magatzem] No s'ha pogut consultar la transcripció a SQLite: {error}")
        return llico


def _carrega_fitxer(ruta: Path) -> Llico | None:
    try:
        return Llico.model_validate_json(ruta.read_text(encoding="utf-8"))
    except (ValidationError, json.JSONDecodeError, OSError, ValueError) as error:
        _avisa(f"[magatzem] S'ignora {ruta.name}: {error}")
        return None


def carrega_generades() -> list[Llico]:
    """Totes les lliçons generades, de la més recent a la més antiga.

    Mai llença: una carpeta que no hi és o un fitxer corromput valen zero lliçons,
    no un catàleg caigut.
    """
    try:
        fitxers = sorted(
            CARPETA_LLICONS.glob("*.json"),
            key=lambda ruta: ruta.stat().st_mtime,
            reverse=True,
        )
    except OSError as error:
        _avisa(f"[magatzem] No s'ha pogut llegir {CARPETA_LLICONS}: {error}")
        return []

    llicons = [_carrega_fitxer(ruta) for ruta in fitxers]
    trobades = [llico for llico in llicons if llico is not None]
    try:
        bd = transcripcions.ruta_bd(CARPETA_LLICONS)
        vistes = {llico.id for llico in trobades}
        for ident in transcripcions.llista_ids(bd):
            if ident not in vistes:
                llico = transcripcions.carrega(ident, bd)
                if llico is not None:
                    trobades.append(llico)
    except (sqlite3.Error, OSError, ValueError) as error:
        _avisa(f"[magatzem] No s'han pogut llistar les transcripcions de SQLite: {error}")
    return trobades
