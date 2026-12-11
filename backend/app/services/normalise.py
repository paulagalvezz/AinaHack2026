"""Make any media file playable in a browser — shared by every source.

A downloaded link and an uploaded file arrive in whatever shape the internet
felt like: VP9 from YouTube, HEVC from TikTok, Opus from a webm, 1080x1920
from a phone. The player does not care where it came from, but it very much
cares what codec it is, so normalisation happens once, here, for everyone.

The guarantee this module provides, for every file in data/videos:

    H.264 video · AAC audio · mp4 container · neither side over MAX_DIM
    · +faststart, so the player can start and seek before the file is whole

It takes the cheapest route that satisfies that: leave it alone, swap the
container, or re-encode. Re-encoding is the slow path and is used last.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from .validation import MAX_DIM, SourceError


def _run(cmd: list[str], timeout: int = 900,
         error: type[SourceError] = SourceError) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise error(
            "NO_FFMPEG",
            "Falta ffmpeg al sistema. Sense ffmpeg no podem processar vídeos.",
            detail=str(exc),
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise error(
            "TIMEOUT",
            "El fitxer ha trigat massa a processar-se. Prova amb un de més curt.",
            detail=str(exc),
        ) from exc


def ffprobe(path: str | Path, *,
            error: type[SourceError] = SourceError) -> dict[str, Any]:
    """Read a media file's streams and container.

    `error` is the exception class to raise, so each source reports failures
    as its own type while sharing this code.
    """
    out = _run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ], timeout=120, error=error)

    if out.returncode != 0:
        raise error(
            "UNREADABLE",
            "No hem pogut llegir el fitxer. Pot estar malmès o no ser un vídeo.",
            detail=out.stderr.strip()[:500],
        )
    try:
        return json.loads(out.stdout)
    except ValueError as exc:
        raise error("UNREADABLE", "No hem pogut llegir el fitxer.",
                    detail=str(exc)) from exc


def plan(data: dict[str, Any]) -> tuple[str, bool, bool]:
    """Decide the cheapest route to a playable file.

    Returns (action, has_video, will_transcode); action is "copy", "remux" or
    "transcode".
    """
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    container = (data.get("format", {}).get("format_name") or "").lower()
    is_mp4 = any(k in container for k in ("mp4", "m4a", "mov"))

    audio_ok = bool(audio) and audio.get("codec_name") == "aac"

    if video is None:
        # Audio only: keep it as m4a. Opens the door to the podcast source the
        # architecture diagram already shows, at no extra cost.
        ok = audio_ok and is_mp4
        return ("copy" if ok else "transcode"), False, not ok

    # H.264 only. VP9 (YouTube) will not play in Safari and HEVC (TikTok) will
    # not play in Chrome or Firefox. A video that does not play is the whole
    # product gone, so the codec is checked, never assumed from the extension.
    video_ok = video.get("codec_name") == "h264"

    # Measure both sides, not just height: a 1080x1920 TikTok is "720p" by no
    # sensible reading, and filtering on height alone lets it through whole.
    biggest = max(int(video.get("width") or 0), int(video.get("height") or 0))
    small_enough = biggest <= MAX_DIM

    if video_ok and audio_ok and small_enough:
        return ("copy" if is_mp4 else "remux"), True, False
    return "transcode", True, True


def _args(action: str, src: Path, dst: Path, has_video: bool) -> list[str]:
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]

    if action == "remux":
        # Container swap only, no re-encoding: seconds, not minutes.
        return base + ["-c", "copy", "-movflags", "+faststart", str(dst)]

    if not has_video:
        return base + ["-vn", "-c:a", "aac", "-b:a", "128k",
                       "-movflags", "+faststart", str(dst)]

    return base + [
        # Fit inside a MAX_DIM box whichever way round the video is, keeping
        # the aspect ratio, then force even dimensions, which H.264 requires.
        "-vf", (f"scale={MAX_DIM}:{MAX_DIM}:force_original_aspect_ratio=decrease,"
                "scale=trunc(iw/2)*2:trunc(ih/2)*2"),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        # faststart puts the index at the front of the file: the player can
        # start before the download finishes, and seeking works. A-4 needs it.
        "-movflags", "+faststart",
        str(dst),
    ]


def apply(src: Path, dst: Path, data: dict[str, Any], *, verbose: bool = False,
          error: type[SourceError] = SourceError) -> bool:
    """Write the normalised version of `src` to `dst`. Returns True if re-encoded.

    `src` and `dst` may be the same path; a temporary file is used in between
    because ffmpeg cannot read and write one file at once.
    """
    import shutil

    action, has_video, transcoded = plan(data)
    same = src.resolve() == dst.resolve()
    target = dst.with_name(f"{dst.stem}.tmp{dst.suffix}") if same else dst

    if verbose:
        words = {"copy": "copiant", "remux": "canviant de contenidor",
                 "transcode": "convertint (pot trigar)"}
        print(f"  {words[action]}...")

    if action == "copy":
        if not same:
            shutil.copy2(src, target)
    else:
        out = _run(_args(action, src, target, has_video), error=error)
        if out.returncode != 0 or not target.exists() or target.stat().st_size == 0:
            target.unlink(missing_ok=True)
            raise error(
                "CONVERT_FAILED",
                "No hem pogut convertir el fitxer a un format reproduïble.",
                detail=(out.stderr or "").strip()[:500],
            )

    if same and target != dst and target.exists():
        target.replace(dst)
    return transcoded


def output_suffix(data: dict[str, Any]) -> str:
    """".mp4" for anything with pictures, ".m4a" for audio only."""
    _, has_video, _ = plan(data)
    return ".mp4" if has_video else ".m4a"
