"""Canonada `font → Lliçó`: ffmpeg, tall per silencis, transcripció i muntatge.

L'ordre real és sempre el mateix:

    mitjà → àudio mono 16 kHz → silencis → trossos → Whisper → Segment[] → Lliçó

Els temps dels `Segment` surten del tall, mai del model (CLAUDE.md §4, decisió 1).
"""

from __future__ import annotations

from app.pipeline.ffmpeg_eines import (
    ErrorFfmpeg,
    detecta_silencis,
    durada_del_mitja,
    extreu_audio,
    retalla_audio,
    te_pista_de_video,
)
from app.pipeline.fusio import (
    CONNECTORS_INICIALS,
    DURADA_MAXIMA_FUSIO_S,
    fusiona_segments,
)
from app.pipeline.muntatge import munta_llico
from app.pipeline.talls import (
    DURADA_MAXIMA_TROS_S,
    DURADA_MINIMA_SILENCI_S,
    DURADA_MINIMA_TROS_S,
    SOROLL_SILENCI_DB,
    Tros,
    calcula_trossos,
)
from app.pipeline.transcripcio import (
    ClauApiAbsent,
    ErrorTranscripcio,
    transcriu_trossos,
)

__all__ = [
    "CONNECTORS_INICIALS",
    "DURADA_MAXIMA_FUSIO_S",
    "DURADA_MAXIMA_TROS_S",
    "DURADA_MINIMA_SILENCI_S",
    "DURADA_MINIMA_TROS_S",
    "SOROLL_SILENCI_DB",
    "ClauApiAbsent",
    "ErrorFfmpeg",
    "ErrorTranscripcio",
    "Tros",
    "calcula_trossos",
    "detecta_silencis",
    "durada_del_mitja",
    "extreu_audio",
    "fusiona_segments",
    "munta_llico",
    "retalla_audio",
    "te_pista_de_video",
    "transcriu_trossos",
]
