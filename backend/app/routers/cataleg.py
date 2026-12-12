"""Endpoints del catàleg precalculat.

Llegeix els JSON de `catalog/` a cada petició. Amb 20 fitxers el cost és irrellevant
i evita haver de reiniciar el servidor cada cop que la canonada en regenera un.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from app.contracte import Llico, ResumLlico

CARPETA_CATALEG = Path(__file__).resolve().parents[3] / "catalog"

encaminador = APIRouter(prefix="/api/cataleg", tags=["cataleg"])


def _carrega_fitxer(ruta: Path) -> Llico | None:
    """Una lliçó malformada no ha de tombar tot el catàleg: se salta i s'avisa."""
    try:
        return Llico.model_validate_json(ruta.read_text(encoding="utf-8"))
    except (ValidationError, json.JSONDecodeError, OSError) as error:
        print(f"[cataleg] S'ignora {ruta.name}: {error}")
        return None


def carrega_catalog() -> list[Llico]:
    if not CARPETA_CATALEG.is_dir():
        return []
    llicons = [_carrega_fitxer(ruta) for ruta in sorted(CARPETA_CATALEG.glob("*.json"))]
    return [llico for llico in llicons if llico is not None]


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
