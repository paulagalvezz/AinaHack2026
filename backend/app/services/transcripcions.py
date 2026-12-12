"""Transcripcions persistents: temps i text relacionals, metadades de la lliçó a part."""

from __future__ import annotations

import json
import math
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from app.contracte import Llico, Segment


_ESQUEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY, titol TEXT, url TEXT, categoria TEXT, durada REAL, text_sencer TEXT
);
CREATE TABLE IF NOT EXISTS finestres (
    video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT, PRIMARY KEY (video_id,id)
);
CREATE TABLE IF NOT EXISTS segments (
    video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT,
    finestra_id INTEGER, paraula_inici INTEGER, paraula_fi INTEGER,
    PRIMARY KEY (video_id,id)
);
CREATE TABLE IF NOT EXISTS frases (
    video_id TEXT, id INTEGER, text TEXT, PRIMARY KEY (video_id,id)
);
CREATE TABLE IF NOT EXISTS paraules (
    video_id TEXT, idx INTEGER, w TEXT, start REAL, end REAL,
    finestra_id INTEGER, segment_id INTEGER, frase_id INTEGER, PRIMARY KEY (video_id,idx)
);
CREATE TABLE IF NOT EXISTS metadades_llicons (
    id TEXT PRIMARY KEY, video_id TEXT NOT NULL, dades TEXT NOT NULL
);
"""


def ruta_bd(carpeta_llicons: Path) -> Path:
    return Path(os.environ.get("AINAHACK_BD_TRANSCRIPCIONS") or carpeta_llicons.parent / "transcripcions.db")


def _bastida(llico: Llico) -> bool:
    return llico.id.startswith("_") or "[bastida]" in llico.titol.casefold() or any(
        "[bastida]" in s.text.casefold() or "no és transcripció real" in s.text.casefold()
        for s in llico.segments
    )


def _video(con: sqlite3.Connection, ident: str, url: str | None) -> sqlite3.Row | None:
    # La URL conserva les majúscules de l'ID YouTube; fer LOWER les podria confondre.
    from app.sources import extract_video_id

    original = extract_video_id(url) if url else ident
    return con.execute(
        "SELECT * FROM videos WHERE id IN (?,?) OR (? IS NOT NULL AND url = ?) "
        "ORDER BY CASE WHEN id = ? THEN 0 WHEN id = ? THEN 1 ELSE 2 END LIMIT 1",
        (ident, original, url, url, original, ident),
    ).fetchone()


def carrega(id_llico: str, bd: Path, base: Llico | None = None) -> Llico | None:
    """Llegeix sense crear fitxers; `base` permet recuperar una BD anterior als metadades."""
    if id_llico.startswith("_") or not bd.is_file():
        return None
    with closing(sqlite3.connect(f"{bd.resolve().as_uri()}?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        hi_ha_meta = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='metadades_llicons'"
        ).fetchone()
        meta = con.execute("SELECT video_id,dades FROM metadades_llicons WHERE id=?", (id_llico,)).fetchone() if hi_ha_meta else None
        if meta:
            ident, camps = meta["video_id"], json.loads(meta["dades"])
        elif base is not None:
            fila = _video(con, id_llico, base.font_url)
            if fila is None:
                return None
            ident = fila["id"]
            camps = base.model_dump(mode="json", exclude={"segments", "preguntes", "explicacions"})
            camps["durada"] = fila["durada"]
        else:
            return None
        files = con.execute(
            "SELECT start,end,text FROM segments WHERE video_id=? ORDER BY id", (ident,)
        ).fetchall()
    if not files or any(not (f["text"] or "").strip() for f in files):
        return None
    llico = Llico(**camps, segments=[Segment(inici=f["start"], fi=f["end"], text=f["text"]) for f in files])
    return None if _bastida(llico) else llico


def desa(llico: Llico, bd: Path) -> bool:
    """Desa abans del JSON; una transcripció existent mai no perd text, temps ni paraules."""
    llico = Llico.model_validate(llico.model_dump())
    if _bastida(llico) or not llico.segments or any(not s.text.strip() for s in llico.segments):
        return False
    anterior = 0.0
    for segment in llico.segments:
        if not (math.isfinite(llico.durada) and math.isfinite(segment.inici)
                and math.isfinite(segment.fi)
                and anterior <= segment.inici < segment.fi <= llico.durada):
            raise ValueError("La transcripció conté temps invàlids o solapats.")
        anterior = segment.fi
    bd.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(bd, timeout=5)) as con:
        con.row_factory = sqlite3.Row
        con.executescript(_ESQUEMA)
        columnes = {r[1] for r in con.execute("PRAGMA table_info(videos)")}
        for columna in ("url", "categoria"):
            if columna not in columnes:
                con.execute(f"ALTER TABLE videos ADD COLUMN {columna} TEXT")
        try:
            con.execute("BEGIN IMMEDIATE")
            fila = _video(con, llico.id, llico.font_url)
            ident = fila["id"] if fila else llico.id
            if fila is None:
                con.execute(
                    "INSERT INTO videos (id,titol,url,categoria,durada,text_sencer) VALUES (?,?,?,?,?,?)",
                    (ident, llico.titol, llico.font_url, llico.tematica, llico.durada,
                     " ".join(s.text for s in llico.segments)),
                )
            existeix = con.execute("SELECT 1 FROM segments WHERE video_id=? LIMIT 1", (ident,)).fetchone()
            if not existeix:
                # No es toquen taules parcials d'una altra canonada: cal revisar-les.
                if any(con.execute(f"SELECT 1 FROM {taula} WHERE video_id=? LIMIT 1", (ident,)).fetchone()
                       for taula in ("finestres", "frases", "paraules")):
                    raise ValueError(f"La transcripció de {ident} és parcial; cal revisar-la.")
                for i, s in enumerate(llico.segments):
                    con.execute("INSERT INTO segments (video_id,id,start,end,text,finestra_id,paraula_inici,paraula_fi) VALUES (?,?,?,?,?,?,NULL,NULL)",
                                (ident, i, s.inici, s.fi, s.text, i))
                    con.execute("INSERT INTO finestres (video_id,id,start,end,text) VALUES (?,?,?,?,?)",
                                (ident, i, s.inici, s.fi, s.text))
                    con.execute("INSERT INTO frases (video_id,id,text) VALUES (?,?,?)", (ident, i, s.text))
            camps = llico.model_dump(mode="json", exclude={"segments", "preguntes", "explicacions"})
            # Les preguntes tenen el seu propi magatzem; mai no queden enganxades a un JSON vell.
            con.execute("INSERT INTO metadades_llicons (id,video_id,dades) VALUES (?,?,?) "
                        "ON CONFLICT(id) DO UPDATE SET video_id=excluded.video_id,dades=excluded.dades",
                        (llico.id, ident, json.dumps(camps, ensure_ascii=False)))
            con.commit()
            return True
        except BaseException:
            con.rollback()
            raise


def llista_ids(bd: Path) -> list[str]:
    if not bd.is_file():
        return []
    with closing(sqlite3.connect(f"{bd.resolve().as_uri()}?mode=ro", uri=True)) as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='metadades_llicons'").fetchone():
            return []
        return [r[0] for r in con.execute("SELECT id FROM metadades_llicons ORDER BY rowid DESC")]
