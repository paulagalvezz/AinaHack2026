"""Endpoints del catàleg.

Llegeix els JSON de `catalog/` a cada petició. Amb 20 fitxers el cost és irrellevant
i evita haver de reiniciar el servidor cada cop que la canonada en regenera un.

A més de les precalculades, el catàleg llista les lliçons que la canonada ha generat
dels vídeos que porta la gent (B-15a). Viuen en una altra carpeta perquè `catalog/`
es versiona i aquelles no hi poden anar, però per a qui mira la graella són lliçons
igual: el frontend demana el mateix contracte i no sap d'on surt cadascuna
(CLAUDE.md §5).

⚠️ Les precalculades manen. Si el magatzem de les generades falla, torna zero
lliçons i aquí no es nota: el catàleg és la xarxa de seguretat de la demo
(CLAUDE.md §4, decisió 3).
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from app.contracte import Llico, ResumLlico
from app.pipeline.magatzem import carrega_generades
from app.services import llicons

CARPETA_CATALEG = Path(__file__).resolve().parents[3] / "catalog"

encaminador = APIRouter(prefix="/api/cataleg", tags=["cataleg"])


def _carrega_fitxer(ruta: Path) -> Llico | None:
    """Una lliçó malformada no ha de tombar tot el catàleg: se salta i s'avisa."""
    try:
        return Llico.model_validate_json(ruta.read_text(encoding="utf-8"))
    except (ValidationError, json.JSONDecodeError, OSError) as error:
        print(f"[cataleg] S'ignora {ruta.name}: {error}")
        return None


def _precalculades() -> list[Llico]:
    if not CARPETA_CATALEG.is_dir():
        return []
    rutes = sorted(
        ruta
        for ruta in CARPETA_CATALEG.glob("*.json")
        if ruta.name != "videos.json" and not ruta.name.startswith("_")
    )
    carregades = [_carrega_fitxer(ruta) for ruta in rutes]
    return [llico for llico in carregades if llico is not None]


def _de_videos() -> list[Llico]:
    try:
        trobades = (llicons.obte_llico(resum.id) for resum in llicons.llista_resums())
        return [llico for llico in trobades if llico is not None]
    except Exception as error:  # noqa: BLE001
        print(f"[cataleg] S'ignoren les lliçons de data/videos: {error}")
        return []


def _generades() -> list[Llico]:
    try:
        return carrega_generades()
    except Exception as error:  # noqa: BLE001
        print(f"[cataleg] S'ignoren les lliçons generades: {error}")
        return []


def _afegeix_noves(llicons_: list[Llico], noves: list[Llico]) -> None:
    vistes = {llico.id for llico in llicons_}
    for llico in noves:
        if llico.id not in vistes:
            vistes.add(llico.id)
            llicons_.append(llico)


def carrega_catalog() -> list[Llico]:
    """Les precalculades, després les de `data/videos` i, darrere, les que ha portat la gent.

    Si un identificador coincideix, mana la font que va abans.
    """
    llicons_ = _precalculades()
    _afegeix_noves(llicons_, _de_videos())
    _afegeix_noves(llicons_, _generades())
    return llicons_


def _resum(llico: Llico) -> ResumLlico:
    return ResumLlico(**{camp: getattr(llico, camp) for camp in ResumLlico.model_fields})


@encaminador.get("", response_model=list[ResumLlico])
@encaminador.get("/", response_model=list[ResumLlico], include_in_schema=False)
def llista_cataleg() -> list[ResumLlico]:
    precalculades = {llico.id: llico for llico in _precalculades()}
    try:
        de_videos = llicons.llista_resums()
    except Exception as error:  # noqa: BLE001
        print(f"[cataleg] S'ignoren les lliçons de data/videos: {error}")
        de_videos = []
    resums = [
        _resum(precalculades.pop(resum.id)) if resum.id in precalculades else resum
        for resum in de_videos
    ]
    vistes = {resum.id for resum in resums}
    for llico in list(precalculades.values()) + _generades():
        if llico.id not in vistes:
            vistes.add(llico.id)
            resums.append(_resum(llico))
    return resums


@encaminador.get("/{id_llico}", response_model=Llico)
def obte_llico(id_llico: str) -> Llico:
    for llico in _precalculades():
        if llico.id == id_llico:
            return llico
    try:
        llico_video = llicons.obte_llico(id_llico)
    except Exception as error:  # noqa: BLE001
        print(f"[cataleg] S'ignoren les lliçons de data/videos: {error}")
        llico_video = None
    if llico_video is not None:
        return llico_video
    for llico in _generades():
        if llico.id == id_llico:
            return llico
    raise HTTPException(status_code=404, detail=f"No existeix cap lliçó amb l'identificador «{id_llico}».")
