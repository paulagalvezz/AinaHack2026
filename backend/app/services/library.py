"""The shared library — every video the app shows, to everybody.

`catalog/videos.json` is the seed: twenty videos chosen by hand, in git. The
library is what the app actually lists, and it lives in the `videos` table of
`data/transcripcions.db`: the seed once it has been processed, plus every
video anyone adds afterwards from a link or a file. An upload is visible to
everyone, so there is one library, not one per person.

This module is the editorial side of it -- browse by category, give a video a
category, fix its title -- and it deliberately does NOT import the
transcription stack or yt-dlp. Renaming a video should not need Whisper,
ffmpeg or a network stack loaded, so an API process can import this alone.

    from app.services.library import categories, videos, assigna_categoria, reanomena

    categories()                                   # les 5, amb quants vídeos té cada una
    videos("Esports")                              # els vídeos d'una categoria
    assigna_categoria("up_1f3c8a9b2d4", "Esports") # classificar una pujada nova
    reanomena("up_1f3c8a9b2d4", "Entrevista a l'Aitana Bonmatí")

Anyone using the app can fix the videos people add: that is the point of a
shared library. The twenty catalog videos are the exception -- they were
chosen and checked by hand, so the app refuses to rename or re-file them and
`DEL_CATALEG` says why. The team can still override it (`permet_cataleg=True`,
or `--forca`), though a catalog video is better fixed in the JSON seed, where
the change is reviewable in git.

A video with no category is normal, not an error: picking one when you upload
is optional, so it waits under `SENSE_CATEGORIA` where everyone can see it and
anyone can file it.

Writes go to the database, never back to `catalog/videos.json`: that file is
the seed in git, not the live state.

Command line:
    python -m app.services.library                       # la biblioteca sencera
    python -m app.services.library --categories
    python -m app.services.library --sense-categoria
    python -m app.services.library --assigna <video_id> "Esports"
    python -m app.services.library --reanomena <video_id> "Títol de debò"
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .catalog import CATALOG_PATH, CATEGORIES, _say, carrega
from .validation import SourceError

# backend/app/services/library.py -> repo root -> data/transcripcions.db.
# The same file `bbdd.py` writes; this module only reads it and edits two
# columns of one row, so the two never fight over the schema.
DB_PATH = Path(__file__).resolve().parents[3] / "data" / "transcripcions.db"

# A title the user will read. Long enough for any real one (the downloader
# already cuts platform titles at 200), short enough to not be an essay.
MAX_TITOL = 200

# Where a video came from, read off its id. `downloader` namespaces ids by
# platform and `uploader` prefixes `up_`, so the origin is already in the key
# and needs no column of its own.
_FONTS = (("tt_", "TikTok"), ("ig_", "Instagram"), ("up_", "pujada"))

# The one place a user-supplied category is not required: the video was added
# by someone who did not pick one yet.
SENSE_CATEGORIA = "Sense categoria"


class LibraryError(SourceError):
    """Something the user asked of the library that we cannot do.

    Sister of `DownloadError` and `UploadError`: same `code` for the logs,
    same Catalan `message` to show as it is, so one `except SourceError`
    still covers the whole backend.
    """


# --------------------------------------------------------------------------
# database access
# --------------------------------------------------------------------------

@contextmanager
def _connecta(db_path: Path, *, escriptura: bool = False) -> Iterator[sqlite3.Connection | None]:
    """Open the library database, or yield None when there is not one yet.

    Before the first video is processed there is no file and no `videos`
    table. Reading that is not an error -- the library is simply empty --
    but writing to it is, and the caller is told so.
    """
    db_path = Path(db_path)
    if not db_path.is_file():
        if escriptura:
            raise LibraryError(
                "SENSE_BIBLIOTECA",
                "Encara no hi ha cap vídeo processat a la biblioteca.",
                detail=f"no existeix {db_path}",
            )
        yield None
        return

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    # Several people use the app at once and SQLite locks the whole file on
    # write; without this a rename during a transcription raises instead of
    # waiting the half second it needs.
    con.execute("PRAGMA busy_timeout = 5000")
    try:
        if not con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='videos'"
        ).fetchone():
            if escriptura:
                raise LibraryError(
                    "SENSE_BIBLIOTECA",
                    "Encara no hi ha cap vídeo processat a la biblioteca.",
                    detail="la taula videos no existeix",
                )
            yield None
            return

        # A database made before the column existed. `bbdd.connecta()` adds it
        # too, on its own open; both are idempotent, so whoever gets there
        # first wins and the other sees it already done.
        if "categoria" not in {c["name"] for c in con.execute("PRAGMA table_info(videos)")}:
            con.execute("ALTER TABLE videos ADD COLUMN categoria TEXT")
            con.execute("CREATE INDEX IF NOT EXISTS idx_videos_categoria ON videos (categoria)")

        yield con
        con.commit()
    finally:
        con.close()


def ids_del_cataleg(catalog_path: Path = CATALOG_PATH) -> frozenset[str]:
    """The platform ids of the twenty hand-picked videos.

    Read each time, not cached: editing `catalog/videos.json` takes effect
    without restarting anything. A catalog that cannot be read comes back
    empty, so a broken file blocks nobody -- it only stops protecting.
    """
    try:
        return frozenset(
            str(e["video_id"]).strip() for e in carrega(catalog_path) if e.get("video_id")
        )
    except (OSError, ValueError):
        return frozenset()


def es_del_cataleg(video_id: str, catalog_path: Path = CATALOG_PATH) -> bool:
    """Whether this video is one of the twenty, and so not ours to edit."""
    return video_id in ids_del_cataleg(catalog_path)


def _font(video_id: str) -> str:
    """Which source a video came from, read off its id."""
    for prefix, nom in _FONTS:
        if video_id.startswith(prefix):
            return nom
    # No prefix and an 11-character id is YouTube's shape; the downloader
    # keeps those bare so videos cached before the other platforms still work.
    return "YouTube" if len(video_id) == 11 else "desconeguda"


def _fila(row: sqlite3.Row, ids_cataleg: frozenset[str] = frozenset()) -> dict[str, Any]:
    """One database row as the app wants it.

    `del_cataleg` is what the frontend needs to decide whether to draw the
    edit button at all, so it does not offer something the backend refuses.
    """
    video = dict(row)
    video["categoria"] = (video.get("categoria") or "").strip() or None
    video["font"] = _font(video["id"])
    video["del_cataleg"] = video["id"] in ids_cataleg
    return video


_SELECT = "SELECT id, titol, url, categoria, durada FROM videos"


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------

def categories(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """The five categories, in order, with how many videos each one holds.

    All five are always returned, a count of 0 included: an empty category
    still has to appear in the filter, or it vanishes from the app the day
    its last video is re-categorised and nobody can put one back.

    Videos with no category are reported at the end under `SENSE_CATEGORIA`,
    and only when there are any -- that entry is a job to do, not a category.
    """
    comptes: dict[str, int] = {}
    sense = 0
    with _connecta(db_path) as con:
        if con is not None:
            for row in con.execute(f"{_SELECT}"):
                cat = (row["categoria"] or "").strip()
                if cat:
                    comptes[cat.casefold()] = comptes.get(cat.casefold(), 0) + 1
                else:
                    sense += 1

    out = [{"categoria": c, "quants": comptes.pop(c.casefold(), 0)} for c in CATEGORIES]
    # Anything left is a category not in the canonical five: show it rather
    # than hide it, so a bad value is visible instead of silently unfiltered.
    out += [{"categoria": c, "quants": n} for c, n in sorted(comptes.items())]
    if sense:
        out.append({"categoria": SENSE_CATEGORIA, "quants": sense})
    return out


def videos(categoria: str | None = None, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """The library, or one category of it, newest ids last.

    With `categoria=SENSE_CATEGORIA`, the videos nobody has classified yet.
    """
    sql, params = _SELECT, ()
    if categoria == SENSE_CATEGORIA:
        sql += " WHERE categoria IS NULL OR TRIM(categoria) = ''"
    elif categoria is not None:
        # The value arrives from a hand-written JSON on one side and a URL the
        # frontend builds on the other; neither is trustworthy about case.
        sql += " WHERE TRIM(LOWER(categoria)) = TRIM(LOWER(?))"
        params = (categoria,)

    with _connecta(db_path) as con:
        if con is None:
            return []
        files = con.execute(sql + " ORDER BY id", params).fetchall()
    ids = ids_del_cataleg()                     # un sol cop per consulta
    return [_fila(r, ids) for r in files]


def detalls(video_id: str, db_path: Path = DB_PATH) -> dict[str, Any]:
    """One video. Raises `LibraryError` when there is no such id."""
    with _connecta(db_path) as con:
        row = None if con is None else con.execute(
            f"{_SELECT} WHERE id = ?", (video_id,)).fetchone()
    if row is None:
        raise LibraryError("NO_TROBAT", f"No tenim cap vídeo amb l'identificador «{video_id}».")
    return _fila(row, ids_del_cataleg())


# --------------------------------------------------------------------------
# editing
# --------------------------------------------------------------------------

def normalitza_categoria(categoria: str) -> str:
    """The canonical spelling of a category, or `LibraryError`.

    Validated here and not in SQL on purpose: a free-text category is not a
    harmless typo, it is a video that disappears from every filter and that
    nobody goes looking for. Case and surrounding spaces are forgiven; a
    name that is not one of the five is not.
    """
    net = (categoria or "").strip()
    for bona in CATEGORIES:
        if net.casefold() == bona.casefold():
            return bona
    raise LibraryError(
        "CATEGORIA_INVALIDA",
        f"«{net}» no és cap de les categories. Tria'n una: {', '.join(CATEGORIES)}.",
    )


def normalitza_titol(titol: str) -> str:
    """A title we are willing to store, or `LibraryError`."""
    net = " ".join((titol or "").split())      # cap salt de línia ni espais dobles
    if not net:
        raise LibraryError("TITOL_BUIT", "El títol no pot quedar buit.")
    if len(net) > MAX_TITOL:
        raise LibraryError(
            "TITOL_LLARG",
            f"El títol no pot passar de {MAX_TITOL} caràcters (en té {len(net)}).",
        )
    return net


def _actualitza(video_id: str, columna: str, valor: str, db_path: Path,
                *, permet_cataleg: bool = False) -> dict[str, Any]:
    """Change one column of one video, and give the video back."""
    if not permet_cataleg and es_del_cataleg(video_id):
        raise LibraryError(
            "DEL_CATALEG",
            "Aquest vídeo és dels vint del catàleg i no es pot canviar des de l'app. "
            "Els vídeos que afegeix la gent sí que es poden editar.",
            detail=f"{video_id} surt a {CATALOG_PATH.name}",
        )
    with _connecta(db_path, escriptura=True) as con:
        canviades = con.execute(
            f"UPDATE videos SET {columna} = ? WHERE id = ?", (valor, video_id)
        ).rowcount
    if not canviades:
        raise LibraryError("NO_TROBAT", f"No tenim cap vídeo amb l'identificador «{video_id}».")
    return detalls(video_id, db_path)


def assigna_categoria(video_id: str, categoria: str, db_path: Path = DB_PATH,
                      *, permet_cataleg: bool = False) -> dict[str, Any]:
    """Put a video in a category, or move it to another one.

    This is what a new upload needs: it arrives with no category, so it shows
    up under `SENSE_CATEGORIA` until someone files it. Nothing is
    re-transcribed -- only the one column changes.
    """
    return _actualitza(video_id, "categoria", normalitza_categoria(categoria), db_path,
                       permet_cataleg=permet_cataleg)


def reanomena(video_id: str, titol: str, db_path: Path = DB_PATH,
              *, permet_cataleg: bool = False) -> dict[str, Any]:
    """Give a video its real name.

    An uploaded file is titled after its filename (`VID_20261212_094133`) and
    the odd TikTok comes back as `TikTok video #7716...` because the post has
    no description. Both need a human. Catalog videos keep their platform
    title unless someone changes it here.
    """
    return _actualitza(video_id, "titol", normalitza_titol(titol), db_path,
                       permet_cataleg=permet_cataleg)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="La biblioteca compartida de vídeos.")
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--categories", action="store_true",
                        help="les categories i quants vídeos té cada una")
    parser.add_argument("--categoria", metavar="NOM", help="només els vídeos d'aquesta categoria")
    parser.add_argument("--sense-categoria", action="store_true",
                        help="els vídeos que encara no té ningú classificats")
    parser.add_argument("--assigna", nargs=2, metavar=("VIDEO_ID", "CATEGORIA"))
    parser.add_argument("--reanomena", nargs=2, metavar=("VIDEO_ID", "TITOL"))
    parser.add_argument("--forca", action="store_true",
                        help="deixa canviar també un vídeo del catàleg (només per a l'equip)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.assigna:
            v = assigna_categoria(*args.assigna, db_path=args.db,
                                  permet_cataleg=args.forca)
            _say(json.dumps(v, ensure_ascii=False, indent=2) if args.json
                 else f"{v['id']} -> {v['categoria']}")
            return 0

        if args.reanomena:
            v = reanomena(*args.reanomena, db_path=args.db,
                          permet_cataleg=args.forca)
            _say(json.dumps(v, ensure_ascii=False, indent=2) if args.json
                 else f"{v['id']} -> {v['titol']}")
            return 0

        if args.categories:
            cats = categories(args.db)
            if args.json:
                _say(json.dumps(cats, ensure_ascii=False, indent=2))
            else:
                for c in cats:
                    _say(f"  {c['quants']:3}  {c['categoria']}")
            return 0

        cat = SENSE_CATEGORIA if args.sense_categoria else args.categoria
        llista = videos(cat, db_path=args.db)
        if args.json:
            _say(json.dumps(llista, ensure_ascii=False, indent=2))
        else:
            if not llista:
                _say("  (cap vídeo)")
            for v in llista:
                marca = "·cat" if v["del_cataleg"] else "   "
                _say(f"  {v['id']:26} {v['font']:11}{marca} "
                     f"{v['categoria'] or '-':28} {v['titol']}")
        return 0

    except SourceError as err:
        _say(f"Error [{err.code}]: {err.message}", err=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
