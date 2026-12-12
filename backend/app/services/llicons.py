from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from app.contracte import Llico, Origen, ResumLlico, Segment
from app.services import catalog

ARREL_REPO = Path(__file__).resolve().parents[3]
CARPETA_VIDEOS = ARREL_REPO / "data" / "videos"
DB_PATH = ARREL_REPO / "data" / "transcripcions.db"
CATALOG_PATH = ARREL_REPO / "catalog" / "videos.json"

NIVELL_PER_DEFECTE = "B1"
SENSE_CATEGORIA = "Sense categoria"
LLICENCIA_PER_DEFECTE = (
    "Contingut de tercers. Ús intern de demostració durant l'hackató; no es pot redistribuir."
)

_ID_YOUTUBE = re.compile(r"[A-Za-z0-9_-]{11}")
_avisats: set[str] = set()


def _connecta() -> sqlite3.Connection | None:
    if not DB_PATH.is_file():
        return None
    con = sqlite3.connect(f"{DB_PATH.resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _entrades_cataleg() -> dict[str, dict[str, Any]]:
    try:
        entrades = catalog.carrega(CATALOG_PATH)
    except (OSError, ValueError):
        return {}
    return {e["video_id"]: e for e in entrades if e.get("video_id")}


def _sidecar(video_id: str) -> dict[str, Any]:
    try:
        return json.loads((CARPETA_VIDEOS / f"{video_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _ids_amb_mp4() -> list[str]:
    if not CARPETA_VIDEOS.is_dir():
        return []
    return [ruta.stem for ruta in CARPETA_VIDEOS.glob("*.mp4")]


def _files_transcrites(con: sqlite3.Connection, ids: list[str]) -> dict[str, sqlite3.Row]:
    if not ids:
        return {}
    marques = ",".join("?" * len(ids))
    files = con.execute(
        f"SELECT id, titol, url, categoria, durada FROM videos v WHERE id IN ({marques})"
        " AND EXISTS (SELECT 1 FROM segments s WHERE s.video_id = v.id)",
        ids,
    ).fetchall()
    return {fila["id"]: fila for fila in files}


def _avisa_sense_transcripcio(ids: list[str], transcrits: dict[str, Any]) -> None:
    for video_id in sorted(set(ids) - transcrits.keys() - _avisats):
        _avisats.add(video_id)
        print(f"[cataleg] Sense transcripció: {video_id}")


def _origen(video_id: str, cataleg: dict[str, dict[str, Any]]) -> Origen:
    if video_id in cataleg:
        return Origen.CATALEG
    if video_id.startswith("up_"):
        return Origen.FITXER
    return Origen.YOUTUBE


def _tematica(fila: sqlite3.Row) -> str:
    return (fila["categoria"] or "").strip() or SENSE_CATEGORIA


def _camps(fila: sqlite3.Row, cataleg: dict[str, dict[str, Any]]) -> dict[str, Any]:
    video_id = fila["id"]
    entrada = cataleg.get(video_id, {})
    sidecar = {} if fila["titol"] and fila["url"] else _sidecar(video_id)
    return {
        "id": video_id,
        "titol": fila["titol"] or sidecar.get("title") or video_id,
        "origen": _origen(video_id, cataleg),
        "font_url": fila["url"] or sidecar.get("webpage_url"),
        "llicencia": entrada.get("llicencia") or LLICENCIA_PER_DEFECTE,
        "durada": fila["durada"] or 0,
        "tematica": _tematica(fila),
        "nivell": entrada.get("nivell") or NIVELL_PER_DEFECTE,
        "mitja_url": f"/media/videos/{video_id}.mp4",
        "portada_url": (
            f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
            if _ID_YOUTUBE.fullmatch(video_id)
            else None
        ),
    }


def _clau_ordre(camps: dict[str, Any], cataleg: dict[str, dict[str, Any]]) -> tuple:
    tematica = camps["tematica"]
    posicio = (
        catalog.CATEGORIES.index(tematica)
        if tematica in catalog.CATEGORIES
        else len(catalog.CATEGORIES) + (tematica == SENSE_CATEGORIA)
    )
    id_cataleg = cataleg.get(camps["id"], {}).get("id")
    return (posicio, id_cataleg is None, id_cataleg or "", camps["titol"].casefold())


def llista_resums() -> list[ResumLlico]:
    ids = _ids_amb_mp4()
    con = _connecta()
    if con is None:
        return []
    with closing(con):
        transcrits = _files_transcrites(con, ids)
    _avisa_sense_transcripcio(ids, transcrits)
    cataleg = _entrades_cataleg()
    camps = sorted(
        (_camps(fila, cataleg) for fila in transcrits.values()),
        key=lambda c: _clau_ordre(c, cataleg),
    )
    return [ResumLlico(**{k: c[k] for k in ResumLlico.model_fields if k in c}) for c in camps]


def obte_llico(video_id: str) -> Llico | None:
    if not (CARPETA_VIDEOS / f"{video_id}.mp4").is_file():
        return None
    con = _connecta()
    if con is None:
        return None
    with closing(con):
        fila = _files_transcrites(con, [video_id]).get(video_id)
        segments = (
            con.execute(
                "SELECT start, end, text FROM segments WHERE video_id = ? ORDER BY id",
                (video_id,),
            ).fetchall()
            if fila
            else []
        )
    if fila is None:
        return None
    return Llico(
        **_camps(fila, _entrades_cataleg()),
        segments=[Segment(inici=s["start"], fi=s["end"], text=s["text"] or "") for s in segments],
    )
