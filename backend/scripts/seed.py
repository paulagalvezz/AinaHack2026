"""Seed the shared library with the twenty catalog videos.

Download and transcribe, and nothing else. Translations, definitions and
quiz questions are computed when a user asks for them, in the language they
asked in, so there is nothing to precompute here.

Transcription is the expensive half: ~47 minutes of audio through Whisper,
once, by whoever runs this. Everything after that is instant for everybody.

Safe to stop and re-run. `download` returns a cached file without touching
the network, and `processa_video` returns early for a video already in the
database, so a second run skips what the first one finished and costs
nothing. Nothing is deleted or re-transcribed unless you ask with --force.

    python backend/scripts/seed.py                 # baixa i transcriu els 20
    python backend/scripts/seed.py --baixa-nomes   # només baixa (no cal clau)
    python backend/scripts/seed.py --only CAT-003 CAT-007
    python backend/scripts/seed.py --limit 3       # per provar
    python backend/scripts/seed.py --dry-run

The transcription half needs `AINA_API_KEY` in the repo's `.env`, ffmpeg on
the PATH, and the packages in backend/requirements.txt. `--baixa-nomes` needs
only yt-dlp and ffmpeg, which is useful when the key is not at hand.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

# `bbdd` and friends sit next to this file and import each other flatly;
# the `app` package is one level up. The seed is the one place both worlds
# meet, so it is the one place that says so.
BACKEND = Path(__file__).resolve().parents[1]
for ruta in (str(BACKEND), str(BACKEND / "scripts")):
    if ruta not in sys.path:
        sys.path.insert(0, ruta)

from app.services.catalog import CATALOG_PATH, carrega
from app.services.library import DB_PATH
from app.services.validation import SourceError, fmt_duration
from app.sources.downloader import download


def _say(message: str, *, err: bool = False) -> None:
    """Print without crashing on a cp1252 console (titles carry emoji)."""
    stream = sys.stderr if err else sys.stdout
    enc = getattr(stream, "encoding", None) or "utf-8"
    stream.write(message.encode(enc, "replace").decode(enc, "replace") + "\n")
    stream.flush()


def comprova_clau() -> None:
    """Stop now, with a message, when the API key is not there.

    `cliente.get_client()` falls back to `getpass()` when AINA_API_KEY is
    unset, and on Windows getpass reads the console directly -- redirecting
    stdin does not give it an EOF. A scripted run just stops dead, with no
    output and no prompt anybody can answer. Better to say so and exit.

    Only ever checks whether the key is set; it is never printed or logged.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return                                   # ja petarà més endavant, i millor
    load_dotenv(BACKEND.parent / ".env")
    if not os.environ.get("AINA_API_KEY"):
        raise SystemExit(
            "Falta AINA_API_KEY.\n"
            f"  Posa-la al fitxer .env de l'arrel del repositori ({BACKEND.parent / '.env'}),\n"
            "  o exporta-la a l'entorn abans d'executar això.\n"
            "  Mentrestant, --baixa-nomes baixa els vídeos sense tocar l'API."
        )


def sembra(
    entrades: list[dict],
    *,
    baixa_nomes: bool = False,
    force: bool = False,
    dry_run: bool = False,
    db_path: Path = DB_PATH,
    verbose: bool = False,
) -> dict:
    """Download and transcribe a list of catalog entries, one at a time.

    Sequential on purpose: `transcriu_video` already runs its windows in
    parallel and both transcription passes at once, so a second video in
    flight would only fight it for the same API. One at a time also means a
    run that is interrupted leaves whole videos done, not halves.
    """
    # Imported here, not at the top: it pulls in Whisper, the API client and
    # the .env, none of which --baixa-nomes needs.
    if not baixa_nomes and not dry_run:
        from bbdd import processa_video

    resum = {"baixats": 0, "ja_baixats": 0, "transcrits": 0, "ja_transcrits": 0,
             "errors": [], "segons": 0.0}
    t0 = time.monotonic()

    for i, e in enumerate(entrades, 1):
        cap = f"[{i}/{len(entrades)}] {e['id']}  {str(e.get('titol') or '')[:46]}"
        _say(cap)

        if dry_run:
            _say(f"        {e['url']}  ({fmt_duration(int(e.get('durada') or 0))}, {e['categoria']})")
            continue

        try:
            r = download(e["url"], force=force, verbose=verbose)
            if r.from_cache:
                resum["ja_baixats"] += 1
                _say(f"        vídeo: ja el teníem  ({r.path.name})")
            else:
                resum["baixats"] += 1
                mb = r.path.stat().st_size / 1_048_576
                _say(f"        vídeo: baixat  ({r.path.name}, {mb:.1f} MB)")

            if baixa_nomes:
                continue

            t = time.monotonic()
            # El títol, la url i la categoria surten del catàleg: el catàleg
            # mana sobre els vint, i a l'app no es poden editar.
            abans = _ja_hi_es(r.info.video_id, db_path)
            processa_video(r.path, titol=e.get("titol"), url=e["url"],
                           categoria=e.get("categoria"), force=force, db_path=db_path)
            if abans and not force:
                resum["ja_transcrits"] += 1
                _say("        transcripció: ja la teníem")
            else:
                resum["transcrits"] += 1
                _say(f"        transcripció: feta en {time.monotonic() - t:.0f}s")

        except SourceError as err:
            resum["errors"].append((e["id"], f"[{err.code}] {err.message}"))
            _say(f"        ERROR [{err.code}] {err.message}", err=True)
        except Exception as exc:                 # una API caiguda no atura la resta
            resum["errors"].append((e["id"], f"{type(exc).__name__}: {exc}"))
            _say(f"        ERROR {type(exc).__name__}: {exc}", err=True)

    resum["segons"] = time.monotonic() - t0
    return resum


def _ja_hi_es(video_id: str, db_path: Path) -> bool:
    """Whether this video already has a transcription stored."""
    import sqlite3
    if not Path(db_path).is_file():
        return False
    con = sqlite3.connect(db_path)
    try:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='videos'").fetchone():
            return False
        return con.execute("SELECT 1 FROM videos WHERE id = ?", (video_id,)).fetchone() is not None
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Omple la biblioteca amb els vídeos del catàleg: baixa i transcriu.")
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--only", nargs="+", metavar="CAT-XXX",
                        help="només aquests identificadors del catàleg")
    parser.add_argument("--limit", type=int, help="només els N primers")
    parser.add_argument("--baixa-nomes", action="store_true",
                        help="baixa els vídeos i prou (no cal la clau de l'API)")
    parser.add_argument("--force", action="store_true",
                        help="torna a baixar i transcriure encara que ja hi siguin")
    parser.add_argument("--dry-run", action="store_true", help="ensenya què faria")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    if not args.baixa_nomes and not args.dry_run:
        comprova_clau()

    entrades = carrega(args.catalog)
    if args.only:
        vol = {s.strip().upper() for s in args.only}
        entrades = [e for e in entrades if str(e.get("id", "")).upper() in vol]
        if not entrades:
            _say(f"Error: cap entrada del catàleg amb {', '.join(sorted(vol))}", err=True)
            return 1
    if args.limit:
        entrades = entrades[:args.limit]

    total = sum(int(e.get("durada") or 0) for e in entrades)
    _say(f"{len(entrades)} vídeos del catàleg · {fmt_duration(total)} de vídeo"
         + ("  (dry-run)" if args.dry_run else ""))
    _say("")

    r = sembra(entrades, baixa_nomes=args.baixa_nomes, force=args.force,
               dry_run=args.dry_run, db_path=args.db, verbose=args.verbose)
    if args.dry_run:
        return 0

    _say("")
    _say(f"vídeos      : {r['baixats']} baixats · {r['ja_baixats']} ja els teníem")
    if not args.baixa_nomes:
        _say(f"transcripció: {r['transcrits']} fetes · {r['ja_transcrits']} ja les teníem")
    _say(f"errors      : {len(r['errors'])}")
    for cid, msg in r["errors"]:
        _say(f"   {cid}  {msg}", err=True)
    _say(f"temps       : {fmt_duration(int(r['segons']))}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
