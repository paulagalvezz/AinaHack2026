from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.contracte import Llico, ResumLlico  # noqa: E402
from app.main import aplicacio  # noqa: E402
from app.services import llicons, punts, usuaris  # noqa: E402

COSTOS = {"cinema": 50, "llibre": 120, "subscripcio": 400}


@pytest.fixture(autouse=True)
def entorn(tmp_path: Path):
    usuaris.usa_base_dades(tmp_path / "usuaris.sqlite")
    yield
    usuaris.usa_base_dades(tmp_path / "ja-no-s-usa.sqlite")


def _registra(client: TestClient, email: str = "anna@prova.cat") -> int:
    resposta = client.post("/api/auth/registre", json={"nom": "Anna", "email": email, "contrasenya": "contrasenya123", "idioma": "es"})
    assert resposta.status_code == 201
    return resposta.json()["id"]


def _dona(usuari_id: int, espurnes: int, xp: int = 0) -> None:
    with usuaris.obre() as con:
        punts.afegeix_moviment(con, usuari_id, "espurnes", espurnes, "prova", f"prova:{espurnes}")
        if xp:
            punts.afegeix_moviment(con, usuari_id, "xp", xp, "prova", "prova:xp")


def test_recompenses_reals():
    recompenses = json.loads((ARREL_BACKEND.parent / "data" / "recompenses.json").read_text(encoding="utf-8"))
    assert len(recompenses) == 6
    assert all(50 <= r["cost"] <= 400 for r in recompenses)
    assert {"id", "titol", "descripcio", "cost", "categoria", "icona"} <= set(recompenses[0])


def test_llista_amb_i_sense_sessio():
    client = TestClient(aplicacio)
    convidat = client.get("/api/botiga").json()
    assert convidat["espurnes"] is None
    assert len(convidat["recompenses"]) == 6
    assert not any(r["pot_bescanviar"] for r in convidat["recompenses"])

    _dona(_registra(client), 130)
    botiga = client.get("/api/botiga").json()
    assert botiga["espurnes"] == 130
    poden = {r["id"]: r["pot_bescanviar"] for r in botiga["recompenses"]}
    assert poden["cinema"] and poden["llibre"] and not poden["subscripcio"]


def test_bescanvi_i_historial():
    client = TestClient(aplicacio)
    usuari_id = _registra(client)
    _dona(usuari_id, 200, xp=250)
    abans = client.get("/api/jo/resum").json()

    resposta = client.post("/api/botiga/llibre/bescanvia")
    assert resposta.status_code == 200
    assert resposta.json() == {"missatge": "Pròximament: t'avisarem quan el puguis recollir.", "espurnes": 80}
    assert client.post("/api/botiga/cinema/bescanvia").json()["espurnes"] == 30

    despres = client.get("/api/jo/resum").json()
    assert despres["espurnes"] == 30
    assert (despres["xp"], despres["nivell"]) == (abans["xp"], abans["nivell"]) == (250, 3)

    historial = client.get("/api/botiga/bescanvis").json()
    assert [(b["recompensa_id"], b["cost"], b["icona"]) for b in historial] == [("cinema", 50, "🎬"), ("llibre", 120, "📚")]
    with usuaris.obre() as con:
        refs = [f[0] for f in con.execute("SELECT ref FROM moviments WHERE motiu = 'bescanvi' ORDER BY id")]
    assert refs == [f"bescanvi:{historial[1]['id']}", f"bescanvi:{historial[0]['id']}"]


def test_errors():
    anonim = TestClient(aplicacio)
    assert anonim.post("/api/botiga/cinema/bescanvia").status_code == 401
    assert anonim.get("/api/botiga/bescanvis").status_code == 401

    client = TestClient(aplicacio)
    _dona(_registra(client), 40)
    resposta = client.post("/api/botiga/cinema/bescanvia")
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == {"codi": "SALDO_INSUFICIENT", "missatge": "No tens prou espurnes."}
    resposta = client.post("/api/botiga/drac/bescanvia")
    assert resposta.status_code == 404
    assert resposta.json()["detail"]["codi"] == "RECOMPENSA_INEXISTENT"
    assert client.get("/api/botiga/bescanvis").json() == []
    assert client.get("/api/botiga").json()["espurnes"] == 40


def test_dos_bescanvis_seguits_no_deixen_saldo_negatiu():
    client = TestClient(aplicacio)
    _dona(_registra(client), 60)
    assert client.post("/api/botiga/cinema/bescanvia").status_code == 200
    assert client.post("/api/botiga/cinema/bescanvia").status_code == 409

    altre = TestClient(aplicacio)
    _dona(_registra(altre, "pau@prova.cat"), 60)
    with ThreadPoolExecutor(4) as fils:
        codis = sorted(fils.map(lambda _: altre.post("/api/botiga/cinema/bescanvia").status_code, range(4)))
    assert codis == [200, 409, 409, 409]
    assert altre.get("/api/botiga").json()["espurnes"] == 10
    assert client.get("/api/botiga").json()["espurnes"] == 10


def test_credits_nomes_cataleg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    origens = {"abcdefghijk": "cataleg", "up_123": "fitxer", "tt_9": "youtube"}
    monkeypatch.setattr(
        llicons,
        "llista_resums",
        lambda: [ResumLlico(id=i, titol=i, durada=1, tematica="T", nivell="B1") for i in origens],
    )
    monkeypatch.setattr(
        llicons,
        "obte_llico",
        lambda i: Llico(
            id=i, titol=f"Títol {i}", origen=origens[i], font_url=f"https://exemple.cat/{i}",
            llicencia="CC BY 4.0" if i == "abcdefghijk" else llicons.LLICENCIA_PER_DEFECTE,
            durada=1, tematica="T", nivell="B1", mitja_url="/m",
        ),
    )
    monkeypatch.setattr(llicons, "CARPETA_VIDEOS", tmp_path)
    (tmp_path / "abcdefghijk.json").write_text(json.dumps({"uploader": "3CatInfo"}), encoding="utf-8")
    assert TestClient(aplicacio).get("/api/credits").json() == [
        {
            "id": "abcdefghijk",
            "titol": "Títol abcdefghijk",
            "autor": "3CatInfo",
            "llicencia": "CC BY 4.0",
            "font_url": "https://exemple.cat/abcdefghijk",
            "origen": "cataleg",
        }
    ]
