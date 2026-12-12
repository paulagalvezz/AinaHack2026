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
    llicons = [_carrega_fitxer(ruta) for ruta in sorted(CARPETA_CATALEG.glob("*.json"))]
    return [llico for llico in llicons if llico is not None]


def carrega_catalog() -> list[Llico]:
    """Les precalculades primer i, darrere, les que ha portat la gent.

    Si un identificador coincidís, mana la precalculada: és la que l'equip ha
    revisat i la que ha de sortir a la demo.
    """
    llicons = _precalculades()
    try:
        generades = carrega_generades()
    except Exception as error:  # noqa: BLE001 — el catàleg no el tomba ningú
        print(f"[cataleg] S'ignoren les lliçons generades: {error}")
        return llicons

    vistes = {llico.id for llico in llicons}
    for generada in generades:
        if generada.id not in vistes:
            vistes.add(generada.id)
            llicons.append(generada)
    return llicons


@encaminador.get("", response_model=list[ResumLlico])
@encaminador.get("/", response_model=list[ResumLlico], include_in_schema=False)
def llista_cataleg() -> list[ResumLlico]:
    return [
        ResumLlico(
            id=llico.id,
            titol=llico.titol,
            durada=llico.durada,
            tematica=llico.tematica,
            nivell=llico.nivell,
            portada_url=llico.portada_url,
            nomes_audio=llico.nomes_audio,
        )
        for llico in carrega_catalog()
    ]


@encaminador.get("/{id_llico}", response_model=Llico)
def obte_llico(id_llico: str) -> Llico:
    for llico in carrega_catalog():
        if llico.id == id_llico:
            return llico
    raise HTTPException(status_code=404, detail=f"No existeix cap lliçó amb l'identificador «{id_llico}».")
