"""Traducció amb transport simulat: mai no es criden els models reals."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.contracte import Llico, Origen, Segment
from app.llm import client_salamandra as client
from app.llm.client_aina import ErrorModel
from app.routers import explicacio
from app.services import traduccio as servei


def llico(textos=("Bon dia.", "Demà obrirem a les nou.")):
    return Llico(id="traduccio-prova", titol="Vídeo de proves", origen=Origen.CATALEG,
                 llicencia="Vídeo propi", durada=600, tematica="General", nivell="B1",
                 mitja_url="/media/prova.mp4",
                 segments=[Segment(inici=i*2, fi=i*2+1.5, text=t) for i,t in enumerate(textos)])


@pytest.fixture(autouse=True)
def aillat(tmp_path, monkeypatch):
    monkeypatch.setattr(servei, "RUTA_BD", tmp_path / "transcripcions.db")
    monkeypatch.setattr(servei, "_carrega_llico", lambda _: llico())
    servei._en_curs.clear()


@pytest.fixture
def api():
    app = FastAPI()
    app.include_router(explicacio.encaminador)
    return TestClient(app)


def test_prompt_literal_i_parametres_exactes(monkeypatch):
    resposta = SimpleNamespace(choices=[SimpleNamespace(
        finish_reason="stop", message=SimpleNamespace(content="Good morning."))])
    crida = AsyncMock(return_value=resposta)
    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=crida)))
    monkeypatch.setattr(client, "_obte_client", lambda: mock_client)
    monkeypatch.setattr(client, "_obte_semafor", lambda: asyncio.Semaphore(1))
    monkeypatch.setattr(client, "_espera_torn", AsyncMock())
    assert asyncio.run(client.demana_traduccio("Bon dia.", "English")) == "Good morning."
    assert crida.call_args.kwargs == {
        "model": "salamandra-ta-7b",
        "messages": [{"role": "system", "content": ""}, {"role": "user", "content":
            "Translate the following text from Catalan into English.\nCatalan: Bon dia. \nEnglish: "}],
        "temperature": 0.0, "max_tokens": 4096,
    }


@pytest.mark.parametrize("motiu", ["length", "content_filter", None])
def test_client_no_accepta_truncament(monkeypatch, motiu):
    crida = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(
        finish_reason=motiu, message=SimpleNamespace(content="Traducció parcial"))]))
    monkeypatch.setattr(client, "_obte_client", lambda: SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=crida))))
    monkeypatch.setattr(client, "_obte_semafor", lambda: asyncio.Semaphore(1))
    monkeypatch.setattr(client, "_espera_torn", AsyncMock())
    with pytest.raises(client.ErrorTraduccioTallada):
        asyncio.run(client.demana_traduccio("Bon dia.", "English"))


def test_trosseja_unicode_i_paraula_llarga_sense_perdre_text():
    text = "Primera frase. " + "🧑🏽" * 1400 + " últimes paraules."
    parts = servei.trosseja(text)
    assert "".join(parts) == text
    assert all(0 < len(p.encode("utf-8")) <= servei.MAX_BYTES_TEXT for p in parts)


def test_tots_els_segments_inclosos_i_segment_molt_llarg(monkeypatch):
    original = llico([f"Frase número {i} amb una explicació extensa." for i in range(90)] + ["Mot "*2000])
    monkeypatch.setattr(servei, "_carrega_llico", lambda _: original)
    entrades = []
    async def tradueix(text, desti):
        entrades.append(text)
        assert desti == "Spanish"
        assert len(text.encode("utf-8")) <= servei.MAX_BYTES_TEXT
        return text  # Transport simulat; no és cap resultat real d'Aina.
    monkeypatch.setattr(servei, "demana_traduccio", tradueix)
    resposta = asyncio.run(servei.obte_traduccio(original.id, "es"))
    assert len(entrades) > 1
    assert " ".join(" ".join(entrades).split()) == " ".join(" ".join(s.text for s in original.segments).split())
    assert resposta.segments[0].inici == original.segments[0].inici
    assert resposta.segments[-1].fi == original.segments[-1].fi
    assert len(resposta.segments) == len(original.segments)
    assert [(s.inici,s.fi) for s in resposta.segments] == [(s.inici,s.fi) for s in original.segments]
    assert " ".join(" ".join(s.text for s in resposta.segments).split()) == " ".join(" ".join(entrades).split())


def test_cache_persistent_i_invalidacio_per_contingut_i_idioma(monkeypatch):
    tradueix = AsyncMock(side_effect=lambda text, desti: text)
    monkeypatch.setattr(servei, "demana_traduccio", tradueix)
    primera = asyncio.run(servei.obte_traduccio("traduccio-prova", "es"))
    servei._en_curs.clear()
    segona = asyncio.run(servei.obte_traduccio("traduccio-prova", "es"))
    assert segona == primera
    assert tradueix.await_count == 1
    asyncio.run(servei.obte_traduccio("traduccio-prova", "en"))
    assert tradueix.await_count == 2
    monkeypatch.setattr(servei, "_carrega_llico", lambda _: llico(["Text nou."]))
    asyncio.run(servei.obte_traduccio("traduccio-prova", "es"))
    assert tradueix.await_count == 3


def test_truncament_reparteix_tot_el_text_sense_servir_parcial(monkeypatch):
    original = llico(["Bon dia a tothom. " * 50])
    monkeypatch.setattr(servei, "_carrega_llico", lambda _: original)
    acceptades = []
    async def tradueix(text, desti):
        if len(text) > 300:
            raise client.ErrorTraduccioTallada()
        acceptades.append(text)
        return text
    monkeypatch.setattr(servei, "demana_traduccio", tradueix)
    resposta = asyncio.run(servei.obte_traduccio(original.id, "es"))
    assert len(acceptades) > 1
    assert " ".join(" ".join(acceptades).split()) == " ".join(original.segments[0].text.split())
    assert resposta.codi == "ok"


def test_una_fallada_no_desa_ni_retorn_parcial(monkeypatch):
    original = llico(["Un text prou llarg. " * 250])
    monkeypatch.setattr(servei, "_carrega_llico", lambda _: original)
    tradueix = AsyncMock(side_effect=["Primera part", ErrorModel("No s'ha pogut traduir.")])
    monkeypatch.setattr(servei, "demana_traduccio", tradueix)
    with pytest.raises(ErrorModel):
        asyncio.run(servei.obte_traduccio(original.id, "es"))
    assert not servei.RUTA_BD.exists()


def test_peticions_simultanies_es_dedupliquen(monkeypatch):
    tradueix = AsyncMock(side_effect=lambda text, desti: text)
    monkeypatch.setattr(servei, "demana_traduccio", tradueix)
    async def dues():
        return await asyncio.gather(servei.obte_traduccio("traduccio-prova", "en"),
                                    servei.obte_traduccio("traduccio-prova", "en"))
    a,b = asyncio.run(dues())
    assert a == b
    assert tradueix.await_count == 1


def test_api_idiomes_i_traduccio_completa(api, monkeypatch):
    monkeypatch.setattr(servei, "demana_traduccio", AsyncMock(return_value="Buenos días.\n\nMañana abriremos a las nueve."))
    idiomes = api.get("/api/traduccio/idiomes").json()
    assert {"codi": "es", "nom": "Castellà"} in idiomes
    resposta = api.post("/api/traduccio", json={"id_llico":"traduccio-prova", "idioma":"es"})
    assert resposta.status_code == 200
    assert resposta.json() == {"idioma":"es", "codi":"ok", "segments":[
        {"inici":0.0, "fi":1.5, "text":"Buenos días."},
        {"inici":2.0, "fi":3.5, "text":"Mañana abriremos a las nueve."}]}


def test_fallback_individual_si_model_perd_paragrafs(monkeypatch):
    entrades = []
    async def tradueix(text, desti):
        entrades.append(text)
        return text.replace("\n\n", " ")
    monkeypatch.setattr(servei, "demana_traduccio", tradueix)
    resposta = asyncio.run(servei.obte_traduccio("traduccio-prova", "es"))
    assert len(entrades) == 3
    assert [s.text for s in resposta.segments] == [s.text for s in llico().segments]


@pytest.mark.parametrize("cas,estat,codi", [("inexistent",404,"SENSE_LLICO"),
                                          ("buida",422,"SENSE_TRANSCRIPCIO"),
                                          ("idioma",422,"IDIOMA_NO_ADMES"),
                                          ("caigut",503,"SENSE_SERVEI")])
def test_errors_api_en_catala(api, monkeypatch, cas, estat, codi):
    if cas == "inexistent":
        monkeypatch.setattr(servei, "_carrega_llico", lambda _: None)
    elif cas == "buida":
        monkeypatch.setattr(servei, "_carrega_llico", lambda _: llico([]))
    elif cas == "caigut":
        monkeypatch.setattr(servei, "demana_traduccio", AsyncMock(side_effect=ErrorModel("No s'ha pogut contactar amb el servei.")))
    resposta = api.post("/api/traduccio", json={"id_llico":"prova", "idioma":"zz" if cas == "idioma" else "es"})
    assert resposta.status_code == estat
    assert resposta.json()["detail"]["codi"] == codi
    assert isinstance(resposta.json()["detail"]["missatge"], str)
