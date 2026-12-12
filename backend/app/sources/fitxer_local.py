"""Font de fitxer local: un vídeo o un àudio que ja és a la màquina.

Deixa el mitjà a `media/<id>.<ext>` i en retorna les dades que la canonada no pot
endevinar. El servidor serveix `media/` amb StaticFiles perquè respongui les peticions
per rang; per això el mitjà s'ha de copiar allà i no quedar-se on era.
"""

from __future__ import annotations

import re
import shutil
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from app.contracte import Origen
from app.pipeline.ffmpeg_eines import durada_del_mitja, te_pista_de_video
from app.services.validation import MAX_DURATION_S

ARREL_REPO = Path(__file__).resolve().parents[3]
CARPETA_MITJANS = ARREL_REPO / "media"

EXTENSIONS_ADMESES = {
    ".mp4",
    ".mkv",
    ".mov",
    ".webm",
    ".m4v",
    ".avi",
    ".mp3",
    ".m4a",
    ".wav",
    ".ogg",
    ".opus",
    ".flac",
}

# CLAUDE.md §3: els vídeos de més de 5 minuts queden fora de l'abast.
DURADA_MAXIMA_S = MAX_DURATION_S


class ErrorFont(RuntimeError):
    """El fitxer no serveix, amb el motiu ja en català."""


@dataclass(slots=True)
class MitjaPreparat:
    """El mitjà ja col·locat a `media/`, a punt per a la canonada."""

    id: str
    titol: str
    origen: Origen
    ruta_mitja: Path
    mitja_url: str
    durada: float
    nomes_audio: bool


def fes_identificador(text: str) -> str:
    """Un identificador apte per a un nom de fitxer i per a una URL.

    Sense accents ni espais: l'identificador acaba sent el nom del JSON del catàleg i
    un tros de la ruta del mitjà.
    """
    sense_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    net = re.sub(r"[^a-zA-Z0-9]+", "-", sense_accents).strip("-").lower()
    return net or "llico"


def _titol_per_defecte(ruta: Path) -> str:
    cru = re.sub(r"[_\-]+", " ", ruta.stem).strip()
    return cru[:1].upper() + cru[1:] if cru else ruta.name


def prepara_fitxer_local(
    ruta_origen: Path,
    identificador: str | None = None,
    titol: str | None = None,
    durada_maxima_s: float | None = DURADA_MAXIMA_S,
    carpeta_mitjans: Path = CARPETA_MITJANS,
) -> MitjaPreparat:
    """Valida el fitxer, el copia a `media/` i en llegeix les metadades."""
    ruta_origen = Path(ruta_origen).expanduser()
    if not ruta_origen.is_file():
        raise ErrorFont(f"No existeix el fitxer «{ruta_origen}».")
    extensio = ruta_origen.suffix.lower()
    if extensio not in EXTENSIONS_ADMESES:
        admeses = ", ".join(sorted(EXTENSIONS_ADMESES))
        raise ErrorFont(
            f"L'extensió «{extensio or 'sense extensió'}» no està admesa. "
            f"Formats acceptats: {admeses}."
        )

    durada = durada_del_mitja(ruta_origen)
    if durada <= 0:
        raise ErrorFont(f"«{ruta_origen.name}» no té durada: pot ser que estigui corrupte.")
    if durada_maxima_s is not None and durada > durada_maxima_s:
        raise ErrorFont(
            f"El vídeo supera el límit de {durada_maxima_s / 60:g} minuts. "
            "Retalla'l i puja només el fragment que vulguis treballar."
        )

    nomes_audio = not te_pista_de_video(ruta_origen)
    id_final = fes_identificador(identificador or ruta_origen.stem)

    carpeta_mitjans.mkdir(parents=True, exist_ok=True)
    desti = carpeta_mitjans / f"{id_final}{extensio}"
    ja_hi_es = (
        desti.exists()
        and desti.resolve() != ruta_origen.resolve()
        and desti.stat().st_size == ruta_origen.stat().st_size
    )
    if desti.resolve() != ruta_origen.resolve() and not ja_hi_es:
        shutil.copy2(ruta_origen, desti)

    return MitjaPreparat(
        id=id_final,
        titol=titol or _titol_per_defecte(ruta_origen),
        origen=Origen.FITXER,
        ruta_mitja=desti,
        mitja_url=f"/media/{desti.name}",
        durada=durada,
        nomes_audio=nomes_audio,
    )
