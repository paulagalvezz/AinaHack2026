from __future__ import annotations

import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.contracte import Explicacio, Llico  # noqa: E402
from app.main import aplicacio  # noqa: E402
from app.routers import cataleg, explicacio  # noqa: E402
from app.services import punts, usuaris  # noqa: E402

LLICONS = {"video1": 100.0, "video2": 50.0}
CONTRASENYA = "contrasenya123"


def _llico(id_llico: str) -> Llico:
    if id_llico not in LLICONS:
        raise HTTPException(status_code=404, detail="no")
    return Llico(
        id=id_llico,
        titol=id_llico,
        origen="cataleg",
        llicencia="CC",
        durada=LLICONS[id_llico],
        tematica="Esports",
        nivell="B1",
        mitja_url=f"/media/{id_llico}.mp4",
    )


@pytest.fixture(autouse=True)
def base_de_dades(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    usuaris.usa_base_dades(tmp_path / "usuaris.sqlite")
    monkeypatch.setattr(cataleg, "obte_llico", _llico)
    monkeypatch.setattr(cataleg, "carrega_catalog", lambda: [])
    monkeypatch.setattr(cataleg.llicons, "llista_resums", lambda: [])
    yield tmp_path / "usuaris.sqlite"
    usuaris.usa_base_dades(tmp_path / "ja-no-s-usa.sqlite")


@pytest.fixture
def client() -> TestClient:
    return TestClient(aplicacio)


def _registra(client: TestClient, email: str = "anna@exemple.cat", nom: str = "Anna"):
    return client.post(
        "/api/auth/registre", json={"nom": nom, "email": email, "contrasenya": CONTRASENYA, "idioma": "es"}
    )


@pytest.fixture
def connectat(client: TestClient) -> TestClient:
    assert _registra(client).status_code == 201
    return client


def _resum(client: TestClient) -> dict:
    resposta = client.get("/api/jo/resum")
    assert resposta.status_code == 200
    return resposta.json()


def test_registre_jo_logout_i_login(client: TestClient):
    resposta = _registra(client)
    assert resposta.status_code == 201
    assert resposta.json() == {"id": 1, "nom": "Anna", "email": "anna@exemple.cat", "idioma": "es"}
    galeta = resposta.headers["set-cookie"].lower()
    assert "sessio=" in galeta and "httponly" in galeta and "samesite=lax" in galeta
    assert "path=/" in galeta and "max-age=2592000" in galeta and "secure" not in galeta
    assert client.get("/api/auth/jo").json()["email"] == "anna@exemple.cat"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/jo").status_code == 401
    assert client.post("/api/auth/logout").status_code == 204

    resposta = client.post(
        "/api/auth/login", json={"email": "ANNA@exemple.cat", "contrasenya": CONTRASENYA}
    )
    assert resposta.status_code == 200
    assert resposta.json()["nom"] == "Anna"
    assert client.get("/api/auth/jo").status_code == 200


def test_cap_cos_de_resposta_porta_secrets(client: TestClient):
    cossos = [_registra(client).text, client.get("/api/auth/jo").text]
    cossos.append(
        client.post("/api/auth/login", json={"email": "anna@exemple.cat", "contrasenya": CONTRASENYA}).text
    )
    for cos in cossos:
        for secret in ("hash", "sal", "token", CONTRASENYA):
            assert secret not in cos


def test_email_repetit_amb_majuscules(client: TestClient):
    _registra(client)
    resposta = _registra(client, email="Anna@Exemple.CAT")
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == {
        "codi": "EMAIL_REPETIT",
        "missatge": "Aquest correu ja està registrat.",
    }


@pytest.mark.parametrize(
    "cos",
    [
        {"nom": "Anna", "email": "anna@exemple.cat", "contrasenya": "curta", "idioma": "es"},
        {"nom": "Anna", "email": "no-es-correu", "contrasenya": CONTRASENYA, "idioma": "es"},
        {"nom": "   ", "email": "anna@exemple.cat", "contrasenya": CONTRASENYA, "idioma": "es"},
    ],
)
def test_registre_invalid(client: TestClient, cos: dict):
    resposta = client.post("/api/auth/registre", json=cos)
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codi"] == "DADES_INVALIDES"
    assert "set-cookie" not in resposta.headers


def test_credencials_incorrectes_mateix_missatge(client: TestClient):
    _registra(client)
    client.cookies.clear()
    dolenta = client.post("/api/auth/login", json={"email": "anna@exemple.cat", "contrasenya": "dolenta123"})
    inexistent = client.post("/api/auth/login", json={"email": "ningu@exemple.cat", "contrasenya": CONTRASENYA})
    for resposta in (dolenta, inexistent):
        assert resposta.status_code == 401
        assert resposta.json()["detail"] == {
            "codi": "CREDENCIALS",
            "missatge": "Correu o contrasenya incorrectes.",
        }
    assert client.get("/api/auth/jo").status_code == 401


def test_hash_i_sal_a_la_bd(client: TestClient, base_de_dades: Path):
    _registra(client)
    _registra(client, email="pau@exemple.cat", nom="Pau")
    con = sqlite3.connect(base_de_dades)
    files = con.execute("SELECT hash, sal FROM usuaris").fetchall()
    con.close()
    assert len(files) == 2
    assert all(CONTRASENYA not in hash_ and len(hash_) == 128 for hash_, _ in files)
    assert files[0][1] != files[1][1]
    assert files[0][0] != files[1][0]


def test_sense_sessio_401_i_rutes_publiques(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    for resposta in (
        client.put("/api/progres/video1", json={"segon": 1}),
        client.post("/api/paraules", json={"id_llico": "video1", "segment": 0, "paraula": "casa"}),
        client.get("/api/jo/resum"),
        client.get("/api/auth/jo"),
    ):
        assert resposta.status_code == 401
        assert resposta.json()["detail"]["codi"] == "SENSE_SESSIO"

    async def explicacio_falsa(id_llico: str, paraula: str, frase: str):
        return Explicacio(terme=paraula, que_vol_dir="x", que_vol_dir_aqui="y"), "ok"

    monkeypatch.setattr(explicacio, "obte_explicacio", explicacio_falsa)
    assert client.get("/api/cataleg").status_code == 200
    resposta = client.post("/api/explicacio", json={"id_llico": "video1", "paraula": "casa", "frase": "La casa."})
    assert resposta.status_code == 200


def test_progres_i_punts(connectat: TestClient):
    resposta = connectat.put("/api/progres/video1", json={"segon": 500, "completat": False})
    assert resposta.json() == {"segon": 100.0, "completat": False, "punts": {"xp": 0, "espurnes": 0}}
    assert _resum(connectat)["videos"] == {"video1": {"estat": "començat", "segon": 100.0}}

    resposta = connectat.put("/api/progres/video1", json={"segon": -3, "completat": True})
    assert resposta.json() == {"segon": 0.0, "completat": True, "punts": {"xp": 20, "espurnes": 5}}

    resposta = connectat.put("/api/progres/video1", json={"segon": 10, "completat": True})
    assert resposta.json()["punts"] == {"xp": 0, "espurnes": 0}

    resposta = connectat.put("/api/progres/video1", json={"segon": 20, "completat": False})
    assert resposta.json() == {"segon": 20.0, "completat": True, "punts": {"xp": 0, "espurnes": 0}}

    resum = _resum(connectat)
    assert resum["videos"] == {"video1": {"estat": "completat", "segon": 20.0}}
    assert (resum["xp"], resum["espurnes"], resum["nivell"], resum["xp_seguent_nivell"]) == (20, 5, 1, 100)
    assert resum["ratxa"] == 1

    resposta = connectat.put("/api/progres/desconeguda", json={"segon": 1, "completat": True})
    assert resposta.status_code == 404
    assert resposta.json()["detail"]["codi"] == "LLICO_DESCONEGUDA"


def test_paraules(connectat: TestClient):
    cos = {"id_llico": "video1", "segment": 3, "paraula": "Casa", "definicio": "Edifici"}
    assert connectat.post("/api/paraules", json=cos).json() == {"nova": True, "punts": {"xp": 2, "espurnes": 0}}
    cos["paraula"] = "casa,"
    assert connectat.post("/api/paraules", json=cos).json() == {"nova": False, "punts": {"xp": 0, "espurnes": 0}}
    cos["paraula"] = "«núvols»"
    assert connectat.post("/api/paraules", json=cos).json()["nova"] is True
    cos.update(id_llico="video2", paraula="casa")
    assert connectat.post("/api/paraules", json=cos).json()["nova"] is True

    resum = _resum(connectat)
    assert resum["xp"] == 6
    assert resum["paraules_noves"] == 2

    cos["paraula"] = " ¿! "
    assert connectat.post("/api/paraules", json=cos).status_code == 422
    cos.update(id_llico="desconeguda", paraula="gat")
    assert connectat.post("/api/paraules", json=cos).status_code == 404


def test_els_usuaris_no_comparteixen_punts(client: TestClient):
    _registra(client)
    client.put("/api/progres/video1", json={"segon": 1, "completat": True})
    client.post("/api/auth/logout")
    _registra(client, email="pau@exemple.cat", nom="Pau")
    resum = _resum(client)
    assert (resum["xp"], resum["espurnes"], resum["videos"]) == (0, 0, {})
    assert client.put("/api/progres/video1", json={"segon": 1, "completat": True}).json()["punts"]["xp"] == 20


def _moviments_els_dies(dies: list[date]) -> int:
    with usuaris.obre() as con:
        con.execute(
            "INSERT INTO usuaris (nom, email, hash, sal, creat) VALUES ('R', 'r@r.cat', 'h', 's', 'x')"
        )
        for dia in dies:
            con.execute(
                "INSERT INTO moviments (usuari_id, moneda, quantitat, motiu, ref, data)"
                " VALUES (1, 'xp', 1, 'prova', ?, ?)",
                (dia.isoformat(), f"{dia.isoformat()}T12:00:00"),
            )
    return punts.ratxa(1)


@pytest.mark.parametrize(
    ("enrere", "esperat"),
    [([0, 1, 2], 3), ([2], 0), ([1], 1), ([], 0), ([0, 2], 1), ([1, 2, 4], 2)],
)
def test_ratxa(enrere: list[int], esperat: int):
    avui = date.today()
    assert _moviments_els_dies([avui - timedelta(days=d) for d in enrere]) == esperat


def test_nivells():
    assert (punts.nivell(0), punts.xp_seguent_nivell(0)) == (1, 100)
    assert (punts.nivell(99), punts.nivell(100), punts.xp_seguent_nivell(150)) == (1, 2, 200)


def test_afegeix_moviment_ignora_ref_repetida():
    with usuaris.obre() as con:
        assert punts.afegeix_moviment(con, 7, "xp", 5, "prova", "ref:1") is True
        assert punts.afegeix_moviment(con, 7, "xp", 5, "prova", "ref:1") is False
        assert punts.afegeix_moviment(con, 7, "espurnes", 5, "prova", "ref:1") is True
    assert punts.saldos(7) == {"xp": 5, "espurnes": 5}


def test_sessio_caducada(connectat: TestClient, base_de_dades: Path):
    con = sqlite3.connect(base_de_dades)
    con.execute("UPDATE sessions SET caduca = '2000-01-01T00:00:00+00:00'")
    con.commit()
    assert connectat.get("/api/jo/resum").status_code == 401
    assert con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    con.close()
