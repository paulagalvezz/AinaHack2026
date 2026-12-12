"""Proves del magatzem de lliçons generades i de com entren al catàleg — B-15a.

Res d'aquí toca la xarxa ni ffmpeg. El que es prova és el que ha d'aguantar el dia
de la demo: que una lliçó generada es desi i es torni a trobar, i sobretot que res
del magatzem pugui tombar el catàleg precalculat, que és la xarxa de seguretat
(CLAUDE.md §4, decisió 3).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.contracte import Llico, Origen, Segment  # noqa: E402
from app.pipeline import magatzem  # noqa: E402
from app.routers import cataleg  # noqa: E402


def _llico(id_llico: str = "prova-usuari", titol: str = "Un vídeo portat per algú") -> Llico:
    return Llico(
        id=id_llico,
        titol=titol,
        origen=Origen.YOUTUBE,
        font_url="https://www.youtube.com/watch?v=xxxxxxxxxxx",
        llicencia="Vídeo portat per qui fa servir l'aplicació.",
        durada=76.6,
        tematica="Portat per tu",
        nivell="Sense nivell",
        mitja_url=f"/media/{id_llico}.mp4",
        segments=[Segment(inici=0, fi=4.2, text="Una frase de prova.")],
    )


@pytest.fixture(autouse=True)
def carpeta_neta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Cada prova amb la seva carpeta: res de tocar `data/llicons/`."""
    carpeta = tmp_path / "llicons"
    monkeypatch.setattr(magatzem, "CARPETA_LLICONS", carpeta)
    return carpeta


def test_desa_i_torna_a_trobar() -> None:
    assert magatzem.desa_llico(_llico()) is not None
    recuperada = magatzem.llegeix_llico("prova-usuari")
    assert recuperada is not None
    assert recuperada.titol == "Un vídeo portat per algú"
    assert len(recuperada.segments) == 1


def test_una_llico_desconeguda_no_es_cap_error() -> None:
    assert magatzem.llegeix_llico("no-hi-es") is None


def test_identificador_que_surt_de_la_carpeta_no_es_desa(carpeta_neta: Path) -> None:
    """Els identificadors vénen d'una URL: no poden escriure on vulguin."""
    assert magatzem.desa_llico(_llico("../fora")) is None
    assert magatzem.llegeix_llico("../fora") is None


def test_sense_carpeta_no_hi_ha_llicons_generades() -> None:
    assert magatzem.carrega_generades() == []


def test_un_fitxer_corromput_s_ignora_i_la_resta_segueix(carpeta_neta: Path) -> None:
    magatzem.desa_llico(_llico())
    carpeta_neta.joinpath("_trencat.json").write_text("{ això no és json", encoding="utf-8")
    generades = magatzem.carrega_generades()
    assert [llico.id for llico in generades] == ["prova-usuari"]


def test_el_cataleg_llista_les_generades_darrere_de_les_precalculades() -> None:
    magatzem.desa_llico(_llico())
    identificadors = [llico.id for llico in cataleg.carrega_catalog()]
    assert "prova-usuari" in identificadors
    # Les precalculades manen i van davant: són les de la demo.
    assert identificadors[-1] == "prova-usuari"


def test_una_generada_mai_tapa_una_precalculada() -> None:
    precalculades = cataleg._precalculades()
    if not precalculades:
        pytest.skip("No hi ha catàleg precalculat en aquesta màquina.")
    magatzem.desa_llico(_llico(precalculades[0].id, titol="Impostora"))
    trobades = [llico for llico in cataleg.carrega_catalog() if llico.id == precalculades[0].id]
    assert len(trobades) == 1
    assert trobades[0].titol == precalculades[0].titol


def test_el_cataleg_aguanta_un_magatzem_caigut(monkeypatch: pytest.MonkeyPatch) -> None:
    """Passi el que passi amb les generades, el catàleg precalculat ha de sortir."""

    def esclata() -> list[Llico]:
        raise RuntimeError("el magatzem no respon")

    monkeypatch.setattr(cataleg, "carrega_generades", esclata)
    precalculades = [llico.id for llico in cataleg._precalculades() + cataleg._de_videos()]
    assert [llico.id for llico in cataleg.carrega_catalog()] == precalculades

    # I, de totes maneres, `carrega_generades()` no llença mai.
    monkeypatch.setattr(magatzem, "CARPETA_LLICONS", Path("Z:/no/existeix/enlloc"))
    assert magatzem.carrega_generades() == []
