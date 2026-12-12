"""File upload — Bloc B (B-12, the mandatory fallback).

YouTube downloading breaks: signatures change, IPs get rate-limited, and the
one time it matters you are on hackathon wifi with the jury watching. This is
the way out. `uploader.ingest()` is the second implementation of the same
source contract as `downloader.download()`: same VideoInfo, same error type,
same cache folder, same guarantees about the file it leaves behind.

The rest of the pipeline must not be able to tell which one produced a file.

Library use:
    from uploader import ingest, UploadError
    result = ingest("C:/Users/me/Downloads/video.mkv")
    print(result.path, result.from_cache)

Command line:
    python uploader.py video.mkv
    python uploader.py video.mkv --probe-only
    python uploader.py video.mkv --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from math import ceil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Every rule, limit and shared type comes from the one gate. Nothing about
# an upload may disagree with the same rule applied to a pasted link.
from ..services import normalise
from ..services.validation import (
    DATA_DIR,
    MAX_DURATION_S,
    MAX_DIM,
    MAX_UPLOAD_BYTES,
    SUPPORTED_EXT,
    SourceError,
    VideoInfo,
    check_duration,
    check_file_basics,
    check_has_audio,
    fmt_duration,
)

_fmt_duration = fmt_duration   # kept under the old name for existing callers

_HASH_CHUNK = 1024 * 1024


class UploadError(SourceError):
    """A rejected upload.

    A sibling of DownloadError, not a parent or a child: the API layer catches
    SourceError to treat both origins alike, and either subclass to tell them
    apart.
    """


@dataclass(frozen=True)
class IngestResult:
    info: VideoInfo
    path: Path
    from_cache: bool
    transcoded: bool        # False when we only copied or remuxed
    has_video: bool


# --------------------------------------------------------------------------
# probe
# --------------------------------------------------------------------------

def probe_file(path: str | Path) -> tuple[VideoInfo, dict[str, Any]]:
    """Read a local media file. Returns (info, raw ffprobe streams/format).

    Raises UploadError for anything that stops the file being usable, with the
    checks ordered cheapest first so a bad upload fails in milliseconds.
    """
    src = check_file_basics(path, error=UploadError)

    data = normalise.ffprobe(src, error=UploadError)

    streams = data.get("streams") or []
    check_has_audio({s.get("codec_type") for s in streams}, error=UploadError)

    duration = float(data.get("format", {}).get("duration") or 0)
    if duration <= 0:
        for s in streams:
            if s.get("duration"):
                duration = float(s["duration"])
                break
    if duration <= 0:
        raise UploadError(
            "UNREADABLE",
            "No hem pogut saber quant dura el fitxer. Pot estar incomplet.",
        )

    info = VideoInfo(
        video_id="",                       # filled in by ingest, from the hash
        title=src.stem,
        duration=ceil(duration),
        uploader="fitxer pujat",
        webpage_url="",
        is_live=False,
    )
    return info, data


# --------------------------------------------------------------------------
# identity
# --------------------------------------------------------------------------

def file_id(path: str | Path) -> str:
    """A stable id for an uploaded file: the hash of its contents.

    Content-addressed, so the same file uploaded twice is one cache entry even
    if it was renamed -- the upload side of B-16. The `up_` prefix keeps these
    apart from YouTube's 11-character ids at a glance.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(_HASH_CHUNK):
            digest.update(chunk)
    return f"up_{digest.hexdigest()[:11]}"


# --------------------------------------------------------------------------
# normalisation
# --------------------------------------------------------------------------
# ingest
# --------------------------------------------------------------------------

def ingest(
    path: str | Path,
    *,
    dest_dir: Path = DATA_DIR,
    max_duration: int = MAX_DURATION_S,
    force: bool = False,
    verbose: bool = False,
) -> IngestResult:
    """Take a local file into the pipeline, normalised and cached.

    Leaves behind exactly what `downloader.download` leaves behind: a playable
    file in `dest_dir` plus its `.json` sidecar.
    """
    src = Path(path).expanduser()
    dest_dir.mkdir(parents=True, exist_ok=True)

    info, data = probe_file(src)

    # B-13: the same five minutes a pasted link gets, from the same function.
    # An upload is not a way round the limit, it is a way round a broken
    # download.
    check_duration(info.duration, max_duration=max_duration, error=UploadError,
                   subject="El fitxer", advice="Talla'n un fragment i torna-ho a provar.")

    vid = file_id(src)
    info = VideoInfo(
        video_id=vid,
        title=info.title,
        duration=info.duration,
        uploader=info.uploader,
        webpage_url=info.webpage_url,
        is_live=False,
    )

    _, has_video, _ = normalise.plan(data)
    dst = dest_dir / f"{vid}{normalise.output_suffix(data)}"

    if not force and dst.exists() and dst.stat().st_size > 0:
        return IngestResult(info=info, path=dst, from_cache=True,
                            transcoded=False, has_video=has_video)

    transcoded = normalise.apply(src, dst, data, verbose=verbose,
                                 error=UploadError)

    (dest_dir / f"{vid}.json").write_text(
        json.dumps({**info.as_dict(), "file": dst.name,
                    "source": "upload", "original_name": src.name},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return IngestResult(info=info, path=dst, from_cache=False,
                        transcoded=transcoded, has_video=has_video)


def ingest_bytes(
    data: bytes,
    filename: str,
    *,
    dest_dir: Path = DATA_DIR,
    **kwargs: Any,
) -> IngestResult:
    """Same as `ingest`, for bytes arriving over HTTP.

    This is what a FastAPI endpoint calls with an UploadFile. The bytes go to
    a temporary file first because ffprobe needs something seekable on disk.
    """
    import tempfile

    suffix = Path(filename).suffix or ".bin"
    tmp = Path(tempfile.gettempdir()) / f"ainahack_upload_{hashlib.sha256(data[:4096]).hexdigest()[:8]}{suffix}"
    try:
        tmp.write_bytes(data)
        result = ingest(tmp, dest_dir=dest_dir, **kwargs)
    finally:
        tmp.unlink(missing_ok=True)

    # Keep the name the user uploaded, not the temporary one.
    better = VideoInfo(
        video_id=result.info.video_id,
        title=Path(filename).stem,
        duration=result.info.duration,
        uploader=result.info.uploader,
        webpage_url=result.info.webpage_url,
        is_live=False,
    )
    sidecar = dest_dir / f"{better.video_id}.json"
    if sidecar.exists():
        raw = json.loads(sidecar.read_text(encoding="utf-8"))
        raw.update({"title": better.title, "original_name": filename})
        sidecar.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

    return IngestResult(info=better, path=result.path, from_cache=result.from_cache,
                        transcoded=result.transcoded, has_video=result.has_video)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Take a local media file into the Bloc B pipeline."
    )
    parser.add_argument("file", help="path to the media file")
    parser.add_argument("--dest", type=Path, default=DATA_DIR)
    parser.add_argument("--max-duration", type=int, default=MAX_DURATION_S,
                        help=f"limit in seconds, 0 to disable (default: {MAX_DURATION_S})")
    parser.add_argument("--force", action="store_true", help="re-process even if cached")
    parser.add_argument("--probe-only", action="store_true", help="inspect, write nothing")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.probe_only:
            info, data = probe_file(args.file)
            action, has_video, _ = normalise.plan(data)
            if args.json:
                print(json.dumps({**info.as_dict(), "action": action,
                                  "has_video": has_video}, ensure_ascii=False, indent=2))
            else:
                print(f"{info.title}")
                print(f"  durada    {_fmt_duration(info.duration)}")
                print(f"  pistes    {'vídeo + àudio' if has_video else 'només àudio'}")
                print(f"  cal       {action}")
                over = args.max_duration and info.duration > args.max_duration
                print(f"  límit     {'SUPERAT' if over else 'correcte'}")
            return 0

        result = ingest(args.file, dest_dir=args.dest, max_duration=args.max_duration,
                        force=args.force, verbose=args.verbose)
        if args.json:
            print(json.dumps({**result.info.as_dict(), "path": str(result.path),
                              "from_cache": result.from_cache,
                              "transcoded": result.transcoded,
                              "has_video": result.has_video},
                             ensure_ascii=False, indent=2))
        else:
            tag = "ja el teníem" if result.from_cache else (
                "convertit" if result.transcoded else "afegit")
            mb = result.path.stat().st_size / 1_048_576
            print(f"{result.info.title}")
            print(f"  {tag}: {result.path}  ({mb:.1f} MB, {_fmt_duration(result.info.duration)})")
        return 0

    except SourceError as err:
        if args.json:
            print(json.dumps(err.as_dict(), ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(f"Error [{err.code}]: {err.message}", file=sys.stderr)
            if args.verbose and err.detail:
                print(f"  detall: {err.detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
