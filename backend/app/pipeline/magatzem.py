"""Magatzem de les lliçons que la canonada genera en calent — B-15a i B-16.

Les lliçons precalculades viuen a `catalog/`, que **es versiona**: són les que
l'equip tria, revisa i porta a la demo. Les que surten d'un enllaç que ha enganxat
un usuari no hi poden anar o acabarien al repositori, així que viuen aquí, a
`data/llicons/<id>.json`, que no es versiona.

Desar-les a disc i no en memòria és el que fa que una lliçó processada un cop ho
estigui per sempre: el servidor es pot reiniciar i tornar a enganxar la mateixa URL
surt a l'instant, sense tornar a transcriure ni gastar una sola crida (B-16).

⚠️ **Res d'aquí pot tombar el catàleg.** El catàleg precalculat és la xarxa de
seguretat de la demo (CLAUDE.md §4, decisió 3): si la carpeta no existeix, és buida
o té un JSON corromput, `carrega_generades()` torna el que pot i ho avisa al
registre. D'aquest mòdul no en surt mai cap excepció cap al router.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from app.contracte import Llico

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
    """Escriu la lliçó, validada i de manera atòmica.

    Es valida abans d'escriure perquè el router descarta en silenci qualsevol JSON
    que no passi el contracte, i descobrir-ho al navegador és molt pitjor que
    descobrir-ho aquí. S'escriu a un fitxer provisional i es mou: un tall al mig no
    pot deixar mitja lliçó al disc.
    """
    desti = ruta_llico(llico.id)
    if desti is None:
        _avisa(f"[magatzem] Identificador no vàlid, no es desa la lliçó: {llico.id!r}")
        return None
    try:
        validada = Llico.model_validate(llico.model_dump())
        CARPETA_LLICONS.mkdir(parents=True, exist_ok=True)
        provisional = desti.with_suffix(".json.tmp")
        provisional.write_text(
            validada.model_dump_json(indent=2, exclude_none=False), encoding="utf-8"
        )
        provisional.replace(desti)
    except (ValidationError, OSError) as error:
        _avisa(f"[magatzem] No s'ha pogut desar la lliçó «{llico.id}»: {error}")
        return None
    return desti


def llegeix_llico(id_llico: str) -> Llico | None:
    """La lliçó ja generada amb aquest identificador, si encara és al disc i val."""
    ruta = ruta_llico(id_llico)
    if ruta is None or not ruta.is_file():
        return None
    return _carrega_fitxer(ruta)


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
        if not CARPETA_LLICONS.is_dir():
            return []
        fitxers = sorted(
            CARPETA_LLICONS.glob("*.json"),
            key=lambda ruta: ruta.stat().st_mtime,
            reverse=True,
        )
    except OSError as error:
        _avisa(f"[magatzem] No s'ha pogut llegir {CARPETA_LLICONS}: {error}")
        return []

    llicons = [_carrega_fitxer(ruta) for ruta in fitxers]
    return [llico for llico in llicons if llico is not None]
