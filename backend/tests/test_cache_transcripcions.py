"""Persistència de transcripcions sense xarxa, ffmpeg ni dades reals."""

import importlib
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.contracte import Llico, Origen, Segment
from app.pipeline import magatzem, muntatge
from app.services import feines, transcripcions


@pytest.fixture
def bd(tmp_path, monkeypatch):
    monkeypatch.setattr(magatzem, "CARPETA_LLICONS", tmp_path / "llicons")
    ruta = tmp_path / "transcripcions.db"
    monkeypatch.setenv("AINAHACK_BD_TRANSCRIPCIONS", str(ruta))
    return ruta


def llico(ident="AbcDefGhiJK"):
    return Llico(id=ident, titol="Vídeo de prova", origen=Origen.YOUTUBE,
                 font_url="https://www.youtube.com/watch?v=AbcDefGhiJK",
                 llicencia="Vídeo propi", durada=10, tematica="General", nivell="B1",
                 mitja_url=f"/media/{ident}.mp4",
                 segments=[Segment(inici=1.2, fi=4.8, text="Bon dia a tothom.")])


def test_relacional_i_recuperacio_sense_json_despres_reinici(bd):
    original = llico()
    assert magatzem.desa_llico(original)
    magatzem.ruta_llico(original.id).unlink()
    importlib.reload(transcripcions)
    recuperada = magatzem.llegeix_llico(original.id)
    assert recuperada == original
    assert [l.id for l in magatzem.carrega_generades()] == [original.id]
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT start,end,text FROM segments").fetchall() == [(1.2, 4.8, "Bon dia a tothom.")]
        assert con.execute("SELECT COUNT(*) FROM paraules").fetchone()[0] == 0


def test_fallada_json_conserva_bd_i_no_torna_a_transcriure(bd, monkeypatch):
    def falla(*args, **kwargs):
        raise OSError("disc ple")
    with monkeypatch.context() as m:
        m.setattr(Path, "write_text", falla)
        assert magatzem.desa_llico(llico()) == bd
    assert magatzem.llegeix_llico(llico().id) == llico()


def test_primera_generacio_desa_bd_abans_error_json_i_segon_us_no_fa_asr(bd, monkeypatch):
    crides = []
    def genera(*args, **kwargs):
        crides.append(True)
        return llico()
    monkeypatch.setattr(muntatge, "construeix_llico", genera)
    monkeypatch.setattr(feines, "marca_estat", lambda *a, **k: None)
    feina = SimpleNamespace(origen=feines.OrigenFeina.ENLLAC, referencia=llico().font_url)
    mitja = SimpleNamespace(id=llico().id, titol=llico().titol, durada=10,
                            mitja_url=llico().mitja_url, nomes_audio=False,
                            ruta_mitja=bd.parent / "video.mp4")
    def falla(*args, **kwargs):
        raise OSError("disc ple")
    with monkeypatch.context() as m:
        m.setattr(Path, "write_text", falla)
        primera, _ = feines._assegura_llico("prova", feina, mitja)
    assert primera == llico()
    assert not magatzem.ruta_llico(llico().id).exists()
    importlib.reload(transcripcions)
    segona, pas = feines._assegura_llico("prova", feina, mitja)
    assert segona == primera
    assert pas == feines.PAS_JA_FETA
    assert len(crides) == 1


def test_reutilitza_bd_antiga_per_url_sense_asr_i_conserva_paraules(bd, monkeypatch):
    transcripcions.desa(llico(), bd)
    with sqlite3.connect(bd) as con:
        con.execute("DROP TABLE metadades_llicons")
        con.execute("INSERT INTO paraules VALUES (?,0,'Bon',1.2,1.8,0,0,0)", (llico().id,))
    def prohibit(*args, **kwargs):
        pytest.fail("No s'ha de cridar Whisper quan SQLite ja té la transcripció")
    monkeypatch.setattr(muntatge, "construeix_llico", prohibit)
    feina = SimpleNamespace(origen=feines.OrigenFeina.ENLLAC, referencia=llico().font_url)
    mitja = SimpleNamespace(id="abcdefghijk", titol="Vídeo de prova", durada=10,
                            mitja_url="/media/abcdefghijk.mp4", nomes_audio=False)
    recuperada, pas = feines._assegura_llico("prova", feina, mitja)
    assert recuperada.id == "abcdefghijk"
    assert recuperada.segments == llico().segments
    assert pas == feines.PAS_JA_FETA
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT id FROM videos").fetchall() == [("AbcDefGhiJK",)]
        assert con.execute("SELECT w,start,end FROM paraules").fetchall() == [("Bon", 1.2, 1.8)]
    magatzem.ruta_llico(mitja.id).unlink()
    assert magatzem.llegeix_llico(mitja.id).segments == llico().segments


def test_json_es_migra_a_bd_al_primer_us(bd):
    ruta = magatzem.ruta_llico(llico().id)
    ruta.parent.mkdir()
    ruta.write_text(llico().model_dump_json(), encoding="utf-8")
    assert not bd.exists()
    assert magatzem.llegeix_llico(llico().id) == llico()
    assert transcripcions.carrega(llico().id, bd) == llico()


def test_sqlite_caigut_mante_json_operatiu(bd, monkeypatch):
    def falla(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(transcripcions, "desa", falla)
    assert magatzem.desa_llico(llico()) is not None
    assert magatzem.llegeix_llico(llico().id) == llico()
    assert not bd.exists()


def test_bastida_no_es_desa_a_bd(bd):
    assert not transcripcions.desa(llico("_prova"), bd)
    assert not bd.exists()


def test_conserva_transcripcio_millor_ja_desada(bd):
    transcripcions.desa(llico(), bd)
    nova = llico().model_copy(update={"segments": [Segment(inici=0, fi=8, text="Un text diferent.")]})
    transcripcions.desa(nova, bd)
    assert transcripcions.carrega(llico().id, bd).segments == llico().segments


def test_url_curta_reutilitza_id_original_sense_confondre_majuscules(bd):
    transcripcions.desa(llico(), bd)
    base = llico("abcdefghijk").model_copy(update={"font_url": "https://youtu.be/AbcDefGhiJK?t=20"})
    assert transcripcions.carrega(base.id, bd, base).segments == llico().segments
    transcripcions.desa(base, bd)
    with sqlite3.connect(bd) as con:
        assert con.execute("SELECT id FROM videos").fetchall() == [("AbcDefGhiJK",)]
