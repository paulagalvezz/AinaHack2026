"""La sortida per consola no pot tombar el precàlcul.

El 12/12 `precalcula.py` va petar amb `UnicodeEncodeError` en imprimir la fletxa
del resum de fusió a una sortida cp1252, DESPRÉS d'haver transcrit i pagat els
cinc trossos del vídeo. El text ja era a disc, però la lliçó no es va escriure.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

ARREL_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(ARREL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(ARREL_SCRIPTS))

from precalcula import _consola_segura  # noqa: E402

MISSATGE = "Fusió de frases: 2 fusions, 0 blocades pel topall de 20 s → 3 segments."


def _flux_cp1252() -> io.TextIOWrapper:
    return io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")


def test_sense_arreglar_el_flux_la_fletxa_peta():
    """Si aquesta prova deixa de fallar, el problema ja no existeix i sobra l'arreglo."""
    flux = _flux_cp1252()
    with pytest.raises(UnicodeEncodeError):
        flux.write(MISSATGE)
        flux.flush()


def test_la_fletxa_no_tomba_el_flux_arreglat():
    flux = _flux_cp1252()
    _consola_segura((flux,))
    flux.write(MISSATGE)
    flux.flush()
    assert "3 segments" in flux.buffer.getvalue().decode("utf-8", errors="replace")


def test_un_emoji_del_text_transcrit_tampoc():
    """Whisper pot tornar qualsevol cosa dins del text; imprimir-lo no pot avortar."""
    flux = _flux_cp1252()
    _consola_segura((flux,))
    flux.write("  [1/5] tros 000: 🔊 ⚠️ visca el català")
    flux.flush()
    assert flux.buffer.getvalue()


def test_un_flux_sense_reconfigure_no_peta():
    """Un objecte qualsevol a stdout (captura de pytest, per exemple) s'ha d'ignorar."""

    class FluxTonto:
        def write(self, text: str) -> int:
            return len(text)

    _consola_segura((FluxTonto(),))
