"""Proves del post-procés dels trossos.

Aquí no hi ha ni ffmpeg ni xarxa: només la lògica que converteix una llista de
silencis en trossos que semblin frases. És la part que caldrà tocar amb altres vídeos,
i és la que ha de quedar coberta.

    backend\\.venv\\Scripts\\python.exe -m pytest backend/tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.pipeline.talls import calcula_trossos  # noqa: E402


def _comprova_coherencia(trossos, durada) -> None:
    assert trossos, "hauria d'haver-hi trossos"
    assert trossos[0].inici >= 0
    assert trossos[-1].fi <= durada + 1e-6
    for anterior, seguent in zip(trossos, trossos[1:]):
        assert anterior.fi <= seguent.inici + 1e-6, "els trossos no es poden solapar"


def test_sense_silencis_un_sol_tros_partit_pel_maxim() -> None:
    trossos = calcula_trossos([], 30.0, durada_minima=1.2, durada_maxima=14.0)
    _comprova_coherencia(trossos, 30.0)
    assert len(trossos) == 3
    assert all(tros.durada <= 14.0 + 1e-6 for tros in trossos)


def test_talla_pel_mig_del_silenci() -> None:
    trossos = calcula_trossos([(4.0, 5.0)], 10.0)
    assert [round(tros.inici, 2) for tros in trossos] == [0.0, 4.5]
    assert round(trossos[0].fi, 2) == 4.5


def test_els_trossos_cobreixen_tot_el_mitja() -> None:
    silencis = [(float(i), float(i) + 0.4) for i in range(3, 60, 4)]
    durada = 62.0
    trossos = calcula_trossos(silencis, durada)
    _comprova_coherencia(trossos, durada)
    cobertura = sum(tros.durada for tros in trossos)
    assert abs(cobertura - durada) < 0.05


def test_els_curts_es_fusionen() -> None:
    # Silencis molt seguits: sense fusió sortirien trossos de mig segon.
    silencis = [(0.5, 0.6), (1.0, 1.1), (1.5, 1.6), (6.0, 6.4)]
    trossos = calcula_trossos(silencis, 12.0, durada_minima=1.2, durada_maxima=14.0)
    _comprova_coherencia(trossos, 12.0)
    assert all(tros.durada >= 1.2 - 1e-6 for tros in trossos)


def test_els_llargs_es_parteixen() -> None:
    trossos = calcula_trossos([(40.0, 40.5)], 100.0, durada_minima=1.2, durada_maxima=14.0)
    _comprova_coherencia(trossos, 100.0)
    assert all(tros.durada <= 14.0 + 1e-6 for tros in trossos)


def test_durada_zero_no_dona_res() -> None:
    assert calcula_trossos([], 0.0) == []
