"""B-13: mostres de text locals i canonada sense xarxa."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.contracte import Origen
from app.pipeline import muntatge
from app.pipeline.estat import EstatCanonada, TrosDesat
from app.services import feines
from app.services.validation import SourceError, check_duration, comprova_idioma
from app.sources import downloader, uploader

CATALA = "Aquesta tarda anirem a la biblioteca a tornar els llibres que vam llegir ahir."
CASTELLA = "Esta tarde iremos a la biblioteca a devolver los libros que leímos ayer."


@pytest.mark.parametrize("text", [CATALA, "Hola!", "", "Hola, hola, hola, hola, hola, hola."])
def test_accepta_catala_i_mostres_incertes(text):
    comprova_idioma(text)


@pytest.mark.parametrize("text", [CASTELLA, "I would like to take the bus to the airport tonight."])
def test_rebutja_una_altra_llengua_clara(text):
    with pytest.raises(SourceError, match="WRONG_LANGUAGE") as exc:
        comprova_idioma(text)
    assert "català" in exc.value.message


def test_un_accent_de_whisper_no_decideix_tot_l_idioma():
    mostra = (
        "Hoy vamos a hablar sobre la importància de aprender idiomas. "
        "Quan viajamos, podemos conocer nuevas culturas y compartir experiencias con nuestros amigos. "
        "Mañana iremos a la montaña con toda la familia para disfrutar del buen tiempo. "
    )
    with pytest.raises(SourceError, match="WRONG_LANGUAGE"):
        comprova_idioma(mostra * 2)
    comprova_idioma(
        "Avui parlarem de la importància d'aprendre idiomes. Quan viatgem, podem conèixer "
        "altres cultures i compartir experiències amb els amics. Demà anirem a la muntanya."
    )


def test_topall_exacte_abans_de_convertir(tmp_path, monkeypatch):
    check_duration(300)
    fitxer = tmp_path / "prova.mp4"
    fitxer.write_bytes(b"prova")
    monkeypatch.setattr(uploader.normalise, "ffprobe", lambda *a, **k: {
        "format": {"duration": "300.01"}, "streams": [{"codec_type": "audio"}],
    })
    with pytest.raises(SourceError, match="TOO_LONG"):
        uploader.ingest(fitxer, dest_dir=tmp_path)


@pytest.mark.parametrize("amb_metadades", [True, False])
@pytest.mark.parametrize("durada,tipus,codi", [(301, "audio", "TOO_LONG"), (40, "video", "NO_AUDIO")])
def test_revalida_el_fitxer_real_de_la_cache(tmp_path, monkeypatch, amb_metadades, durada, tipus, codi):
    info = SimpleNamespace(video_id="abcdef12345", duration=40, is_live=False)
    (tmp_path / "abcdef12345.mp4").write_bytes(b"prova")
    monkeypatch.setattr(downloader, "read_sidecar", lambda *_: info if amb_metadades else None)
    monkeypatch.setattr(downloader, "probe", lambda _: info)
    monkeypatch.setattr(downloader.normalise, "ffprobe", lambda *a, **k: {
        "format": {"duration": durada}, "streams": [{"codec_type": tipus}],
    })
    with pytest.raises(SourceError, match=codi):
        downloader.download("https://youtu.be/abcdef12345", dest_dir=tmp_path)


@pytest.mark.parametrize("origen", [feines.OrigenFeina.ENLLAC, feines.OrigenFeina.FITXER])
@pytest.mark.parametrize("llengua", [CATALA, CASTELLA])
def test_comprova_abans_de_continuar_i_reaprofita_la_mostra(tmp_path: Path, monkeypatch, origen, llengua):
    feines.usa_base_dades(tmp_path / "feines.sqlite")
    feina, _ = feines.crea_o_recupera(origen, "prova", "prova")
    mitja = SimpleNamespace(
        id="prova", titol="Prova", ruta_mitja=tmp_path / "prova.mp4",
        mitja_url="/media/prova.mp4", durada=40, nomes_audio=False,
    )
    entrada = SimpleNamespace(path=mitja.ruta_mitja, info=SimpleNamespace(video_id="prova", title="Prova"))
    monkeypatch.setattr(feines, "download", lambda *_: entrada)
    monkeypatch.setattr(feines, "ingest_bytes", lambda *_: entrada)
    monkeypatch.setattr(feines, "prepara_fitxer_local", lambda *a, **k: mitja)
    monkeypatch.setattr(feines, "CARPETA_TREBALL", tmp_path)
    monkeypatch.setattr(feines, "llegeix_llico", lambda _: None)
    desades = []
    monkeypatch.setattr(feines, "desa_llico", lambda llico: desades.append(llico) or mitja.ruta_mitja)
    monkeypatch.setattr(muntatge, "obte_clau_api", lambda: None)
    estat = EstatCanonada("prova", 40, [
        TrosDesat(i, i * 10, (i + 1) * 10, f"{i}.wav") for i in range(4)
    ])
    estat.trossos[0].text = llengua  # ja pagat en una feina interrompuda
    monkeypatch.setattr(muntatge, "_prepara_trossos", lambda *a: estat)
    lots = []

    async def transcriu(rutes, *, en_acabar, **kwargs):
        lots.append(list(rutes))
        for i in rutes:
            en_acabar(i, llengua)

    monkeypatch.setattr(muntatge, "transcriu_trossos", transcriu)
    asyncio.run(feines.executa_feina(feina.id, b"prova"))
    resultat = feines.obte_feina(feina.id)
    if llengua == CASTELLA:
        assert lots == [[1, 2]]
        assert resultat.codi_error == "WRONG_LANGUAGE"
        assert not desades
    else:
        assert lots == [[1, 2], [3]]
        assert resultat.id_llico == "prova"
        assert desades[0].origen == (Origen.YOUTUBE if origen == feines.OrigenFeina.ENLLAC else Origen.FITXER)
