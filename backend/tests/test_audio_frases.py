"""Proves d'A-10: les dues versions de la frase.

**Cap prova d'aquest fitxer crida l'API**: `sintetitza` se substitueix per un doble que
compta les crides. L'única prova que executa ffmpeg de debò és la del final, que se
salta sola si a la màquina no hi ha ni el vídeo ni ffmpeg.

    backend\\.venv\\Scripts\\python.exe -m pytest backend/tests -q
"""

from __future__ import annotations

import asyncio
import shutil
import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.contracte import Llico, Origen, Segment  # noqa: E402
from app.llm.client_aina import ErrorModel  # noqa: E402
from app.pipeline.ffmpeg_eines import ErrorFfmpeg  # noqa: E402
from app.services import audio_frases as af  # noqa: E402

WAV = b"RIFF\x00\x00\x00\x00WAVEfmt "


def llico_de_prova(**canvis: object) -> Llico:
    dades: dict[str, object] = {
        "id": "noticies",
        "titol": "Notícies",
        "origen": Origen.CATALEG,
        "llicencia": "Ús intern",
        "durada": 140.757,
        "tematica": "Actualitat",
        "nivell": "B1",
        "mitja_url": "/media/noticies.mp4",
        "segments": [
            Segment(inici=0.0, fi=5.728, text="Comencem a prop a Itàlia."),
            Segment(inici=5.728, fi=8.056, text="A Germans d'Itàlia de Giorgia Meloni."),
        ],
    }
    dades.update(canvis)
    return Llico.model_validate(dades)


@pytest.fixture
def cataleg(monkeypatch):
    """Substitueix el catàleg de disc per una sola lliçó de prova."""
    llico = llico_de_prova()
    monkeypatch.setattr(af, "carrega_catalog", lambda: [llico])
    return llico


@pytest.fixture
def carpetes(tmp_path, monkeypatch):
    monkeypatch.setattr(af, "CARPETA_RETALLS", tmp_path / "retalls")
    monkeypatch.setattr(af, "CARPETA_CLARES", tmp_path / "clares")
    return tmp_path / "retalls", tmp_path / "clares"


# ─────────────────────────────── claus de cache ───────────────────────────────────


def test_clau_del_retall_es_determinista(cataleg):
    primer = af.clau_original(cataleg, cataleg.segments[0])
    assert primer == af.clau_original(cataleg, cataleg.segments[0])
    # Dos segments diferents no poden compartir fitxer.
    assert primer != af.clau_original(cataleg, cataleg.segments[1])
    # Ni el mateix tros de dos vídeos diferents.
    altra = llico_de_prova(mitja_url="/media/altra.mp4")
    assert primer != af.clau_original(altra, altra.segments[0])


def test_clau_de_la_versio_clara_depen_del_text(cataleg):
    segment = cataleg.segments[0]
    assert af.clau_clara(segment) == af.clau_clara(segment)
    # Els espais sobrants no canvien el so; la puntuació sí.
    igual = Segment(inici=99.0, fi=102.0, text="  Comencem a prop   a Itàlia. ")
    diferent = Segment(inici=0.0, fi=5.728, text="Comencem a prop a Itàlia")
    assert af.clau_clara(igual) == af.clau_clara(segment)
    assert af.clau_clara(diferent) != af.clau_clara(segment)


def test_urls_i_rutes(cataleg):
    segment = cataleg.segments[1]
    assert af.url_original(cataleg, segment) == (
        f"/media/retalls-segments/{af.clau_original(cataleg, segment)}.wav"
    )
    assert af.url_clara(segment) == f"/media/audio-frases/{af.clau_clara(segment)}.wav"
    assert af.ruta_original(cataleg, segment).name.endswith(".wav")


def test_el_marge_eixampla_el_tall_sense_sortir_del_video(cataleg):
    inici, fi = af.talls_del_segment(cataleg, cataleg.segments[0])
    # El primer segment comença a 0: no hi ha marge per davant.
    assert inici == 0.0
    assert fi == pytest.approx(5.728 + af.MARGE_S)

    darrer = Segment(inici=138.0, fi=140.757, text="Final.")
    _, fi_darrer = af.talls_del_segment(cataleg, darrer)
    assert fi_darrer == pytest.approx(cataleg.durada)


def test_una_frase_desmesurada_es_talla_per_un_espai():
    llarga = Segment(inici=0.0, fi=90.0, text="paraula " * 200)
    text, truncat = af.text_per_llegir(llarga)
    assert truncat is True
    assert len(text) <= af.MAXIM_CARACTERS
    assert not text.endswith(" ")
    assert text.split()[-1] == "paraula", "no s'ha de tallar enmig d'una paraula"


# ───────────────────────────── el retall (ffmpeg) ─────────────────────────────────


def _fals_retall(_origen, _inici, _fi, desti: Path) -> Path:
    desti.parent.mkdir(parents=True, exist_ok=True)
    desti.write_bytes(WAV)
    return desti


def test_el_retall_no_crida_cap_model_i_el_segon_cop_no_fa_feina(
    cataleg, carpetes, monkeypatch
):
    retalls, _ = carpetes
    crides: list[tuple[float, float]] = []

    def fals(origen, inici, fi, desti):
        crides.append((inici, fi))
        return _fals_retall(origen, inici, fi, desti)

    def matxa_prohibida(*_args, **_params):
        raise AssertionError("el retall no ha de cridar Matxa")

    monkeypatch.setattr(af, "retalla_audio", fals)
    monkeypatch.setattr(af, "sintetitza", matxa_prohibida)
    monkeypatch.setattr(af, "ruta_del_mitja", lambda _llico: Path(__file__))

    primer = asyncio.run(af.obte_audio_frase("noticies", 0, "original"))
    assert primer.url.startswith("/media/retalls-segments/")
    assert primer.truncat is False
    assert len(crides) == 1
    assert crides[0] == pytest.approx((0.0, 5.728 + af.MARGE_S))
    assert len(list(retalls.glob("*.wav"))) == 1
    assert not list(retalls.glob("*.tmp.wav")), "no hi pot quedar cap escriptura a mitges"

    segon = asyncio.run(af.obte_audio_frase("noticies", 0, "original"))
    assert segon == primer
    assert len(crides) == 1, "el fitxer ja és a disc: no s'ha de tornar a cridar ffmpeg"


def test_dos_clics_alhora_comparteixen_el_retall(cataleg, carpetes, monkeypatch):
    crides: list[float] = []

    async def fals_lent(origen, inici, fi, desti):
        crides.append(inici)
        await asyncio.sleep(0.05)
        return _fals_retall(origen, inici, fi, desti)

    # `asyncio.to_thread` d'una corutina no serveix: se substitueix tot el pas a fil.
    async def a_fil(funcio, *args):
        return await funcio(*args)

    monkeypatch.setattr(af, "retalla_audio", fals_lent)
    monkeypatch.setattr(af.asyncio, "to_thread", a_fil)
    monkeypatch.setattr(af, "ruta_del_mitja", lambda _llico: Path(__file__))

    async def dos():
        return await asyncio.gather(
            af.obte_audio_frase("noticies", 1, "original"),
            af.obte_audio_frase("noticies", 1, "original"),
        )

    primer, segon = asyncio.run(dos())
    assert primer == segon
    assert len(crides) == 1


def test_un_fitxer_buit_no_compta_com_a_cache(cataleg, carpetes, monkeypatch):
    retalls, _ = carpetes
    crides: list[float] = []

    def fals(origen, inici, fi, desti):
        crides.append(inici)
        return _fals_retall(origen, inici, fi, desti)

    monkeypatch.setattr(af, "retalla_audio", fals)
    monkeypatch.setattr(af, "ruta_del_mitja", lambda _llico: Path(__file__))
    buit = af.ruta_original(cataleg, cataleg.segments[0], retalls)
    buit.parent.mkdir(parents=True, exist_ok=True)
    buit.write_bytes(b"")

    asyncio.run(af.obte_audio_frase("noticies", 0, "original"))
    assert len(crides) == 1


def test_si_no_hi_ha_video_ho_diu_en_catala(cataleg, carpetes, monkeypatch):
    monkeypatch.setattr(af, "ruta_del_mitja", lambda _llico: Path("no-existeix.mp4"))
    with pytest.raises(af.ErrorSegment) as e:
        asyncio.run(af.obte_audio_frase("noticies", 0, "original"))
    assert e.value.codi == "SENSE_MITJA"
    assert "vídeo" in e.value.missatge


def test_un_mitja_de_fora_de_media_no_es_retalla(cataleg):
    fugitiva = llico_de_prova(mitja_url="/media/../../secret.mp4")
    with pytest.raises(af.ErrorSegment) as e:
        af.ruta_del_mitja(fugitiva)
    assert e.value.codi == "SENSE_MITJA"


# ─────────────────────────── la versió clara (Matxa) ──────────────────────────────


def test_la_versio_clara_crida_matxa_un_sol_cop(cataleg, carpetes, monkeypatch):
    _, clares = carpetes
    crides: list[str] = []

    async def fals(text: str, *, velocitat: float = 1.0) -> bytes:
        crides.append(text)
        return WAV

    monkeypatch.setattr(af, "sintetitza", fals)

    primer = asyncio.run(af.obte_audio_frase("noticies", 0, "clar"))
    assert primer.url.startswith("/media/audio-frases/")
    assert crides == ["Comencem a prop a Itàlia."]
    assert len(list(clares.glob("*.wav"))) == 1
    assert not list(clares.glob("*.tmp.wav"))

    segon = asyncio.run(af.obte_audio_frase("noticies", 0, "clar"))
    assert segon == primer
    assert len(crides) == 1, "el fitxer ja és a disc: no s'ha de tornar a cridar Matxa"


# ───────────────── independència: si una falla, l'altra segueix ───────────────────


def test_si_matxa_falla_el_retall_segueix_funcionant(cataleg, carpetes, monkeypatch):
    async def matxa_morta(text: str, *, velocitat: float = 1.0) -> bytes:
        raise ErrorModel("El servei de veu no ha pogut respondre ara mateix.")

    monkeypatch.setattr(af, "sintetitza", matxa_morta)
    monkeypatch.setattr(af, "retalla_audio", _fals_retall)
    monkeypatch.setattr(af, "ruta_del_mitja", lambda _llico: Path(__file__))

    with pytest.raises(ErrorModel) as e:
        asyncio.run(af.obte_audio_frase("noticies", 0, "clar"))
    assert "veu" in e.value.missatge

    # La mateixa frase, l'altra versió: no s'ha d'haver contagiat.
    original = asyncio.run(af.obte_audio_frase("noticies", 0, "original"))
    assert original.url.startswith("/media/retalls-segments/")


def test_si_ffmpeg_falla_la_versio_clara_segueix_funcionant(cataleg, carpetes, monkeypatch):
    def ffmpeg_mort(*_args):
        raise ErrorFfmpeg("«ffmpeg» ha fallat (codi 1)")

    async def matxa(text: str, *, velocitat: float = 1.0) -> bytes:
        return WAV

    monkeypatch.setattr(af, "retalla_audio", ffmpeg_mort)
    monkeypatch.setattr(af, "sintetitza", matxa)
    monkeypatch.setattr(af, "ruta_del_mitja", lambda _llico: Path(__file__))

    with pytest.raises(ErrorModel) as e:
        asyncio.run(af.obte_audio_frase("noticies", 0, "original"))
    assert e.value.codi == "SENSE_RETALL"
    assert "vídeo" in e.value.missatge
    retalls, _ = carpetes
    assert not list(retalls.glob("*")), "una fallada no pot deixar restes a la cache"

    clar = asyncio.run(af.obte_audio_frase("noticies", 0, "clar"))
    assert clar.url.startswith("/media/audio-frases/")


# ───────────────────────────── segments inexistents ───────────────────────────────


@pytest.mark.parametrize("peticio", [("noticies", 9), ("no-hi-es", 0)])
def test_una_frase_que_no_existeix_es_diu_en_catala(cataleg, peticio):
    with pytest.raises(af.ErrorSegment) as e:
        asyncio.run(af.obte_audio_frase(peticio[0], peticio[1], "original"))
    assert e.value.missatge.endswith(".")


# ─────────────────────── retall de debò, si la màquina pot ────────────────────────

VIDEO_DE_PROVA = af.CARPETA_MITJANS / "noticies.mp4"


@pytest.mark.skipif(
    not VIDEO_DE_PROVA.is_file() or shutil.which("ffmpeg") is None,
    reason="cal el vídeo de `media/` i ffmpeg a la màquina",
)
def test_el_retall_de_debo_dura_el_que_ha_de_durar(cataleg, carpetes):
    from app.pipeline.ffmpeg_eines import durada_del_mitja

    segment = cataleg.segments[1]
    resultat = asyncio.run(af.obte_audio_original(cataleg, segment))
    ruta = af.ruta_original(cataleg, segment)
    assert ruta.is_file() and ruta.stat().st_size > 0
    assert resultat.url.endswith(ruta.name)

    inici, fi = af.talls_del_segment(cataleg, segment)
    assert durada_del_mitja(ruta) == pytest.approx(fi - inici, abs=0.05)
