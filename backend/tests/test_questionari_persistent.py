"""Persistència de contingut generat, sense cridar cap servei Aina."""

import asyncio
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app.services import cache_questionaris as cache
from app.services import questionari as Q
from test_questionari import RESPOSTA_BONA, llico_de_prova


@pytest.fixture(autouse=True)
def memoria_neta():
    Q.buida_cache()
    yield
    Q.buida_cache()


def resultat_valid(llico):
    triades = Q.tria_preguntes(Q.llegeix_preguntes(RESPOSTA_BONA))
    return Q.munta_questionari(triades, llico)


def test_recupera_tres_preguntes_sense_regenerar(monkeypatch):
    llico = llico_de_prova()
    resultat = resultat_valid(llico)
    crides = []

    async def genera(_):
        crides.append(1)
        return resultat

    monkeypatch.setattr(Q, "_genera", genera)
    primer = asyncio.run(Q._amb_cache(llico))
    Q.buida_cache()
    segon = asyncio.run(Q._amb_cache(llico))
    assert segon == primer
    assert crides == [1]
    assert [len(p.opcions) for p in segon[0].preguntes] == [3, 3, 3]
    assert segon[1].enunciat == ""
    with sqlite3.connect(cache.RUTA_BD) as connexio:
        columnes = {fila[1] for fila in connexio.execute("PRAGMA table_info(questionaris)")}
    assert columnes == {"clau", "questionari_json", "context_json", "creat_el"}


def test_canvis_transcripcio_temps_i_versio_invaliden_cache(monkeypatch):
    llico = llico_de_prova()
    clau = Q.clau_cache(llico)
    canvi = llico.model_copy(deep=True)
    canvi.segments[0].fi += 0.001
    assert Q.clau_cache(canvi) != clau
    canvi = llico.model_copy(deep=True)
    canvi.segments[0].text += " Text nou."
    assert Q.clau_cache(canvi) != clau
    monkeypatch.setattr(Q, "VERSIO_FORMAT_QUESTIONARI", "format-seguent")
    assert Q.clau_cache(llico) != clau


def test_persisteix_plantilla_valida_pero_no_errors(monkeypatch):
    llico = llico_de_prova()

    async def plantilla(_):
        return Q.plantilla_per_defecte(llico)

    monkeypatch.setattr(Q, "_genera", plantilla)
    assert asyncio.run(Q._amb_cache(llico))[0].codi == Q.CODI_PLANTILLA
    assert cache.recupera(Q.clau_cache(llico)) is not None
    Q.buida_cache()
    llico.id = "error-nou"

    async def error(_):
        raise RuntimeError("servei aturat")

    monkeypatch.setattr(Q, "_genera", error)
    with pytest.raises(RuntimeError):
        asyncio.run(Q._amb_cache(llico))
    assert cache.recupera(Q.clau_cache(llico)) is None


def test_cache_corrupta_es_regenera_i_repara(monkeypatch):
    llico = llico_de_prova()
    resultat = resultat_valid(llico)
    cache.desa(Q.clau_cache(llico), "{", "{}")

    async def genera(_):
        return resultat

    monkeypatch.setattr(Q, "_genera", genera)
    assert asyncio.run(Q._amb_cache(llico)) == resultat
    assert cache.recupera(Q.clau_cache(llico))[0] == resultat[0].model_dump_json()


def test_cache_amb_pregunta_oberta_no_arriba_al_client(monkeypatch):
    llico = llico_de_prova()
    resultat = resultat_valid(llico)
    antiga = resultat[0].model_dump()
    antiga["preguntes"][-1]["opcions"] = []
    cache.desa(Q.clau_cache(llico), json.dumps(antiga), resultat[1].model_dump_json())
    crides = []

    async def genera(_):
        crides.append(1)
        return resultat

    monkeypatch.setattr(Q, "_genera", genera)
    assert asyncio.run(Q._amb_cache(llico)) == resultat
    assert crides == [1]


def test_un_proces_nou_recupera_les_mateixes_preguntes(monkeypatch):
    llico = llico_de_prova()
    resultat = resultat_valid(llico)

    async def genera(_):
        return resultat

    monkeypatch.setattr(Q, "_genera", genera)
    asyncio.run(Q._amb_cache(llico))
    programa = """
import asyncio, sys
from app.services import questionari as Q
async def prohibit(_):
    raise AssertionError("No es pot tornar a generar després del reinici")
Q._genera = prohibit
llico = Q.Llico.model_validate_json(sys.argv[1])
resultat = asyncio.run(Q._amb_cache(llico))
print(resultat[0].model_dump_json())
"""
    entorn = {
        **os.environ,
        "AINAHACK_BD_QUESTIONARIS": str(cache.RUTA_BD),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        "PYTHONIOENCODING": "utf-8",
    }
    proces = subprocess.run(
        [sys.executable, "-c", programa, llico.model_dump_json()],
        env=entorn, capture_output=True, text=True, encoding="utf-8", check=True, timeout=15,
    )
    assert Q.Questionari.model_validate_json(proces.stdout) == resultat[0]


def test_bd_no_disponible_no_perd_questionari(monkeypatch, tmp_path):
    obstacle = tmp_path / "fitxer"
    obstacle.write_text("no és una carpeta")
    monkeypatch.setattr(cache, "RUTA_BD", obstacle / "cache.sqlite")
    llico = llico_de_prova()
    resultat = resultat_valid(llico)

    async def genera(_):
        return resultat

    monkeypatch.setattr(Q, "_genera", genera)
    assert asyncio.run(Q._amb_cache(llico)) == resultat
    assert Q.hi_ha_a_la_cache(llico)


def test_dues_peticions_persistents_comparteixen_generacio(monkeypatch):
    llico = llico_de_prova()
    crides = []

    async def genera(_):
        crides.append(1)
        await asyncio.sleep(0)
        return resultat_valid(llico)

    monkeypatch.setattr(Q, "_genera", genera)

    async def dues():
        return await asyncio.gather(Q._amb_cache(llico), Q._amb_cache(llico))

    primer, segon = asyncio.run(dues())
    assert primer == segon
    assert crides == [1]
    assert cache.recupera(Q.clau_cache(llico)) is not None
