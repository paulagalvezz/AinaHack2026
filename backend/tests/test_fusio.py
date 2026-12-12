"""Proves de la fusió de frases.

Els casos surten de la transcripció real de `noticias.mp4`: són els talls que es van
veure trencats al navegador, no exemples inventats.
"""

from __future__ import annotations

import sys
from pathlib import Path

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.contracte import Segment  # noqa: E402
from app.pipeline.fusio import cal_fusionar, es_connector, fusiona_segments  # noqa: E402


def _segments(dades: list[tuple[float, float, str]]) -> list[Segment]:
    return [Segment(inici=i, fi=f, text=t) for i, f, t in dades]


def test_fusiona_quan_el_seguent_comenca_per_connector() -> None:
    entrada = _segments(
        [
            (13.127, 16.941, "Amb el propi cos, amb penes que poden arribar fins als dos anys de presó."),
            (16.941, 18.473, "Si s'actua en grup."),
        ]
    )
    sortida, fusions, blocades = fusiona_segments(entrada)
    assert (fusions, blocades) == (1, 0)
    assert len(sortida) == 1
    assert sortida[0].text == (
        "Amb el propi cos, amb penes que poden arribar fins als dos anys de presó "
        "si s'actua en grup."
    )
    assert (sortida[0].inici, sortida[0].fi) == (13.127, 18.473)


def test_els_noms_propis_conserven_la_majuscula() -> None:
    entrada = _segments(
        [
            (0.0, 3.0, "A l'agost del dos mil vint-i-quatre,"),
            (3.0, 6.0, "Milei va suprimir per decret una unitat."),
        ]
    )
    sortida, _, _ = fusiona_segments(entrada)
    # Fusiona perquè el primer no acaba en punt, però `Milei` no és a la llista
    # tancada i per tant no es toca.
    assert sortida[0].text.endswith("Milei va suprimir per decret una unitat.")


def test_els_punts_suspensius_desapareixen_en_cosir() -> None:
    entrada = _segments(
        [
            (92.262, 95.149, "A l'octubre, el ministre de Justícia va confirmar..."),
            (95.149, 98.519, "Que havia rebaixat les penes a dos exagents."),
        ]
    )
    sortida, _, _ = fusiona_segments(entrada)
    assert sortida[0].text == (
        "A l'octubre, el ministre de Justícia va confirmar que havia rebaixat les "
        "penes a dos exagents."
    )


def test_el_topall_bloca_les_cadenes_llargues() -> None:
    entrada = _segments(
        [(float(i) * 6, float(i + 1) * 6, "De moment continua") for i in range(6)]
    )
    sortida, _, blocades = fusiona_segments(entrada, durada_maxima=20.0)
    assert blocades > 0
    assert all(segment.fi - segment.inici <= 20.0 + 1e-6 for segment in sortida)


def test_la_cobertura_no_canvia() -> None:
    entrada = _segments(
        [
            (0.0, 4.0, "Comencem per Itàlia,"),
            (4.0, 7.5, "on la coalició de govern."),
            (7.5, 11.0, "Des de l'abril es considera delicte."),
            (11.0, 13.0, "Amb el propi cos."),
        ]
    )
    sortida, _, _ = fusiona_segments(entrada)
    assert sortida[0].inici == 0.0
    assert sortida[-1].fi == 13.0
    assert sum(s.fi - s.inici for s in sortida) == 13.0
    for anterior, seguent in zip(sortida, sortida[1:]):
        assert anterior.fi == seguent.inici


def test_no_fusiona_dues_frases_independents() -> None:
    entrada = _segments(
        [
            (0.0, 3.0, "És la mort a la forca."),
            (3.0, 6.0, "Travessem l'oceà."),
        ]
    )
    sortida, fusions, _ = fusiona_segments(entrada)
    assert fusions == 0
    assert len(sortida) == 2


def test_la_llista_de_connectors_es_tancada() -> None:
    assert es_connector("que") and es_connector("d'") and es_connector("però")
    assert es_connector("pero")  # tolera la forma sense accent
    assert not es_connector("milei") and not es_connector("comencem")


def test_text_buit_no_fusiona() -> None:
    assert not cal_fusionar("", "de res")
    assert not cal_fusionar("Una frase", "")


def test_no_fusiona_quan_el_connector_obre_tema_nou() -> None:
    # Cas real: «D'Itàlia anem a Eslovàquia» obre país nou. Fusionar-ho donaria
    # «…si s'actua en grup d'Itàlia anem a Eslovàquia», que ningú no ha dit.
    entrada = _segments(
        [
            (0.0, 4.0, "Amb penes que poden arribar fins als dos anys de presó si s'actua en grup."),
            (4.0, 9.0, "D'Itàlia anem a Eslovàquia, on el Partit Nacional Eslovac forma part del govern."),
        ]
    )
    sortida, fusions, _ = fusiona_segments(entrada)
    assert fusions == 0
    assert len(sortida) == 2


def test_el_mateix_connector_si_fusiona_quan_continua() -> None:
    entrada = _segments(
        [
            (0.0, 3.0, "Hi han destacat la deportació massiva."),
            (3.0, 6.0, "D'emigrants amb les batudes de la policia migratòria."),
        ]
    )
    sortida, fusions, _ = fusiona_segments(entrada)
    assert fusions == 1
    assert sortida[0].text.startswith("Hi han destacat la deportació massiva d'emigrants")
