from __future__ import annotations

import ast
import sqlite3
import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.llm.client_aina import ErrorModel  # noqa: E402
from app.main import aplicacio  # noqa: E402
from app.services import idiomes, traduccio, usuaris  # noqa: E402

COS = {"nom": "Marie", "email": "marie@exemple.cat", "contrasenya": "contrasenya123"}


@pytest.fixture(autouse=True)
def base_de_dades(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    usuaris.usa_base_dades(tmp_path / "usuaris.sqlite")
    monkeypatch.setattr(traduccio, "RUTA_BD", tmp_path / "transcripcions.db")
    yield tmp_path / "usuaris.sqlite"
    usuaris.usa_base_dades(tmp_path / "ja-no-s-usa.sqlite")


@pytest.fixture
def client() -> TestClient:
    return TestClient(aplicacio)


def test_els_codis_coincideixen_amb_l_script_de_traduccio():
    arbre = ast.parse((ARREL_BACKEND / "scripts" / "translate.py").read_text(encoding="utf-8"))
    script = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in arbre.body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in ("IDIOMES", "NOMS_IDIOMA")
    }
    assert set(idiomes.IDIOMES) == set(script["NOMS_IDIOMA"]) == set(script["IDIOMES"])
    assert idiomes.NOMS_SALAMANDRA == script["IDIOMES"]


def test_registre_amb_idioma(client: TestClient):
    resposta = client.post("/api/auth/registre", json={**COS, "idioma": "fr"})
    assert resposta.status_code == 201
    assert resposta.json()["idioma"] == "fr"
    assert client.get("/api/auth/jo").json()["idioma"] == "fr"
    client.cookies.clear()
    login = client.post("/api/auth/login", json={"email": COS["email"], "contrasenya": COS["contrasenya"]})
    assert login.json()["idioma"] == "fr"


@pytest.mark.parametrize("cos", [COS, {**COS, "idioma": "xx"}, {**COS, "idioma": ""}])
def test_registre_sense_idioma_valid(client: TestClient, cos: dict):
    resposta = client.post("/api/auth/registre", json=cos)
    assert resposta.status_code == 422
    assert "set-cookie" not in resposta.headers


def test_patch_jo(client: TestClient):
    assert client.patch("/api/auth/jo", json={"idioma": "en"}).status_code == 401
    client.post("/api/auth/registre", json={**COS, "idioma": "fr"})

    resposta = client.patch("/api/auth/jo", json={"idioma": "en"})
    assert resposta.status_code == 200
    assert resposta.json() == {"id": 1, "nom": "Marie", "email": COS["email"], "idioma": "en"}
    assert client.patch("/api/auth/jo", json={"nom": "  Marie C.  "}).json()["nom"] == "Marie C."
    assert client.get("/api/auth/jo").json() == {**resposta.json(), "nom": "Marie C."}

    assert client.patch("/api/auth/jo", json={"idioma": "klingon"}).json()["detail"]["codi"] == "IDIOMA_NO_SUPORTAT"
    assert client.patch("/api/auth/jo", json={"nom": "   "}).status_code == 422
    assert client.get("/api/auth/jo").json()["idioma"] == "en"


def test_migra_una_base_de_dades_antiga(tmp_path: Path, client: TestClient):
    antiga = tmp_path / "antiga.sqlite"
    con = sqlite3.connect(antiga)
    con.execute(
        "CREATE TABLE usuaris (id INTEGER PRIMARY KEY, nom TEXT NOT NULL,"
        " email TEXT NOT NULL UNIQUE COLLATE NOCASE, hash TEXT NOT NULL, sal TEXT NOT NULL, creat TEXT NOT NULL)"
    )
    con.execute("INSERT INTO usuaris VALUES (1, 'Vell', 'vell@exemple.cat', 'h', 's', '2026-01-01')")
    con.commit()
    con.close()

    usuaris.usa_base_dades(antiga)
    assert usuaris.per_email("vell@exemple.cat")["idioma"] == "es"
    assert client.post("/api/auth/registre", json={**COS, "idioma": "de"}).json()["idioma"] == "de"
    with usuaris.obre() as con:
        assert "idioma" in [fila[1] for fila in con.execute("PRAGMA table_info(usuaris)")]


def test_traduccio_amb_cache(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    crides: list[tuple[str, str]] = []

    async def salamandra(text: str, desti: str) -> str:
        crides.append((text, desti))
        return "Good morning everyone"

    monkeypatch.setattr(traduccio, "demana_traduccio", salamandra)
    for _ in range(2):
        resposta = client.post("/api/traduccio/text", json={"text": "Bon dia a tothom", "idioma": "en"})
        assert resposta.status_code == 200
        assert resposta.json() == {"traduccio": "Good morning everyone", "idioma": "en"}
    assert crides == [("Bon dia a tothom", "English")]


def test_traduccio_errors(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    async def caigut(text: str, desti: str) -> str:
        raise ErrorModel("El servei de models no ha pogut respondre ara mateix.")

    monkeypatch.setattr(traduccio, "demana_traduccio", caigut)
    assert client.post("/api/traduccio/text", json={"text": "Hola", "idioma": "xx"}).status_code == 422
    assert client.post("/api/traduccio/text", json={"text": "x" * 2001, "idioma": "en"}).status_code == 422
    resposta = client.post("/api/traduccio/text", json={"text": "Hola", "idioma": "en"})
    assert resposta.status_code == 503
    assert resposta.json()["detail"]["missatge"].startswith("No s'ha pogut traduir")


def test_la_traduccio_del_terme_es_desa_a_la_paraula(client: TestClient):
    client.post("/api/auth/registre", json={**COS, "idioma": "fr"})
    with usuaris.obre() as con:
        usuari_id = con.execute("SELECT id FROM usuaris").fetchone()[0]
        dades = {"id_llico": "v", "segment": 0, "paraula": "mercat"}
        assert usuaris.desa_paraula(con, usuari_id, dades) is True
        assert usuaris.desa_paraula(con, usuari_id, {**dades, "traduccio": "marché"}) is False
        assert con.execute("SELECT traduccio FROM paraules_usuari").fetchone()[0] == "marché"
