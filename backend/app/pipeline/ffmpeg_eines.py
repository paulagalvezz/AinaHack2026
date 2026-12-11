"""Embolcall prim de `ffmpeg` i `ffprobe`.

Aquí no hi ha cap decisió de producte: només executar els processos i llegir-ne la
sortida. La lògica dels talls viu a `talls.py`.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

# L'ASR no guanya res per sobre de 16 kHz i els fitxers pugen molt més de pressa.
FREQUENCIA_AUDIO_HZ = 16_000
CANALS_AUDIO = 1

_RATLLA_SILENCI_INICI = re.compile(r"silence_start:\s*(-?[\d.]+)")
_RATLLA_SILENCI_FI = re.compile(r"silence_end:\s*(-?[\d.]+)")

# A una finestra nova ffmpeg és a la PATH; si no hi fos, el WinGet de la màquina el
# deixa aquí. Mirem els dos llocs abans de rendir-nos.
_RESERVA_WINGET = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links"


class ErrorFfmpeg(RuntimeError):
    """Qualsevol fallada en executar ffmpeg o ffprobe, ja en català."""


def _executable(nom: str) -> str:
    trobat = shutil.which(nom)
    if trobat:
        return trobat
    for sufix in (".exe", ""):
        candidat = _RESERVA_WINGET / f"{nom}{sufix}"
        if candidat.is_file():
            return str(candidat)
    raise ErrorFfmpeg(
        f"No s'ha trobat «{nom}». Instal·la ffmpeg o afegeix-lo a la PATH "
        f"(a Windows acostuma a ser a {_RESERVA_WINGET})."
    )


def _executa(ordre: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        resultat = subprocess.run(
            ordre,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as error:  # pragma: no cover - depèn de la màquina
        raise ErrorFfmpeg(f"No s'ha pogut executar «{ordre[0]}»: {error}") from error
    if resultat.returncode != 0:
        cua = (resultat.stderr or "").strip().splitlines()[-6:]
        raise ErrorFfmpeg(
            f"«{Path(ordre[0]).name}» ha fallat (codi {resultat.returncode}):\n"
            + "\n".join(cua)
        )
    return resultat


def durada_del_mitja(ruta: Path) -> float:
    """Durada en segons segons ffprobe."""
    resultat = _executa(
        [
            _executable("ffprobe"),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(ruta),
        ]
    )
    text = resultat.stdout.strip()
    try:
        return float(text)
    except ValueError as error:
        raise ErrorFfmpeg(f"ffprobe no ha sabut dir la durada de «{ruta.name}».") from error


def te_pista_de_video(ruta: Path) -> bool:
    """Cert si el fitxer porta imatge. Un MP3 o un M4A només són àudio."""
    resultat = _executa(
        [
            _executable("ffprobe"),
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_type",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(ruta),
        ]
    )
    return "video" in resultat.stdout


def extreu_audio(ruta_entrada: Path, ruta_sortida: Path) -> Path:
    """Treu l'àudio del mitjà en WAV mono 16 kHz, que és el que vol l'ASR."""
    ruta_sortida.parent.mkdir(parents=True, exist_ok=True)
    _executa(
        [
            _executable("ffmpeg"),
            "-y",
            "-v",
            "error",
            "-i",
            str(ruta_entrada),
            "-vn",
            "-ac",
            str(CANALS_AUDIO),
            "-ar",
            str(FREQUENCIA_AUDIO_HZ),
            "-c:a",
            "pcm_s16le",
            str(ruta_sortida),
        ]
    )
    return ruta_sortida


def detecta_silencis(
    ruta_audio: Path, soroll_db: float, durada_minima_s: float
) -> list[tuple[float, float]]:
    """Retorna els intervals de silenci `(inici, fi)` que troba `silencedetect`.

    El filtre escriu els resultats a stderr, no a stdout, i l'últim silenci pot
    quedar-se sense `silence_end` si el fitxer s'acaba en silenci: aleshores el
    tanquem nosaltres amb la durada total.
    """
    resultat = _executa(
        [
            _executable("ffmpeg"),
            "-v",
            "info",
            "-i",
            str(ruta_audio),
            "-af",
            f"silencedetect=noise={soroll_db}dB:d={durada_minima_s}",
            "-f",
            "null",
            "-",
        ]
    )
    durada = durada_del_mitja(ruta_audio)

    silencis: list[tuple[float, float]] = []
    inici_obert: float | None = None
    for ratlla in (resultat.stderr or "").splitlines():
        comenca = _RATLLA_SILENCI_INICI.search(ratlla)
        if comenca:
            inici_obert = max(0.0, float(comenca.group(1)))
            continue
        acaba = _RATLLA_SILENCI_FI.search(ratlla)
        if acaba and inici_obert is not None:
            silencis.append((inici_obert, min(durada, float(acaba.group(1)))))
            inici_obert = None
    if inici_obert is not None:
        silencis.append((inici_obert, durada))
    return [(inici, fi) for inici, fi in silencis if fi > inici]


def retalla_audio(ruta_audio: Path, inici: float, fi: float, ruta_sortida: Path) -> Path:
    """Exporta `[inici, fi)` de l'àudio a un fitxer propi.

    `-ss` abans de `-i` és el salt ràpid; amb WAV sense compressió el tall és exacte
    al mil·lisegon, que és el que ens cal per no desplaçar els temps.
    """
    ruta_sortida.parent.mkdir(parents=True, exist_ok=True)
    _executa(
        [
            _executable("ffmpeg"),
            "-y",
            "-v",
            "error",
            "-ss",
            f"{inici:.3f}",
            "-t",
            f"{max(0.0, fi - inici):.3f}",
            "-i",
            str(ruta_audio),
            "-ac",
            str(CANALS_AUDIO),
            "-ar",
            str(FREQUENCIA_AUDIO_HZ),
            "-c:a",
            "pcm_s16le",
            str(ruta_sortida),
        ]
    )
    return ruta_sortida
