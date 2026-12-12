from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
for ruta in (ARREL_BACKEND, ARREL_BACKEND / "scripts"):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

from fastapi.testclient import TestClient  # noqa: E402

import seed_demo  # noqa: E402
from app.contracte import Llico, ResumLlico, Segment  # noqa: E402
from app.main import aplicacio  # noqa: E402
from app.pipeline import magatzem  # noqa: E402
from app.routers import cataleg  # noqa: E402
from app.services import llicons, usuaris  # noqa: E402

TEXTOS = {
    "L1": ["La temperatura és variable.", "Un ruixat i el cel ennuvolat.", "Està plovent als indrets alts."],
    "L2": ["Els impostos i el contraban.", "Cal apujar la recaptació."],
    "L3": ["Les xifres de l'increment."],
    "L4": ["La previsió és similar."],
    "L5": ["Res."],
    "L6": ["Res."],
    "L7": ["Res."],
    "L8": ["Res."],
}
DURADES = {"L1": 100.0, "L2": 60.0, "L3": 40.0, "L4": 80.0, "L5": 10.0, "L6": 10.0, "L7": 10.0, "L8": 10.0}


def _llico(id_llico: str) -> Llico | None:
    if id_llico not in TEXTOS:
        return None
    return Llico(
        id=id_llico, titol=f"Títol {id_llico}", origen="cataleg", llicencia="CC",
        durada=DURADES[id_llico], tematica="Esports", nivell="B1", mitja_url=f"/media/{id_llico}.mp4",
        segments=[Segment(inici=10.0 * i, fi=10.0 * i + 5, text=t) for i, t in enumerate(TEXTOS[id_llico])],
    )


def _resums() -> list[ResumLlico]:
    return [
        ResumLlico(id=i, titol=f"Títol {i}", durada=DURADES[i], tematica="Esports", nivell="B1")
        for i in TEXTOS
    ]


@pytest.fixture(autouse=True)
def entorn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    usuaris.usa_base_dades(tmp_path / "usuaris.sqlite")
    monkeypatch.setattr(llicons, "obte_llico", _llico)
    monkeypatch.setattr(llicons, "llista_resums", _resums)
    monkeypatch.setattr(cataleg, "CARPETA_CATALEG", tmp_path / "catalog")
    monkeypatch.setattr(magatzem, "CARPETA_LLICONS", tmp_path / "llicons")
    yield
    usuaris.usa_base_dades(tmp_path / "ja-no-s-usa.sqlite")


@pytest.fixture
def client() -> TestClient:
    client = TestClient(aplicacio)
    resposta = client.post(
        "/api/auth/registre", json={"nom": "Anna", "email": "anna@prova.cat", "contrasenya": "contrasenya123", "idioma": "es"}
    )
    assert resposta.status_code == 201
    return client


def _sql(sql: str, *files: tuple) -> None:
    with usuaris.obre() as con:
        con.executemany(sql, files)


def _dia(enrere: int) -> str:
    return (date.today() - timedelta(days=enrere)).isoformat()


def test_sense_sessio_401():
    anonim = TestClient(aplicacio)
    for ruta in ("/api/jo/estadistiques", "/api/jo/paraules", "/api/jo/llicons"):
        resposta = anonim.get(ruta)
        assert resposta.status_code == 401
        assert resposta.json()["detail"]["codi"] == "SENSE_SESSIO"


def test_estadistiques(client: TestClient):
    _sql(
        "INSERT INTO progres_video VALUES (1, ?, ?, ?, ?)",
        ("L1", 500.0, 1, _dia(0)), ("L2", 30.0, 0, _dia(1)), ("esborrada", 50.0, 0, _dia(2)),
    )
    _sql(
        "INSERT INTO quiz_resultats (usuari_id, id_llico, encerts, total, puntuat, data) VALUES (1, ?, ?, ?, 1, ?)",
        ("L1", 2, 5, _dia(2)), ("L1", 5, 5, _dia(1)), ("L2", 3, 4, _dia(0)),
    )
    _sql(
        "INSERT INTO moviments (usuari_id, moneda, quantitat, motiu, ref, data) VALUES (1, ?, ?, 'prova', ?, ?)",
        ("xp", 20, "a", f"{_dia(0)}T10:00:00"), ("xp", 2, "b", f"{_dia(0)}T11:00:00"),
        ("espurnes", 5, "a", f"{_dia(0)}T10:00:00"), ("xp", 4, "c", f"{_dia(3)}T09:00:00"),
        ("xp", 99, "d", f"{_dia(9)}T09:00:00"),
    )
    _sql("INSERT INTO paraules_usuari (usuari_id, id_llico, paraula, data) VALUES (1, ?, ?, ?)", ("L1", "casa", _dia(0)))

    dades = client.get("/api/jo/estadistiques").json()
    assert dades["minuts"] == round((100 + 30 + 50) / 60)
    assert (dades["videos_completats"], dades["videos_comencats"], dades["paraules_noves"]) == (1, 2, 1)
    assert dades["quiz"] == {"fets": 2, "encerts": 5, "total": 9}
    assert [dia["data"] for dia in dades["activitat_7_dies"]] == [_dia(d) for d in range(6, -1, -1)]
    assert [dia["xp"] for dia in dades["activitat_7_dies"]] == [0, 0, 0, 4, 0, 0, 22]


def test_paraules_raresa_i_segon(client: TestClient):
    _sql(
        "INSERT INTO paraules_usuari (usuari_id, id_llico, segment, paraula, tipus, sinonim, data)"
        " VALUES (1, ?, ?, ?, ?, ?, ?)",
        ("L1", 1, "ruixat", "nom", "xàfec", "2026-01-03"),
        ("L1", 0, "variable", "Adjectiu", None, "2026-01-02"),
        ("L2", 0, "impostos", "nom", None, "2026-01-01"),
        ("esborrada", 4, "gat", None, None, "2026-01-04"),
        ("L2", 9, "fora", "verb", "  ", "2026-01-05"),
    )
    totes = client.get("/api/jo/paraules").json()
    assert [p["paraula"] for p in totes] == ["fora", "gat", "ruixat", "variable", "impostos"]
    per_paraula = {p["paraula"]: p for p in totes}
    assert per_paraula["ruixat"]["raresa"] == "rara"
    assert per_paraula["variable"]["raresa"] == "poc-comuna"
    assert per_paraula["impostos"]["raresa"] == "comuna"
    assert per_paraula["fora"]["raresa"] == "poc-comuna"
    assert (per_paraula["ruixat"]["segon"], per_paraula["ruixat"]["titol_llico"]) == (10.0, "Títol L1")
    assert per_paraula["fora"]["segon"] is None
    assert (per_paraula["gat"]["segon"], per_paraula["gat"]["titol_llico"]) == (None, None)

    assert [p["paraula"] for p in client.get("/api/jo/paraules?raresa=rara").json()] == ["ruixat"]
    assert [p["paraula"] for p in client.get("/api/jo/paraules?id_llico=L2").json()] == ["fora", "impostos"]
    resposta = client.get("/api/jo/paraules?raresa=llegendaria")
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codi"] == "DADES_INVALIDES"


def test_meves_llicons(client: TestClient):
    _sql(
        "INSERT INTO progres_video VALUES (1, ?, ?, ?, ?)",
        ("L1", 100.0, 1, "2026-01-01T10:00:00"), ("L3", 12.0, 0, "2026-01-03T10:00:00"),
        ("esborrada", 5.0, 0, "2026-01-04T10:00:00"),
    )
    _sql(
        "INSERT INTO quiz_resultats (usuari_id, id_llico, encerts, total, puntuat, data) VALUES (1, ?, ?, ?, 1, ?)",
        ("L1", 1, 5, "x"), ("L1", 5, 5, "y"),
    )
    dades = client.get("/api/jo/llicons").json()
    assert [(l["id"], l["estat"], l["quiz"]) for l in dades["meves"]] == [
        ("L3", "començat", None),
        ("L1", "completat", {"encerts": 1, "total": 5}),
    ]
    assert [p["id"] for p in dades["pendents"]] == ["L2", "L4", "L5", "L6", "L7", "L8"]


@pytest.mark.parametrize("font", ["precalculada", "generada", "duplicada"])
def test_perfil_inclou_totes_les_fonts_del_cataleg(client: TestClient, font: str):
    llico = _llico("L1").model_copy(update={
        "id": "L1" if font == "duplicada" else "noticies",
        "titol": "Notícies del catàleg complet",
        "durada": 60.0,
        "segments": [Segment(inici=7.0, fi=12.0, text="Un ruixat.")],
    })
    carpeta = magatzem.CARPETA_LLICONS if font == "generada" else cataleg.CARPETA_CATALEG
    carpeta.mkdir()
    (carpeta / "noticies.json").write_text(llico.model_dump_json(), encoding="utf-8")
    _sql("INSERT INTO progres_video VALUES (1, ?, ?, ?, ?)", (llico.id, 180.0, 0, _dia(0)))
    _sql(
        "INSERT INTO paraules_usuari (usuari_id, id_llico, segment, paraula, data) VALUES (1, ?, ?, ?, ?)",
        (llico.id, 0, "ruixat", _dia(0)),
    )

    dades = client.get("/api/jo/llicons").json()
    assert [(l["id"], l["titol"], l["estat"], l["durada"]) for l in dades["meves"]] == [
        (llico.id, llico.titol, "començat", 60.0),
    ]
    assert llico.id not in [l["id"] for l in dades["pendents"]]
    assert client.get("/api/jo/estadistiques").json()["minuts"] == 1
    paraula = client.get("/api/jo/paraules").json()[0]
    assert (paraula["titol_llico"], paraula["segon"]) == (llico.titol, 7.0)


def test_usuari_nou_buit(client: TestClient):
    assert client.get("/api/jo/paraules").json() == []
    assert client.get("/api/jo/llicons").json()["meves"] == []
    dades = client.get("/api/jo/estadistiques").json()
    assert dades["minuts"] == 0 and len(dades["activitat_7_dies"]) == 7


def test_seed_demo_idempotent():
    primer = seed_demo.sembra("demo@prova.cat", "contrasenya123")
    segon = seed_demo.sembra("demo@prova.cat", "contrasenya123")
    assert primer == segon
    assert primer["ratxa"] >= 5
    assert primer["paraules"] == 14
    assert primer["xp"] == 2 * 14 + 2 * 20 and primer["espurnes"] == 10 + seed_demo.BENVINGUDA
    with usuaris.obre() as con:
        comptes = {
            taula: con.execute(f"SELECT COUNT(*) FROM {taula}").fetchone()[0]
            for taula in ("usuaris", "progres_video", "paraules_usuari", "moviments", "quiz_resultats")
        }
    assert comptes == {"usuaris": 1, "progres_video": 4, "paraules_usuari": 14, "moviments": 19, "quiz_resultats": 2}

    client = TestClient(aplicacio)
    client.post("/api/auth/login", json={"email": "demo@prova.cat", "contrasenya": "contrasenya123"})
    rareses = {p["raresa"] for p in client.get("/api/jo/paraules").json()}
    assert rareses == {"comuna", "poc-comuna", "rara"}
