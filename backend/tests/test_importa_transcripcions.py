import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.importa_transcripcions import importa


@pytest.fixture
def bd(tmp_path):
    ruta = tmp_path / "transcripcions.db"
    with sqlite3.connect(ruta) as con:
        con.executescript("""
            CREATE TABLE videos (id TEXT PRIMARY KEY, titol TEXT, durada REAL,
                                 text_sencer TEXT, url TEXT, categoria TEXT);
            CREATE TABLE finestres (video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT);
            CREATE TABLE segments (video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT,
                                   finestra_id INTEGER, paraula_inici INTEGER, paraula_fi INTEGER);
            CREATE TABLE frases (video_id TEXT, id INTEGER, text TEXT);
            CREATE TABLE paraules (video_id TEXT, idx INTEGER, w TEXT, start REAL, end REAL,
                                   finestra_id INTEGER, segment_id INTEGER, frase_id INTEGER);
        """)
    return ruta


def font(tmp_path, **canvis):
    dades = {"id": "demo", "titol": "Vídeo propi", "durada": 4.5,
             "font_url": "https://example.org/demo", "segments": [
                 {"inici": 1.25, "fi": 3.75, "text": "Bon dia."}]}
    dades.update(canvis)
    ruta = tmp_path / f"{dades['id']}.json"
    ruta.write_text(json.dumps(dades), encoding="utf-8")
    return ruta


def test_simulacio_i_importacio_idempotent_sense_inventar_temps(tmp_path, bd):
    ruta = font(tmp_path)
    abans = bd.read_bytes()
    assert importa([ruta], bd)[0]["estat"] == "pendent"
    assert bd.read_bytes() == abans
    assert importa([ruta], bd, desa=True)[0]["estat"] == "importat"
    abans = bd.read_bytes()
    assert importa([ruta], bd, desa=True)[0]["estat"] == "conservat"
    assert bd.read_bytes() == abans
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT start,end,text,paraula_inici,paraula_fi FROM segments").fetchall() == [
            (1.25, 3.75, "Bon dia.", None, None)]
        assert con.execute("SELECT COUNT(*) FROM paraules").fetchone()[0] == 0


def test_mateixa_url_conserva_dades_existents(tmp_path, bd):
    importa([font(tmp_path)], bd, desa=True)
    ruta = font(tmp_path, id="DEMO", titol="Un altre títol")
    assert importa([ruta], bd, desa=True)[0]["id"] == "demo"
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT titol FROM videos").fetchall() == [("Vídeo propi",)]


def test_conserva_temps_paraules_de_la_font(tmp_path, bd):
    ruta = font(tmp_path, segments=[{"start": 1.25, "end": 3.75, "text": "Bon dia.",
                                   "words": [{"w": "Bon", "start": 1.4, "end": 1.9},
                                             {"w": "dia.", "start": 2.3, "end": 3.1}]}])
    importa([ruta], bd, desa=True)
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT w,start,end FROM paraules ORDER BY idx").fetchall() == [
            ("Bon", 1.4, 1.9), ("dia.", 2.3, 3.1)]


@pytest.mark.parametrize("segments", [
    [{"inici": 0, "fi": 5, "text": "Bon dia."}],
    [{"inici": 0, "fi": 2, "text": "[bastida] text"}],
    [{"inici": 0, "fi": 2, "text": ""}],
    [{"inici": 0, "fi": float("nan"), "text": "Bon dia."}],
])
def test_rebutja_fonts_invalides_sense_importacio_parcial(tmp_path, bd, segments):
    bona = font(tmp_path)
    dolenta = font(tmp_path, id="dolenta", segments=segments)
    with pytest.raises(ValueError):
        importa([bona, dolenta], bd, desa=True)
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 0
