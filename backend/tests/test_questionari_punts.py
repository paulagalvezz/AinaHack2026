from __future__ import annotations

import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.contracte import Llico, Origen, Segment  # noqa: E402
from app.main import aplicacio  # noqa: E402
from app.routers import cataleg  # noqa: E402
from app.services import punts, usuaris  # noqa: E402
from app.services import questionari as Q  # noqa: E402

LLICO = Llico(
    id="prova",
    titol="El mercat de Nadal",
    origen=Origen.CATALEG,
    llicencia="CC BY",
    durada=22.0,
    tematica="Societat",
    nivell="A2",
    mitja_url="/media/prova.mp4",
    segments=[
        Segment(inici=0.0, fi=6.0, text="Avui obre el mercat de Nadal de la plaça Major."),
        Segment(inici=6.0, fi=14.0, text="Hi haurà seixanta parades."),
        Segment(inici=14.0, fi=22.0, text="L'any passat hi van passar més de vint mil persones."),
    ],
)

RESPOSTA_ALIA = """[
 {"cita": "Hi haurà seixanta parades", "segon_resposta": 6.0, "mena": "opcions",
  "enunciat": "Quantes parades té el mercat?",
  "opcions": ["Setze", "Seixanta", "Dues-centes"],
  "resposta_bona": "Seixanta", "correcta": 1},
 {"cita": "Avui obre el mercat de Nadal de la plaça Major.", "segon_resposta": 0.0,
  "mena": "opcions", "enunciat": "On es fa el mercat?",
  "opcions": ["A la plaça Major", "Al passeig del Riu", "Davant de l'estació"],
  "resposta_bona": "A la plaça Major", "correcta": 0},
 {"cita": "L'any passat hi van passar més de vint mil persones.", "segon_resposta": 14.0,
  "mena": "opcions", "enunciat": "Quants visitants hi va haver l'any passat?",
  "opcions": ["Més de cinc mil", "Més de cinquanta mil", "Més de vint mil"],
  "resposta_bona": "Més de vint mil", "correcta": 2}
]"""


@pytest.fixture(autouse=True)
def entorn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    usuaris.usa_base_dades(tmp_path / "usuaris.sqlite")
    Q.buida_cache()

    async def alia(missatges, *, max_tokens=0, **_):
        return RESPOSTA_ALIA

    monkeypatch.setattr(Q, "demana_alia", alia)
    monkeypatch.setattr(Q, "carrega_catalog", lambda: [LLICO])
    yield
    Q.buida_cache()
    usuaris.usa_base_dades(tmp_path / "ja-no-s-usa.sqlite")


def _connectat() -> TestClient:
    client = TestClient(aplicacio)
    resposta = client.post(
        "/api/auth/registre",
        json={"nom": "Anna", "email": "anna@exemple.cat", "contrasenya": "contrasenya123", "idioma": "es"},
    )
    assert resposta.status_code == 201
    return client


def _resultat(client: TestClient, encerts: int, total: int = 3):
    return client.post(
        "/api/questionari/resultat", json={"id_llico": "prova", "encerts": encerts, "total": total}
    )


def _saldos(client: TestClient) -> dict[str, int]:
    return punts.saldos(client.get("/api/auth/jo").json()["id"])


def test_nomes_puntua_el_primer_intent():
    client = _connectat()
    assert len(client.post("/api/questionari", json={"id_llico": "prova"}).json()["preguntes"]) == 3

    primer = _resultat(client, 2)
    assert primer.status_code == 200
    assert primer.json() == {"primer_intent": True, "punts": {"xp": 20, "espurnes": 20}}
    assert _saldos(client)["espurnes"] == 20

    segon = _resultat(client, 3)
    assert segon.status_code == 200
    assert segon.json() == {"primer_intent": False, "punts": {"xp": 0, "espurnes": 0}}
    assert _saldos(client)["espurnes"] == 20

    quiz = client.get("/api/jo/estadistiques").json()["quiz"]
    assert quiz["fets"] == 1 and quiz["encerts"] == 2 and quiz["total"] == 3


def test_convidat_no_puntua():
    TestClient(aplicacio).post("/api/questionari", json={"id_llico": "prova"})
    assert _resultat(TestClient(aplicacio), 3).status_code == 401
    with usuaris.obre() as con:
        assert con.execute("SELECT COUNT(*) FROM quiz_resultats").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM moviments").fetchone()[0] == 0


def test_el_resultat_sobreviu_a_un_reinici_del_servidor():
    client = _connectat()
    client.post("/api/questionari", json={"id_llico": "prova"})
    Q.buida_cache()
    resposta = _resultat(client, 1)
    assert resposta.status_code == 200
    assert resposta.json() == {"primer_intent": True, "punts": {"xp": 10, "espurnes": 10}}


def test_el_total_ha_de_quadrar_amb_el_questionari():
    client = _connectat()
    assert _resultat(client, 5, total=5).status_code == 422
    assert _resultat(client, 4, total=3).status_code == 422
    assert client.post(
        "/api/questionari/resultat", json={"id_llico": "no-existeix", "encerts": 1, "total": 3}
    ).status_code == 404
    assert _saldos(client) == {"xp": 0, "espurnes": 0}


def test_flux_complet_de_punts(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(cataleg, "obte_llico", lambda id_llico: LLICO)
    client = _connectat()

    progres = client.put("/api/progres/prova", json={"segon": 22.0, "completat": True})
    assert progres.json()["punts"] == punts.VIDEO_COMPLETAT
    for paraula in ("mercat", "parades", "mercat"):
        client.post("/api/paraules", json={"id_llico": "prova", "segment": 0, "paraula": paraula})
    client.post("/api/questionari", json={"id_llico": "prova"})
    assert _resultat(client, 2).json()["punts"] == {"xp": 20, "espurnes": 20}

    resum = client.get("/api/jo/resum").json()
    assert (resum["xp"], resum["espurnes"], resum["paraules_noves"]) == (44, 25, 2)
    assert resum["videos"]["prova"]["estat"] == "completat"

    estadistiques = client.get("/api/jo/estadistiques").json()
    assert estadistiques["quiz"] == {**estadistiques["quiz"], "fets": 1, "encerts": 2, "total": 3}
    assert (estadistiques["paraules_noves"], estadistiques["videos_completats"]) == (2, 1)
    with usuaris.obre() as con:
        assert con.execute("SELECT COUNT(*) FROM moviments").fetchone()[0] == 6
