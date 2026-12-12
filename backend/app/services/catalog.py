"""The curated video catalog — the hand-picked list the app offers.

The catalog is a plain JSON file at `catalog/videos.json`, written by hand
(or exported from a sheet) with one entry per video: a catalog id, a
category, the kind of content and the link. It is small, it is reviewed, and
it is the only piece of content in the repo that a human decides rather than
the pipeline, so it is tracked in git while everything under `data/videos/`
is not.

This module fills in what a human should not have to type: the title, the
platform's own video id, and the duration. All three come from the platform
through `downloader.probe()`, which reads a link's metadata with yt-dlp
WITHOUT downloading a single byte -- the same call the paste-a-link flow
already makes, so YouTube, TikTok and Instagram all work here for free and
fail with the same Catalan messages.

`video_id` is the field that matters most. The catalog's own `id` is
editorial (`CAT-007`); the rest of the pipeline keys everything on the
platform id (`tt_7716317089560136982`), which is what `downloader` names
files after and what lands in `videos.id` in the database. Joining the two
on `url` instead would quietly fail for TikTok short links, whose
`vm.tiktok.com/...` form is not the URL the platform reports back.

    from app.services.catalog import afegeix_metadades
    resum = afegeix_metadades()        # catalog/videos.json, in place

Command line (from the repo root, or from backend/):

    python -m app.services.catalog                 # fill in what is missing
    python -m app.services.catalog --force         # re-fetch everything
    python -m app.services.catalog --dry-run       # show, write nothing
    python -m app.services.catalog --path altre.json
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterable

from .validation import SourceError

# backend/app/services/catalog.py -> repo root -> catalog/videos.json
CATALOG_PATH = Path(__file__).resolve().parents[3] / "catalog" / "videos.json"

# What we fetch from the platform, and never write by hand.
FETCHED_FIELDS = ("titol", "video_id", "durada")

# The five categories the app filters by. A hand-edited catalog is one typo
# away from a sixth that silently matches nothing, so entries are checked
# against this list and the odd one out is reported, never corrected.
CATEGORIES = (
    "Notícies i actualitat",
    "Creadors i entreteniment",
    "Història, ciència i llengua",
    "Esports",
    "Humor i sàtira",
)

# Field order in the saved file: what a human wrote first, what we fetched
# after. Keeps the diff of a re-run down to the lines that really changed.
FIELD_ORDER = ("id", "categoria", "tipus_contingut", "titol", "video_id", "url", "durada")

# A hand-written catalog is not a schema: the link may be under any of these
# names depending on who exported it. Checked in order, first non-empty wins.
URL_FIELDS = ("url", "enllac", "enllaç", "link", "webpage_url", "video_url", "href")

# How many metadata probes run at once. Each is one short HTTPS round trip;
# more than this and TikTok in particular starts rate-limiting us.
WORKERS = 8


def _say(message: str, *, err: bool = False) -> None:
    """Print without ever crashing on the console's encoding.

    Titles come from TikTok and YouTube, so they carry emoji, Arabic and CJK.
    A Windows console is cp1252: printing one of those raises
    UnicodeEncodeError -- which is a ValueError, so it used to be caught as
    "bad catalog" and the run died with nothing written. Showing a title is
    never worth losing the work, so unprintable characters are replaced.
    """
    stream = sys.stderr if err else sys.stdout
    encoding = getattr(stream, "encoding", None) or "utf-8"
    stream.write(message.encode(encoding, "replace").decode(encoding, "replace") + "\n")


def _url_of(entry: dict[str, Any]) -> str:
    """The link in an entry, whichever name the catalog gave it."""
    for field in URL_FIELDS:
        value = entry.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _entries(data: Any) -> list[dict[str, Any]]:
    """Every video entry in a catalog, whatever the file wraps them in.

    Accepts the three shapes a hand-written catalog tends to take: a bare
    list, a dict holding that list under some key (`videos`, `items`, ...),
    or a dict keyed by video id. The dicts returned are the ones inside
    `data`, so writing to them edits the catalog in place.
    """
    if isinstance(data, list):
        return [e for e in data if isinstance(e, dict)]

    if isinstance(data, dict):
        for value in data.values():                     # {"videos": [...]}
            if isinstance(value, list) and any(isinstance(e, dict) for e in value):
                return [e for e in value if isinstance(e, dict)]
        # {"BLoWEXTgbu0": {...}, ...} -- keyed by id
        nested = [v for v in data.values() if isinstance(v, dict)]
        if nested and any(_url_of(v) for v in nested):
            return nested
        if _url_of(data):                               # a single entry
            return [data]

    return []


def _missing(entry: dict[str, Any], force: bool) -> list[str]:
    """Which fetched fields this entry still needs.

    A duration of 0 counts as missing: that is what `probe` returns when it
    could not read one, so it is a gap, not a value.
    """
    if force:
        return list(FETCHED_FIELDS)
    return [f for f in FETCHED_FIELDS if not str(entry.get(f) or "").strip()]


def _fetch(url: str) -> tuple[dict[str, Any], str]:
    """Everything we want about one link, in a single probe. Never raises."""
    # Imported here, not at the top: `downloader` needs yt-dlp and calls
    # sys.exit() when it is missing. Only this function touches the network,
    # so importing `catalog` (for CATEGORIES, say) stays free of all that.
    from ..sources.downloader import probe

    try:
        info = probe(url)
    except SourceError as err:
        return {}, f"[{err.code}] {err.message}"
    except Exception as exc:                            # yt-dlp surprises us
        return {}, str(exc)
    return {"titol": info.title, "video_id": info.video_id, "durada": info.duration}, ""


def _reordena(entry: dict[str, Any]) -> None:
    """Put an entry's fields in FIELD_ORDER, in place, keeping any extras."""
    known = [k for k in FIELD_ORDER if k in entry]
    extra = [k for k in entry if k not in FIELD_ORDER]
    ordered = {k: entry[k] for k in known + extra}
    entry.clear()
    entry.update(ordered)


def afegeix_metadades(
    path: Path = CATALOG_PATH,
    *,
    force: bool = False,
    dry_run: bool = False,
    workers: int = WORKERS,
    verbose: bool = False,
) -> dict[str, Any]:
    """Fill in `titol`, `video_id` and `durada` for every entry, from the platform.

    Fields already filled in are left alone unless `force`, and one probe
    covers all three. One link that will not resolve does not stop the rest:
    its error is collected and reported, and the entry keeps what it had.

    Returns a summary: how many entries were completed, skipped and failed,
    the failures as `[(url, message)]`, and any category not in `CATEGORIES`.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"no hi ha cap catàleg a {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    entries = _entries(data)
    if not entries:
        raise ValueError(f"no s'ha trobat cap entrada de vídeo dins de {path}")

    pending: list[dict[str, Any]] = []
    complete = no_url = 0
    for entry in entries:
        if not _url_of(entry):
            no_url += 1
            continue
        if not _missing(entry, force):
            complete += 1
            continue
        pending.append(entry)

    failures: list[tuple[str, str]] = []
    changed = 0

    if pending:
        urls = [_url_of(e) for e in pending]
        with ThreadPoolExecutor(max_workers=max(1, min(workers, len(urls)))) as pool:
            results = list(pool.map(_fetch, urls))

        for entry, url, (meta, error) in zip(pending, urls, results):
            if error:
                failures.append((url, error))
                if verbose:
                    _say(f"  ERROR {url}\n        {error}", err=True)
                continue
            for field in _missing(entry, force):
                entry[field] = meta[field]
            changed += 1
            if verbose:
                _say(f"  ok    {entry['video_id']:24} {entry['durada']:>4}s  {entry['titol'][:44]}")

    for entry in entries:
        _reordena(entry)

    desconegudes = sorted({
        str(e.get("categoria") or "").strip()
        for e in entries
        if str(e.get("categoria") or "").strip() not in CATEGORIES
    } - {""})

    if not dry_run:
        _write(path, data)

    return {
        "fitxer": str(path),
        "total": len(entries),
        "completats": changed,
        "ja_complets": complete,
        "sense_url": no_url,
        "errors": failures,
        "categories_desconegudes": desconegudes,
        "desat": not dry_run,
    }


def _write(path: Path, data: Any) -> None:
    """Save the catalog, keeping accents readable and git diffs small.

    Written beside the original and moved into place, so an interrupted run
    cannot leave a half-written catalog behind.
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def carrega(path: Path = CATALOG_PATH) -> list[dict[str, Any]]:
    """The catalog's entries, for whoever serves them to the frontend."""
    return _entries(json.loads(Path(path).read_text(encoding="utf-8")))


def categories(entries: Iterable[dict[str, Any]] | None = None) -> list[str]:
    """Every category actually used in the catalog, in CATEGORIES order.

    Anything not in CATEGORIES is still returned, at the end: the catalog is
    the truth about itself, and a stray category should be visible, not
    swallowed.
    """
    items = list(entries) if entries is not None else carrega()
    found = {str(e.get("categoria") or "").strip() for e in items} - {""}
    known = [c for c in CATEGORIES if c in found]
    return known + sorted(found - set(CATEGORIES))


def per_categoria(
    categoria: str, entries: Iterable[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """The catalog entries in one category, in catalog order."""
    items = list(entries) if entries is not None else carrega()
    volguda = categoria.strip().casefold()
    return [e for e in items if str(e.get("categoria") or "").strip().casefold() == volguda]


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Omple 'titol', 'video_id' i 'durada' del catàleg des de YouTube o TikTok."
    )
    parser.add_argument("--path", type=Path, default=CATALOG_PATH)
    parser.add_argument("--force", action="store_true",
                        help="torna a demanar-ho tot encara que ja hi sigui")
    parser.add_argument("--dry-run", action="store_true", help="no escriu res al fitxer")
    parser.add_argument("--workers", type=int, default=WORKERS)
    parser.add_argument("-q", "--quiet", action="store_true")
    parser.add_argument("--json", action="store_true", help="sortida per a scripts")
    args = parser.parse_args(argv)

    try:
        resum = afegeix_metadades(args.path, force=args.force, dry_run=args.dry_run,
                                  workers=args.workers,
                                  verbose=not args.quiet and not args.json)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as err:
        _say(f"Error: {err}", err=True)
        return 1

    if args.json:
        _say(json.dumps(resum, ensure_ascii=False, indent=2))
    else:
        _say(f"{resum['completats']} entrades completades · {resum['ja_complets']} ja ho estaven "
             f"· {len(resum['errors'])} errors · {resum['total']} entrades")
        if resum["categories_desconegudes"]:
            _say("  categories fora de la llista: "
                 + ", ".join(resum["categories_desconegudes"]), err=True)
        if resum["desat"]:
            _say(f"  desat a {resum['fitxer']}")
        else:
            _say("  --dry-run: no s'ha escrit res")

    return 1 if resum["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
