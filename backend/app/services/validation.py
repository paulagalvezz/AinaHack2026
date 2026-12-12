"""Shared input rules for every Bloc B source — B-13.

One gate, every source. `downloader.py` and `uploader.py` both come through
here, so a rule cannot drift between "pasted a URL" and "uploaded a file":
there is a single five-minute limit, a single error type, and one place to
change the wording the user reads.

It also holds the small contract both sources produce (`VideoInfo`) and the
folder they write to, which is why neither module has to import the other.

    from validation import SourceError, VideoInfo, check_duration

Rules live here. *How* to fetch the media stays in each source module.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from functools import cache
from math import ceil
from pathlib import Path
from typing import Any, Iterable


# --------------------------------------------------------------------------
# limits  ·  the single place to change them
# --------------------------------------------------------------------------

MAX_DURATION_S = 5 * 60               # B-13: say it in the form, not as an error after
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
# The longest side, not the height: a 1080x1920 vertical TikTok is not "720p"
# by any sensible reading, and capping height alone lets it through whole.
MAX_DIM = 1280

# backend/app/services/validation.py -> repo root -> data/videos, the one
# place every source writes to, tracked as a folder and ignored as content.
DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "videos"

# Containers ffmpeg will open. The extension is a first filter only; what
# decides is whether ffprobe can actually read the file.
SUPPORTED_EXT = frozenset({
    ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".flv", ".wmv", ".mpg", ".mpeg",
    ".mp3", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".flac",
})


# --------------------------------------------------------------------------
# the contract both sources produce
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class VideoInfo:
    """What we know about a piece of media, whatever it came from."""

    video_id: str
    title: str
    duration: int           # seconds; 0 when unknown
    uploader: str
    webpage_url: str
    is_live: bool

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class SourceError(Exception):
    """A failure we can explain to the user.

    `code` is for the API and the logs; `message` is shown to the user and is
    written in Catalan, concrete and friendly. Catch this to handle a URL and
    an upload failing in exactly the same way.
    """

    def __init__(self, code: str, message: str, *, detail: str = "") -> None:
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message
        self.detail = detail

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "detail": self.detail}


def fmt_duration(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"


# --------------------------------------------------------------------------
# the checks
# --------------------------------------------------------------------------

def check_duration(
    duration: float,
    *,
    max_duration: int = MAX_DURATION_S,
    error: type[SourceError] = SourceError,
    subject: str = "El vídeo",
    advice: str = "Tria'n un de més curt.",
) -> None:
    """Refuse anything over the limit.

    Called before a byte is downloaded or a frame is converted: a long video
    ruins the queue and the bill, and the user should hear about it at once.
    """
    if max_duration and duration > max_duration:
        raise error(
            "TOO_LONG",
            f"{subject} dura {fmt_duration(ceil(duration))} i el límit és de "
            f"{fmt_duration(max_duration)}. {advice}",
        )


def check_not_live(is_live: bool, *, error: type[SourceError] = SourceError) -> None:
    if is_live:
        raise error(
            "LIVE",
            "Les retransmissions en directe no es poden processar. "
            "Prova amb un vídeo ja publicat.",
        )


def check_file_basics(
    path: str | Path,
    *,
    max_bytes: int = MAX_UPLOAD_BYTES,
    error: type[SourceError] = SourceError,
) -> Path:
    """Cheap checks on a local file, before anything touches ffmpeg.

    Ordered so the fastest rejection happens first; returns the resolved path.
    """
    src = Path(path).expanduser()

    if not src.exists():
        raise error("NOT_FOUND", f"No trobem el fitxer: {src.name}")
    if not src.is_file():
        raise error("NOT_FOUND", "Això no és un fitxer.")

    size = src.stat().st_size
    if size == 0:
        raise error("EMPTY", "El fitxer és buit.")
    if size > max_bytes:
        raise error(
            "TOO_BIG",
            f"El fitxer fa {size / 1_048_576:,.0f} MB i el màxim és "
            f"{max_bytes / 1_048_576:,.0f} MB.",
        )
    if src.suffix.lower() not in SUPPORTED_EXT:
        raise error(
            "UNSUPPORTED_FORMAT",
            f"No sabem obrir fitxers {src.suffix or 'sense extensió'}. "
            "Prova amb mp4, mkv, mov, webm o mp3.",
        )
    return src


def check_has_audio(
    stream_kinds: Iterable[str], *, error: type[SourceError] = SourceError
) -> None:
    """No audio means no transcription, which means no lesson.

    Nothing else about the file can make up for it, and you cannot see it by
    looking at the file size.
    """
    if "audio" not in set(stream_kinds):
        raise error(
            "NO_AUDIO",
            "El fitxer no té pista d'àudio i la necessitem per transcriure'l.",
        )


@cache
def _detector_idioma():
    # Càrrega diferida perquè el catàleg no depengui del detector de les pujades.
    from lingua import LanguageDetectorBuilder

    return LanguageDetectorBuilder.from_all_languages().with_low_accuracy_mode().build()


def _idioma_clar(text: str) -> str | None:
    valors = _detector_idioma().compute_language_confidence_values(text)
    if not valors or valors[0].value < 0.95:
        return None
    return valors[0].language.iso_code_639_1.name


def comprova_idioma(mostra: str) -> None:
    """Whisper rep language=ca. Només rebutgem evidència clara en el text obtingut."""
    mots = re.findall(r"[^\W\d_]+", mostra.casefold())
    if len(set(mots)) < 6:
        return  # Música, noms aïllats o una entrada massa breu per decidir.

    # Un sol accent introduït per Whisper pot fer que Lingua triï el català
    # amb certesa absoluta. Contrastem el vocabulari sense diacrítics i, si
    # hi ha desacord, exigim una majoria clara de frases en l'altra llengua.
    original = _idioma_clar(mostra)
    net = "".join(c for c in unicodedata.normalize("NFD", mostra) if not unicodedata.combining(c))
    codi = original
    if original in (None, "CA") and net != mostra:
        codi = _idioma_clar(net)
    if codi is None or codi == "CA":
        return
    if codi != original:
        frases = [f for f in re.split(r"[.!?\n]+", net) if len(f.split()) >= 4]
        if len(frases) < 2 or sum(_idioma_clar(f) == codi for f in frases) * 3 < 2 * len(frases):
            return
    raise SourceError(
        "WRONG_LANGUAGE",
        "Al principi del vídeo sembla que no es parla en català. "
        "Prova amb un fragment on se senti parlar en català des del començament.",
        detail=f"idioma={codi}",
    )
