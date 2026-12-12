"""Video download from a link — Bloc B (B-11 / B-12 / B-13 / B-16).

Supports YouTube, Instagram and TikTok. They are all the same job: yt-dlp
knows how to reach them, so what changes per platform is the shape of the URL,
the id we file it under, and the wording when it goes wrong.

Design notes, from the MVP scoping doc:

  * B-13: every rule lives in `validation.py` and applies to pasted links and
    uploaded files alike. The duration limit is checked by probing metadata
    BEFORE any bytes are downloaded.
  * B-12: downloading from someone else's site is fragile by nature. Every
    failure maps to a typed code plus a user-facing Catalan message, so the
    API layer can point the user at the upload fallback instead of showing a
    stack trace. Instagram in particular fails often -- see PLATFORMS below.
  * B-16: the cache is permanent and keyed by platform id, so a video anyone
    has already brought is returned instantly and for free.

Library use:
    from downloader import download, probe, DownloadError
    result = download("https://www.tiktok.com/@algu/video/123...")

Command line:
    python downloader.py "<url>"
    python downloader.py "<url>" --probe-only
    python downloader.py "<url>" --json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..services import normalise
from ..services.validation import (
    DATA_DIR,
    MAX_DURATION_S,
    SourceError,
    VideoInfo,
    check_duration,
    check_has_audio,
    check_not_live,
    fmt_duration,
)

try:
    from yt_dlp import YoutubeDL
except ImportError:  # pragma: no cover - environment guard
    # Importar aquest mòdul no pot tombar el procés: si el router l'importa en
    # un entorn sense yt-dlp, l'API sencera cau en lloc de donar un error. La
    # falta es converteix en DownloadError al punt d'ús, via _exigeix_ytdlp().
    YoutubeDL = None

# Kept importable under the old names so callers and tests do not have to care
# that the contract moved into validation.py.
_fmt_duration = fmt_duration


class DownloadError(SourceError):
    """A link we could not turn into a usable video."""


def _exigeix_ytdlp() -> None:
    """Falla en català si yt-dlp no hi és, en comptes de petar a l'import."""
    if YoutubeDL is None:
        raise DownloadError(
            "NO_DISPONIBLE",
            "La descàrrega des d'un enllaç no està disponible en aquest servidor. "
            "Puja el fitxer de vídeo o tria un vídeo del catàleg.",
            detail="yt-dlp no està instal·lat: pip install -r backend/requirements.txt",
        )


def _opcions_sessio() -> dict[str, Any]:
    if fitxer := os.getenv("YTDLP_COOKIES"):
        return {"cookiefile": fitxer}
    if navegador := os.getenv("YTDLP_NAVEGADOR"):
        return {"cookiesfrombrowser": (navegador,)}
    return {}


# --------------------------------------------------------------------------
# platforms
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Platform:
    key: str
    label: str              # what we call it when talking to the user
    prefix: str             # namespace for the cache id; YouTube keeps none
    patterns: tuple[re.Pattern[str], ...]
    note: str = ""          # what tends to go wrong here


# How reliable each one is, honestly:
#   youtube    - usually fine, occasional 403 when rate-limited
#   tiktok     - usually fine; short vm./vt. links need a network round trip
#   instagram  - often needs a logged-in session. Public reels sometimes work,
#                most other posts do not. The upload fallback matters most here.
PLATFORMS: tuple[Platform, ...] = (
    Platform(
        key="youtube", label="YouTube", prefix="",
        patterns=tuple(re.compile(p) for p in (
            r"(?:youtube\.com|youtube-nocookie\.com)/watch\?(?:[^#]*&)?v=(?P<id>[A-Za-z0-9_-]{11})",
            r"youtu\.be/(?P<id>[A-Za-z0-9_-]{11})",
            r"(?:youtube\.com|youtube-nocookie\.com)/(?:shorts|embed|live|v)/(?P<id>[A-Za-z0-9_-]{11})",
        )),
    ),
    Platform(
        key="tiktok", label="TikTok", prefix="tt_",
        patterns=tuple(re.compile(p) for p in (
            r"tiktok\.com/@[^/]+/video/(?P<id>\d{6,})",
            r"tiktok\.com/@[^/]+/photo/(?P<id>\d{6,})",
        )),
        # vm.tiktok.com / vt.tiktok.com / tiktok.com/t/ are redirects: the id
        # is only known after following them, so those fall through to probe().
        note="els enllaços curts (vm./vt.) necessiten una consulta a la xarxa",
    ),
    Platform(
        key="instagram", label="Instagram", prefix="ig_",
        patterns=tuple(re.compile(p) for p in (
            r"instagram\.com/(?:p|reel|reels|tv)/(?P<id>[A-Za-z0-9_-]{5,})",
        )),
        note="molts posts requereixen sessió iniciada; els reels públics solen anar",
    ),
)

_BY_KEY = {p.key: p for p in PLATFORMS}

# Which site a URL belongs to, by hostname. Used for the error wording and the
# id namespace even when the id itself cannot be read locally.
_HOSTS: tuple[tuple[str, str], ...] = (
    ("youtube.com", "youtube"), ("youtu.be", "youtube"), ("youtube-nocookie.com", "youtube"),
    ("tiktok.com", "tiktok"),
    ("instagram.com", "instagram"), ("instagr.am", "instagram"),
)


def detect_platform(url: str) -> Platform | None:
    """Which supported site this link points at, by hostname."""
    low = url.lower()
    for host, key in _HOSTS:
        if host in low:
            return _BY_KEY[key]
    return None


def platform_label(url: str) -> str:
    plat = detect_platform(url)
    return plat.label if plat else "el lloc web"


def _namespaced(platform: Platform | None, raw_id: str) -> str:
    """File ids under a per-site namespace.

    YouTube keeps its bare 11-character id so videos cached before the other
    platforms existed stay findable. Everything else is prefixed, which also
    makes it obvious at a glance where a file in data/videos came from.
    """
    if not raw_id:
        return ""
    prefix = platform.prefix if platform else ""
    return f"{prefix}{raw_id}" if prefix and not raw_id.startswith(prefix) else raw_id


def extract_video_id(url: str) -> str | None:
    """Read the id straight out of a URL, without the network.

    Returns None when the link's shape does not carry one -- a TikTok short
    link, a playlist, an unsupported site -- and the caller falls back to
    `probe`, which lets yt-dlp's full extractor decide.
    """
    for plat in PLATFORMS:
        for pattern in plat.patterns:
            match = pattern.search(url)
            if match:
                return _namespaced(plat, match.group("id"))
    return None


# --------------------------------------------------------------------------
# error mapping
# --------------------------------------------------------------------------

# Ordered: the first substring found in the yt-dlp message wins. `{site}` is
# filled in with the platform's name so the user is told who refused them.
_ERROR_PATTERNS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (
        ("login required", "requested content is not available", "rate-limit reached",
         "use --cookies", "cookies", "you need to log in", "empty media response"),
        "NEEDS_LOGIN",
        "{site} demana iniciar sessió per veure aquest contingut. "
        "Puja el fitxer directament i continuem igual.",
    ),
    (
        # TikTok photo carousels and some Instagram posts resolve fine but
        # carry no video stream. That is not a failure to reach the site.
        ("no video formats found", "no video could be found", "there's no video"),
        "NO_MEDIA",
        "Aquest enllaç no té cap vídeo que puguem baixar; pot ser una foto o un carrusel. "
        "Prova amb un altre o puja el fitxer directament.",
    ),
    (
        ("is not a valid url", "unsupported url", "unable to extract"),
        "UNSUPPORTED_URL",
        "Aquest enllaç no el sabem obrir. De moment acceptem YouTube, Instagram i TikTok, "
        "o puja el fitxer directament.",
    ),
    (
        ("private video", "members-only", "sign in to confirm your age", "age-restricted",
         "this post is private", "private account"),
        "RESTRICTED",
        "Aquest contingut és privat o té restriccions. Prova amb un altre o puja el fitxer.",
    ),
    (
        ("video unavailable", "has been removed", "does not exist", "no longer available",
         "post not found", "content isn't available"),
        "UNAVAILABLE",
        "El contingut ja no està disponible a {site}.",
    ),
    (
        ("sign in to confirm you're not a bot", "confirm you're not a bot", "http error 429",
         "too many requests", "blocked", "http error 403", "forbidden",
         "unable to download video data"),
        "BLOCKED",
        "{site} ha bloquejat la baixada en aquest moment. "
        "Puja el fitxer directament i continuem igual.",
    ),
    (
        ("urlopen error", "timed out", "connection", "network is unreachable",
         "temporary failure in name resolution", "getaddrinfo", "transporterror",
         "winerror", "unable to download webpage", "remote end closed", "ssl", "proxy"),
        "NETWORK",
        "No hi ha hagut manera de connectar amb {site}. Revisa la connexió i torna-ho a provar.",
    ),
)


def _classify(exc: Exception, site: str = "el lloc web") -> DownloadError:
    """Turn any yt-dlp explosion into a typed, explainable error."""
    raw = str(exc)
    low = raw.lower()
    for needles, code, message in _ERROR_PATTERNS:
        if any(n in low for n in needles):
            return DownloadError(code, message.format(site=site), detail=raw)
    return DownloadError(
        "UNKNOWN",
        "No s'ha pogut processar aquest enllaç. Pots pujar el fitxer directament.",
        detail=raw,
    )


class _SilentLogger:
    """Swallow yt-dlp's own console output.

    `quiet=True` suppresses progress but still lets ERROR lines reach stderr,
    which would print a raw stack-trace-ish message next to our own Catalan
    one. We raise and format errors ourselves, so we take the writer over.
    """

    def debug(self, msg: str) -> None: ...
    def info(self, msg: str) -> None: ...
    def warning(self, msg: str) -> None: ...
    def error(self, msg: str) -> None: ...


# --------------------------------------------------------------------------
# formats
# --------------------------------------------------------------------------

# Ask for H.264 (avc1) explicitly, not just "ext=mp4": YouTube serves VP9 and
# TikTok serves HEVC inside mp4 containers, and neither plays everywhere.
#
# The size filter is on WIDTH, not height. A vertical 1080x1920 TikTok has a
# height of 1920, so "height<=720" matched none of its renditions and yt-dlp
# fell through to "best available" -- which is how a 1080x1920 HEVC file ended
# up in the cache. Width is the stable short side for portrait video.
#
# This is a preference, not a guarantee. Whatever arrives goes through
# `normalise` afterwards, which is what actually enforces the contract.
FORMAT = (
    "bv*[width<=1280][vcodec^=avc1]+ba[acodec^=mp4a]/"
    "b[width<=1280][vcodec^=avc1]/"
    "bv*[width<=1280][ext=mp4]+ba[ext=m4a]/"
    "b[width<=1280][ext=mp4]/"
    "b[vcodec^=avc1]/"
    "b"
)


@dataclass(frozen=True)
class DownloadResult:
    info: VideoInfo
    path: Path
    from_cache: bool
    platform: str = ""
    transcoded: bool = False


# --------------------------------------------------------------------------
# probe
# --------------------------------------------------------------------------

def probe(url: str) -> VideoInfo:
    """Read a link's metadata without downloading a single byte."""
    plat = detect_platform(url)
    site = plat.label if plat else "el lloc web"

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "logger": _SilentLogger(),
        "compat_opts": {"no-certifi"},
        "js_runtimes": {"deno": {}, "node": {}},
        **_opcions_sessio(),
    }
    _exigeix_ytdlp()
    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise _classify(exc, site) from exc

    if info is None:
        raise DownloadError("UNAVAILABLE", "No s'ha pogut llegir la informació del vídeo.")

    # A profile or playlist URL resolves to a dict of entries; take the first.
    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            raise DownloadError(
                "UNSUPPORTED_URL", "Aquest enllaç no conté cap vídeo que puguem processar."
            )
        info = entries[0]

    # A short TikTok link resolves to its real URL here, so re-detect: the id
    # must land in the same namespace whichever way we arrived at it.
    resolved = str(info.get("webpage_url") or url)
    plat = detect_platform(resolved) or plat

    return VideoInfo(
        video_id=_namespaced(plat, str(info.get("id") or "")),
        title=str(info.get("title") or info.get("description") or "Sense títol")[:200],
        duration=int(info.get("duration") or 0),
        uploader=str(info.get("uploader") or info.get("channel") or
                     info.get("uploader_id") or ""),
        webpage_url=resolved,
        is_live=bool(info.get("is_live")),
    )


# --------------------------------------------------------------------------
# cache
# --------------------------------------------------------------------------

def cached_path(video_id: str, dest_dir: Path = DATA_DIR) -> Path | None:
    """Return the already-downloaded file for this id, if there is one."""
    for candidate in sorted(dest_dir.glob(f"{video_id}.*")):
        if candidate.suffix != ".json" and candidate.stat().st_size > 0:
            return candidate
    return None


def read_sidecar(video_id: str, dest_dir: Path = DATA_DIR) -> VideoInfo | None:
    """Rebuild VideoInfo from the metadata saved beside a downloaded file."""
    meta = dest_dir / f"{video_id}.json"
    if not meta.is_file():
        return None
    try:
        raw = json.loads(meta.read_text(encoding="utf-8"))
        return VideoInfo(
            video_id=raw["video_id"],
            title=raw["title"],
            duration=int(raw["duration"]),
            uploader=raw.get("uploader", ""),
            webpage_url=raw.get("webpage_url", ""),
            is_live=bool(raw.get("is_live", False)),
        )
    except (OSError, ValueError, KeyError):
        return None  # a corrupt sidecar just means we re-probe


# --------------------------------------------------------------------------
# download
# --------------------------------------------------------------------------

def _valida_baixada(ruta: Path, maxim: int) -> dict[str, Any]:
    # Un fitxer rebutjat abans de normalitzar-se també pot quedar al disc.
    # La segona vegada ha de donar el mateix avís encara que sigui a la memòria cau.
    dades = normalise.ffprobe(ruta, error=DownloadError)
    check_has_audio((s.get("codec_type") for s in dades.get("streams", [])), error=DownloadError)
    check_duration(float(dades.get("format", {}).get("duration") or 0),
                   max_duration=maxim, error=DownloadError)
    return dades


def download(
    url: str,
    *,
    dest_dir: Path = DATA_DIR,
    max_duration: int = MAX_DURATION_S,
    force: bool = False,
    verbose: bool = False,
) -> DownloadResult:
    """Download a video from a supported link, duration checked first."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    plat = detect_platform(url)
    site = plat.label if plat else "el lloc web"

    # B-16, fast path: if the id is readable straight off the URL and we hold
    # the file and its metadata, answer without touching the network. This is
    # what makes a cached video instant, and the demo survive a dead wifi.
    if not force:
        local_id = extract_video_id(url)
        if local_id:
            hit = cached_path(local_id, dest_dir)
            cached_info = read_sidecar(local_id, dest_dir)
            if hit is not None and cached_info is not None:
                check_duration(cached_info.duration, max_duration=max_duration, error=DownloadError)
                _valida_baixada(hit, max_duration)
                return DownloadResult(info=cached_info, path=hit, from_cache=True,
                                      platform=plat.key if plat else "")

    info = probe(url)

    check_not_live(info.is_live, error=DownloadError)
    if not info.video_id:
        raise DownloadError("UNSUPPORTED_URL", "No hem pogut identificar el vídeo d'aquest enllaç.")

    # B-13, shared with uploads: refuse long media before spending bandwidth,
    # time or tokens on it.
    check_duration(info.duration, max_duration=max_duration, error=DownloadError)

    # The short-link case: no id until probe resolved it, so check the cache now.
    if not force:
        hit = cached_path(info.video_id, dest_dir)
        if hit is not None:
            _valida_baixada(hit, max_duration)
            return DownloadResult(info=info, path=hit, from_cache=True,
                                  platform=plat.key if plat else "")

    opts: dict[str, Any] = {
        "format": FORMAT,
        "merge_output_format": "mp4",
        # Key the filename on the id, never the title: no sanitising of
        # accents, emoji or slashes, and the cache lookup stays trivial.
        "outtmpl": str(dest_dir / f"{info.video_id}.%(ext)s"),
        "noplaylist": True,
        "overwrites": force,
        "quiet": not verbose,
        "no_warnings": not verbose,
        "retries": 3,
        "fragment_retries": 3,
        "compat_opts": {"no-certifi"},
        "js_runtimes": {"deno": {}, "node": {}},
        **_opcions_sessio(),
    }
    if not verbose:
        opts["logger"] = _SilentLogger()

    _exigeix_ytdlp()
    try:
        with YoutubeDL(opts) as ydl:
            ydl.download([info.webpage_url])
    except Exception as exc:
        raise _classify(exc, site) from exc

    path = cached_path(info.video_id, dest_dir)
    if path is None:
        raise DownloadError(
            "UNKNOWN",
            "La baixada ha acabat però no hem trobat el fitxer. Torna-ho a provar.",
            detail=f"no file matching {info.video_id}.* in {dest_dir}",
        )

    # Whatever the site handed us, make it something every browser can play.
    # The format preference above is only a preference: TikTok in particular
    # often has no H.264 rendition at all, and a file that will not play is
    # the same as no file.
    transcoded = False
    try:
        data = _valida_baixada(path, max_duration)
        final = path.with_suffix(normalise.output_suffix(data))
        transcoded = normalise.apply(path, final, data, verbose=verbose,
                                     error=DownloadError)
        if final != path:
            path.unlink(missing_ok=True)
            path = final
    except SourceError as err:
        raise DownloadError(
            err.code, err.message, detail=err.detail
        ) from err

    # Sidecar metadata, so the rest of the pipeline never has to re-probe.
    (dest_dir / f"{info.video_id}.json").write_text(
        json.dumps({**info.as_dict(), "file": path.name,
                    "source": plat.key if plat else "link"},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return DownloadResult(info=info, path=path, from_cache=False,
                          platform=plat.key if plat else "", transcoded=transcoded)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download a video from YouTube, Instagram or TikTok."
    )
    parser.add_argument("url", help="video URL")
    parser.add_argument("--dest", type=Path, default=DATA_DIR)
    parser.add_argument("--max-duration", type=int, default=MAX_DURATION_S,
                        help=f"limit in seconds, 0 to disable (default: {MAX_DURATION_S})")
    parser.add_argument("--force", action="store_true", help="re-download even if cached")
    parser.add_argument("--probe-only", action="store_true", help="show metadata, download nothing")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("-v", "--verbose", action="store_true", help="show yt-dlp progress")
    args = parser.parse_args(argv)

    try:
        if args.probe_only:
            info = probe(args.url)
            if args.json:
                print(json.dumps(info.as_dict(), ensure_ascii=False, indent=2))
            else:
                print(f"{info.title}")
                print(f"  lloc      {platform_label(args.url)}")
                print(f"  id        {info.video_id}")
                print(f"  durada    {fmt_duration(info.duration)}")
                print(f"  autor     {info.uploader}")
                over = args.max_duration and info.duration > args.max_duration
                print(f"  límit     {'SUPERAT' if over else 'correcte'}")
            return 0

        result = download(args.url, dest_dir=args.dest, max_duration=args.max_duration,
                          force=args.force, verbose=args.verbose)
        if args.json:
            print(json.dumps({**result.info.as_dict(), "path": str(result.path),
                              "from_cache": result.from_cache,
                              "platform": result.platform,
                              "transcoded": result.transcoded},
                             ensure_ascii=False, indent=2))
        else:
            tag = "ja el teníem" if result.from_cache else "baixat"
            mb = result.path.stat().st_size / 1_048_576
            print(f"{result.info.title}")
            print(f"  {tag}: {result.path}  ({mb:.1f} MB, {fmt_duration(result.info.duration)})")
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
