"""B-14: cua limitada, migració i progrés real, sense xarxa ni mitjans reals."""

import sys
from pathlib import Path
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import aplicacio
from app.pipeline import muntatge
from app.pipeline.estat import EstatCanonada, TrosDesat
from app.services import feines


@pytest.fixture(autouse=True)
def magatzem(tmp_path):
    feines.usa_base_dades(tmp_path / "feines.sqlite")
    yield
    feines.usa_base_dades(tmp_path / "final.sqlite")


def crea(index):
    return feines.crea_o_recupera(feines.OrigenFeina.FITXER, f"{index}.mp4", f"fitxer:{index}")


def test_cua_plena_no_impedeix_consultar_ni_deduplicar(monkeypatch):
    feines_creades = [crea(i)[0] for i in range(feines.MAX_FEINES_PENDENTS)]
    mateixa, engega = crea(0)
    assert mateixa.id == feines_creades[0].id and not engega
    with pytest.raises(feines.ErrorCuaPlena):
        crea(9)
    client = TestClient(aplicacio)
    resposta = client.post("/api/feines", files={"fitxer": ("nou.mp4", b"nou", "video/mp4")})
    assert resposta.status_code == 429
    assert "cua" in resposta.json()["detail"]
    feines.marca_fallada(feines_creades[0].id, "PROVA", "Prova local")
    assert crea(9)[1]


def test_un_sol_treball_actiu_i_la_resta_encuats(monkeypatch):
    primera, _ = crea(0)
    segona, _ = crea(1)
    dins = threading.Event()
    allibera = threading.Event()
    executades = []

    def treballa(identificador, dades):
        executades.append(identificador)
        if identificador == primera.id:
            dins.set()
            assert allibera.wait(5)

    monkeypatch.setattr(feines, "_treballa", treballa)
    with ThreadPoolExecutor(max_workers=2) as fils:
        primera_exec = fils.submit(feines._treballa_amb_torn, primera.id, None)
        assert dins.wait(5)
        segona_exec = fils.submit(feines._treballa_amb_torn, segona.id, None)
        assert feines.obte_feina(segona.id).estat == feines.EstatFeina.ENCUADA
        assert executades == [primera.id]
        allibera.set()
        primera_exec.result(timeout=5)
        segona_exec.result(timeout=5)
    assert executades == [primera.id, segona.id]


def test_migra_la_base_anterior_sense_perdre_feines(tmp_path):
    ruta = tmp_path / "anterior.sqlite"
    with sqlite3.connect(ruta) as connexio:
        connexio.executescript(feines._ESQUEMA)
        connexio.execute("INSERT INTO feines (id, origen, referencia, empremta, estat, creada_el, actualitzada_el) VALUES ('anterior','fitxer','prova.mp4','prova','enllestida','ahir','ahir')")
    feines.usa_base_dades(ruta)
    anterior = feines.obte_feina("anterior")
    assert anterior.referencia == "prova.mp4"
    assert anterior.segments_parcials == []
    assert anterior.fases_completades == []
    assert anterior.trossos_total == 0


def test_parcials_ordenats_durant_la_mostra_i_reintent_net(tmp_path, monkeypatch):
    feina, _ = crea(0)
    estat = EstatCanonada("prova", 40, [
        TrosDesat(i, i * 10, (i + 1) * 10, f"{i}.wav") for i in range(4)
    ])
    vistos = []

    async def transcriu(rutes, *, en_acabar, **kwargs):
        for i in reversed(rutes):
            en_acabar(i, f"Frase catalana {i}.")
            resposta = TestClient(aplicacio).get(f"/api/feines/{feina.id}").json()
            vistos.append(([s["inici"] for s in resposta["segments_parcials"]], resposta["trossos_fets"]))

    def comprova(text):
        parcial = feines.obte_feina(feina.id)
        assert len(parcial.segments_parcials) == 3
        assert parcial.trossos_fets == 3
        assert "Frase catalana 3" not in text

    monkeypatch.setattr(muntatge, "obte_clau_api", lambda: None)
    monkeypatch.setattr(muntatge, "_prepara_trossos", lambda *a: estat)
    monkeypatch.setattr(muntatge, "transcriu_trossos", transcriu)
    metadades = muntatge.MetadadesLlico("prova", "Prova", "fitxer", "Pròpia", "Prova", "Sense nivell", "/media/prova.mp4", False)
    muntatge.construeix_llico(tmp_path / "prova.mp4", metadades, tmp_path,
        comprova_mostra=comprova, en_progres=lambda segments, fets, total: feines.desa_progres(feina.id, segments, fets, total))
    assert vistos == [([], 1), ([], 2), ([0, 10, 20], 3), ([0, 10, 20, 30], 4)]
    feines.marca_fallada(feina.id, "PROVA", "Prova local")
    represa, cal_engegar = crea(0)
    assert cal_engegar
    assert represa.segments_parcials == []
    assert represa.trossos_fets == represa.trossos_total == 0
    assert represa.fases_completades == []


def test_les_fases_completades_segueixen_el_treball_real():
    feina, _ = crea(0)
    for index, fase in enumerate(feines.FASES):
        feines.marca_estat(feina.id, feines.EstatFeina(fase))
        resposta = TestClient(aplicacio).get(f"/api/feines/{feina.id}").json()
        assert resposta["fases_completades"] == feines.FASES[:index]
    feines.marca_enllestida(feina.id, id_mitja="prova", titol="Prova", mitja_url="/media/prova.mp4", durada=40, nomes_audio=False)
    assert feines.obte_feina(feina.id).fases_completades == feines.FASES[:3]
