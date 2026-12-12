from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import aplicacio  # noqa: E402
from app.pipeline import magatzem  # noqa: E402
from app.routers import cataleg  # noqa: E402
from app.services import llicons  # noqa: E402

YT = "abcdEFGH_-1"
PUJADA = "up_1f3c8a9b2d4"
TIKTOK = "tt_7427168782369492256"
SENSE_TRANSCRIPCIO = "noXXXXXXXX0"


def _llico_json(id_llico: str, titol: str) -> dict:
    return {
        "id": id_llico,
        "titol": titol,
        "origen": "cataleg",
        "llicencia": "CC BY",
        "durada": 10,
        "tematica": "Esports",
        "nivell": "A2",
        "mitja_url": f"/media/{id_llico}.mp4",
        "segments": [{"inici": 0, "fi": 1, "text": "Hola."}],
    }


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    videos = tmp_path / "videos"
    videos.mkdir()
    for video_id in (YT, PUJADA, TIKTOK, SENSE_TRANSCRIPCIO):
        (videos / f"{video_id}.mp4").write_bytes(bytes(range(256)) * 8)
    (videos / f"{PUJADA}.json").write_text(
        json.dumps({"title": "Pujada del sidecar", "webpage_url": "https://exemple.cat/v"}),
        encoding="utf-8",
    )

    db = tmp_path / "transcripcions.db"
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE videos (id TEXT PRIMARY KEY, titol TEXT, durada REAL,"
        " text_sencer TEXT, url TEXT, categoria TEXT);"
        "CREATE TABLE segments (video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT,"
        " finestra_id INTEGER, paraula_inici INTEGER, paraula_fi INTEGER,"
        " PRIMARY KEY (video_id, id));"
    )
    con.executemany(
        "INSERT INTO videos (id, titol, durada, url, categoria) VALUES (?, ?, ?, ?, ?)",
        [
            (YT, "Partit de la jornada", 120.5, f"https://www.youtube.com/watch?v={YT}", "Esports"),
            (PUJADA, None, 30.0, None, None),
            (TIKTOK, "Un tiktok", 60.0, "https://tiktok.com/x", "Notícies i actualitat"),
            ("noMp4XXXXXX", "Sense fitxer", 5.0, None, "Esports"),
        ],
    )
    con.executemany(
        "INSERT INTO segments (video_id, id, start, end, text) VALUES (?, ?, ?, ?, ?)",
        [
            (YT, 1, 2.0, 3.5, "Segona frase."),
            (YT, 0, 0.0, 2.0, "Primera frase."),
            (PUJADA, 0, 0.0, 1.0, "Hola."),
            (TIKTOK, 0, 0.0, 1.0, "Bon dia."),
            ("noMp4XXXXXX", 0, 0.0, 1.0, "Res."),
        ],
    )
    con.commit()
    con.close()

    carpeta_cataleg = tmp_path / "catalog"
    carpeta_cataleg.mkdir()
    (carpeta_cataleg / "videos.json").write_text(
        json.dumps(
            [
                {"id": "CAT-002", "categoria": "Notícies i actualitat", "video_id": TIKTOK},
                {"id": "CAT-001", "categoria": "Esports", "video_id": YT, "nivell": "A2"},
            ]
        ),
        encoding="utf-8",
    )
    (carpeta_cataleg / "noticies.json").write_text(
        json.dumps(_llico_json("noticies", "Notícies")), encoding="utf-8"
    )
    (carpeta_cataleg / "_prova.json").write_text(
        json.dumps(_llico_json("_prova", "Prova")), encoding="utf-8"
    )

    monkeypatch.setattr(llicons, "CARPETA_VIDEOS", videos)
    monkeypatch.setattr(llicons, "DB_PATH", db)
    monkeypatch.setattr(llicons, "CATALOG_PATH", carpeta_cataleg / "videos.json")
    monkeypatch.setattr(llicons, "_avisats", set())
    monkeypatch.setattr(cataleg, "CARPETA_CATALEG", carpeta_cataleg)
    monkeypatch.setattr(magatzem, "CARPETA_LLICONS", tmp_path / "llicons")

    muntatge = next(r for r in aplicacio.routes if getattr(r, "name", None) == "videos")
    monkeypatch.setattr(muntatge.app, "all_directories", [videos])

    return TestClient(aplicacio)


def test_llista_i_ordre(client: TestClient, capsys: pytest.CaptureFixture[str]):
    resposta = client.get("/api/cataleg")
    assert resposta.status_code == 200
    ids = [resum["id"] for resum in resposta.json()]
    assert ids == [TIKTOK, YT, PUJADA, "noticies"]
    assert "S'ignora" not in capsys.readouterr().out


def test_sense_transcripcio_no_surt_i_savisa_un_cop(
    client: TestClient, capsys: pytest.CaptureFixture[str]
):
    client.get("/api/cataleg")
    client.get("/api/cataleg")
    sortida = capsys.readouterr().out
    assert sortida.count(f"[cataleg] Sense transcripció: {SENSE_TRANSCRIPCIO}") == 1
    assert client.get(f"/api/cataleg/{SENSE_TRANSCRIPCIO}").status_code == 404
    assert client.get("/api/cataleg/noMp4XXXXXX").status_code == 404


def test_mapatge_de_camps(client: TestClient):
    llico = client.get(f"/api/cataleg/{YT}").json()
    assert llico["titol"] == "Partit de la jornada"
    assert llico["origen"] == "cataleg"
    assert llico["font_url"] == f"https://www.youtube.com/watch?v={YT}"
    assert llico["llicencia"] == llicons.LLICENCIA_PER_DEFECTE
    assert llico["durada"] == 120.5
    assert llico["tematica"] == "Esports"
    assert llico["nivell"] == "A2"
    assert llico["mitja_url"] == f"/media/videos/{YT}.mp4"
    assert llico["portada_url"] == f"https://i.ytimg.com/vi/{YT}/hqdefault.jpg"
    assert llico["segments"] == [
        {"inici": 0.0, "fi": 2.0, "text": "Primera frase."},
        {"inici": 2.0, "fi": 3.5, "text": "Segona frase."},
    ]
    assert llico["explicacions"] == [] and llico["preguntes"] == []

    pujada = client.get(f"/api/cataleg/{PUJADA}").json()
    assert pujada["titol"] == "Pujada del sidecar"
    assert pujada["font_url"] == "https://exemple.cat/v"
    assert pujada["origen"] == "fitxer"
    assert pujada["tematica"] == "Sense categoria"
    assert pujada["nivell"] == llicons.NIVELL_PER_DEFECTE
    assert pujada["portada_url"] is None

    tiktok = client.get(f"/api/cataleg/{TIKTOK}").json()
    assert tiktok["origen"] == "cataleg"
    assert tiktok["portada_url"] is None


def test_origen_youtube_fora_del_cataleg(client: TestClient):
    llicons.CATALOG_PATH.write_text("[]", encoding="utf-8")
    assert client.get(f"/api/cataleg/{TIKTOK}").json()["origen"] == "youtube"
    assert client.get(f"/api/cataleg/{YT}").json()["origen"] == "youtube"


def test_llicons_json(client: TestClient):
    (cataleg.CARPETA_CATALEG / "duplicat.json").write_text(
        json.dumps(_llico_json(YT, "Versió JSON")), encoding="utf-8"
    )
    resums = client.get("/api/cataleg").json()
    ids = [resum["id"] for resum in resums]
    assert ids == [TIKTOK, YT, PUJADA, "noticies"]
    assert "videos" not in ids and "_prova" not in ids
    assert resums[1]["titol"] == "Versió JSON"
    assert client.get("/api/cataleg/noticies").json()["titol"] == "Notícies"
    assert client.get(f"/api/cataleg/{YT}").json()["titol"] == "Versió JSON"


def test_404(client: TestClient):
    resposta = client.get("/api/cataleg/no-existeix")
    assert resposta.status_code == 404
    assert "no-existeix" in resposta.json()["detail"]


def test_range_206(client: TestClient):
    resposta = client.get(f"/media/videos/{YT}.mp4", headers={"Range": "bytes=0-1023"})
    assert resposta.status_code == 206
    assert resposta.headers["content-range"] == "bytes 0-1023/2048"
    assert len(resposta.content) == 1024
