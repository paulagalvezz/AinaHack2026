import json
import re
import subprocess
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from openai import APIConnectionError, APITimeoutError
from silero_vad_lite import SileroVAD

from cliente import get_client

# L'arrel del repositori, no backend/: els vídeos i la base de dades són a
# <repo>/data/. parents[2] = scripts -> backend -> arrel.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 16000
FRAME_MOSTRES = 512
FRAME = FRAME_MOSTRES / SR

# Textos que Whisper se inventa sobre música o ruido
SOROLL_EXACTE = {"música", "musica", "aplaudiments", "riures"}
SOROLL_CONTE = ["subtítols", "subtitols", "subtítulos", "amara.org", "gràcies per veure", "gràcies per mirar"]

FORCA_PUNTUACIO = {".": 3, "?": 3, "!": 3, ";": 2, ":": 2, ",": 1}

_RE_DURADA = re.compile(r"Duration: (\d+):(\d+):([\d.]+)")
_RE_NO_LLETRA = re.compile(r"\W")
_RE_PUNT_FINAL = re.compile(r"[,;:.!?…]$")
_RE_PUNTS = re.compile(r"\.+$")


def _ffmpeg(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([FFMPEG, "-hide_banner", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _resol_video(video: str | Path) -> Path:
    video = Path(video)
    if not video.exists():
        video = DATA_DIR / video
    if not video.exists():
        raise FileNotFoundError(video)
    return video


def extreu_audio(video: Path, wav: Path) -> Path:
    r = _ffmpeg("-y", "-i", str(video), "-vn", "-ac", "1", "-ar", str(SR), str(wav))
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg no ha podido extraer el audio:\n{r.stderr[-500:]}")
    return wav


def durada(fitxer: Path) -> float:
    m = _RE_DURADA.search(_ffmpeg("-i", str(fitxer)).stderr)
    if not m:
        raise RuntimeError(f"No se ha podido leer la duración de {fitxer}")
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def llegeix_wav(wav: Path) -> np.ndarray:
    with wave.open(str(wav), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def prob_veu(mostres: np.ndarray) -> np.ndarray:
    vad = SileroVAD(SR)
    n = FRAME_MOSTRES
    return np.fromiter((vad.process(mostres[i:i + n]) for i in range(0, len(mostres) - n + 1, n)),
                       dtype=np.float32)


def trams_veu(probs: np.ndarray, llindar: float = 0.5, min_pausa: float = 0.25,
              min_tram: float = 0.25) -> list[tuple[float, float]]:
    veu = np.concatenate(([False], probs >= llindar, [False]))
    canvis = np.flatnonzero(np.diff(veu.astype(np.int8)))
    trams = (canvis.reshape(-1, 2) * FRAME).tolist()

    units = []
    for ini, fi in trams:
        if units and ini - units[-1][1] < min_pausa:
            units[-1][1] = fi
        else:
            units.append([ini, fi])
    return [(ini, fi) for ini, fi in units if fi - ini >= min_tram]


def retalla(audio: Path, inici: float, fi: float, sortida: Path) -> Path:
    r = _ffmpeg("-y", "-ss", f"{inici:.3f}", "-to", f"{fi:.3f}", "-i", str(audio),
                "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "libopus", "-b:a", "32k", str(sortida))
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg no ha podido recortar {inici}-{fi}:\n{r.stderr[-300:]}")
    return sortida


def construeix_finestres(
    trams: list[tuple[float, float]],
    probs: np.ndarray,
    min_len: float = 4.0,
    objectiu: float = 8.0,
    max_len: float = 12.0,
    pausa_llarga: float = 1.0,
    min_veu: float = 0.5,
    marge: float = 0.15,
) -> list[tuple[float, float]]:
    # Las pausas sin voz (silencio o música) no se incluyen nunca dentro de una ventana larga
    finestres = []
    for ini, fi in trams:
        if finestres:
            w_ini, w_fi = finestres[-1]
            pausa = ini - w_fi
            if pausa < pausa_llarga and fi - w_ini <= max_len and not (w_fi - w_ini >= objectiu and pausa >= 0.3):
                finestres[-1] = (w_ini, fi)
                continue
        finestres.append((ini, fi))

    partides = []
    for ini, fi in finestres:
        while fi - ini > max_len:
            # Habla continua sin pausas: cortar donde la voz es menos probable
            a, b = int((ini + min_len) / FRAME), int((ini + max_len) / FRAME)
            tall = (a + int(np.argmin(probs[a:b]))) * FRAME
            partides.append((ini, tall))
            ini = tall
        partides.append((ini, fi))

    partides = [(ini, fi) for ini, fi in partides if fi - ini >= min_veu]
    durada_total = len(probs) * FRAME
    # Margen sin invadir la ventana vecina (si no, una palabra del borde se transcribiría dos veces)
    vores = [0.0] + [(a[1] + b[0]) / 2 for a, b in zip(partides, partides[1:])] + [durada_total]
    return [(round(max(vores[i], ini - marge), 2), round(min(vores[i + 1], fi + marge), 2))
            for i, (ini, fi) in enumerate(partides)]


def neteja_text(text: str) -> str:
    # Las ventanas suelen empezar y acabar a media frase
    text = _RE_PUNTS.sub("", text.strip()).rstrip()
    return text[:1].lower() + text[1:]


def es_soroll(text: str) -> bool:
    t = text.lower().strip(" .,!?¡¿♪…-")
    return not t or "♪" in text or t in SOROLL_EXACTE or any(p in t for p in SOROLL_CONTE)


def temps_paraules(text: str, inici: float, fi: float) -> list[dict]:
    tokens = text.split()
    if not tokens:
        return []
    pesos = [len(_RE_NO_LLETRA.sub("", t)) + 1 + (2 if _RE_PUNT_FINAL.search(t) else 0) for t in tokens]
    escala, t, paraules = (fi - inici) / sum(pesos), inici, []
    for tok, pes in zip(tokens, pesos):
        d = pes * escala
        paraules.append({"w": tok, "start": round(t, 2), "end": round(t + d, 2)})
        t += d
    return paraules


def _punt_de_tall(words: list[dict], min_part: int) -> int:
    n = len(words)
    candidats = range(min_part, n - min_part + 1) or range(n // 2, n // 2 + 1)
    return max(candidats, key=lambda k: (FORCA_PUNTUACIO.get(words[k - 1]["w"][-1], 0), -abs(k - n / 2)))


def _divideix(words: list[dict], max_paraules: int, min_part: int) -> list[list[dict]]:
    if len(words) <= max_paraules:
        return [words]
    k = _punt_de_tall(words, min_part)
    return _divideix(words[:k], max_paraules, min_part) + _divideix(words[k:], max_paraules, min_part)


def divideix_segments(transcripcio: dict, max_paraules: int = 8, min_part: int = 3) -> dict:
    segments = []
    for seg in transcripcio["segments"]:
        if len(seg["words"]) <= max_paraules:
            segments.append({**seg, "id": len(segments)})
            continue
        parts = _divideix(seg["words"], max_paraules, min_part)
        for i, words in enumerate(parts):
            segments.append({
                "id": len(segments),
                "start": seg["start"] if i == 0 else words[0]["start"],
                "end": seg["end"] if i == len(parts) - 1 else words[-1]["end"],
                "text": neteja_text(" ".join(w["w"] for w in words)),
                "words": words,
            })
    return {**transcripcio, "segments": segments}


def transcriu_audio(audio: Path) -> str:
    # No usar response_format="verbose_json": ahora mismo devuelve el texto vacío
    with open(audio, "rb") as f:
        r = get_client().audio.transcriptions.create(model="whisper-large-v3-ca", file=f, language="ca")
    return r.text.strip()


def transcriu_video(video: str | Path, titol: str | None = None, max_paralel: int = 4) -> dict:
    video = _resol_video(video)
    get_client()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        wav = extreu_audio(video, tmp / "audio.wav")
        mostres = llegeix_wav(wav)
        total = len(mostres) / SR
        probs = prob_veu(mostres)
        del mostres
        finestres = construeix_finestres(trams_veu(probs), probs)
        trossos = [tmp / f"{i:04d}.ogg" for i in range(len(finestres))]

        def una(i: int) -> str | None:
            try:
                return transcriu_audio(retalla(wav, *finestres[i], trossos[i]))
            except (APIConnectionError, APITimeoutError):
                return None

        with ThreadPoolExecutor(max_workers=max_paralel) as pool:
            textos = list(pool.map(una, range(len(finestres))))

        fallides = [i for i, t in enumerate(textos) if t is None]
        if fallides:
            print(f"{len(fallides)} ventanas fallaron por conexión; reintentando una a una…")
        for i in fallides:
            textos[i] = transcriu_audio(trossos[i])

    segments = []
    for (ini, fi), text in zip(finestres, textos):
        if text and not es_soroll(text):
            text = neteja_text(text)
            segments.append({"id": len(segments), "start": ini, "end": fi, "text": text,
                             "words": temps_paraules(text, ini, fi)})

    return {"video_id": video.stem, "titol": titol or video.stem, "durada": round(total, 2), "segments": segments}


def transcriu_video_sencer(video: str | Path, titol: str | None = None) -> dict:
    # Sin marcas de tiempo: un solo segmento con todo el texto. Máximo 10 min de audio.
    video = _resol_video(video)
    total = durada(video)
    if total > 600:
        raise ValueError(f"El audio dura {total / 60:.1f} min; Whisper solo acepta hasta 10 min")

    with tempfile.TemporaryDirectory() as tmp:
        text = transcriu_audio(retalla(video, 0, total, Path(tmp) / "audio.ogg"))

    return {"video_id": video.stem, "titol": titol or video.stem, "durada": round(total, 2),
            "segments": [{"id": 0, "start": 0.0, "end": round(total, 2), "text": text, "words": []}]}


def desa(transcripcio: dict, sortida: str | Path) -> Path:
    sortida = Path(sortida)
    sortida.write_text(json.dumps(transcripcio, ensure_ascii=False, indent=2), encoding="utf-8")
    return sortida
