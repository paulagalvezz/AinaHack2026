from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ARREL_REPO = Path(__file__).resolve().parents[3]

# moviments: la unicitat inclou la moneda perquè un vídeo completat escriu XP i
# espurnes amb la mateixa ref (video:<id>), i amb UNIQUE(usuari_id, ref) la segona fallaria.
_ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuaris (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    hash TEXT NOT NULL,
    sal TEXT NOT NULL,
    creat TEXT NOT NULL,
    idioma TEXT NOT NULL DEFAULT 'es'
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    usuari_id INTEGER NOT NULL REFERENCES usuaris(id),
    caduca TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS progres_video (
    usuari_id INTEGER NOT NULL,
    id_llico TEXT NOT NULL,
    segon REAL NOT NULL DEFAULT 0,
    completat INTEGER NOT NULL DEFAULT 0,
    actualitzat TEXT NOT NULL,
    PRIMARY KEY (usuari_id, id_llico)
);
CREATE TABLE IF NOT EXISTS paraules_usuari (
    usuari_id INTEGER NOT NULL,
    id_llico TEXT NOT NULL,
    segment INTEGER,
    paraula TEXT NOT NULL,
    tipus TEXT,
    traduccio TEXT,
    definicio TEXT,
    sinonim TEXT,
    data TEXT NOT NULL,
    UNIQUE (usuari_id, id_llico, paraula)
);
CREATE TABLE IF NOT EXISTS moviments (
    id INTEGER PRIMARY KEY,
    usuari_id INTEGER NOT NULL,
    moneda TEXT NOT NULL CHECK (moneda IN ('xp', 'espurnes')),
    quantitat INTEGER NOT NULL,
    motiu TEXT NOT NULL,
    ref TEXT NOT NULL,
    data TEXT NOT NULL,
    UNIQUE (usuari_id, moneda, ref)
);
CREATE TABLE IF NOT EXISTS bescanvis (
    id INTEGER PRIMARY KEY,
    usuari_id INTEGER NOT NULL,
    recompensa_id TEXT NOT NULL,
    cost INTEGER NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_resultats (
    id INTEGER PRIMARY KEY,
    usuari_id INTEGER NOT NULL,
    id_llico TEXT NOT NULL,
    encerts INTEGER NOT NULL,
    total INTEGER NOT NULL,
    puntuat INTEGER NOT NULL DEFAULT 0,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS traduccions (
    hash TEXT NOT NULL,
    idioma TEXT NOT NULL,
    traduccio TEXT NOT NULL,
    PRIMARY KEY (hash, idioma)
);
"""

ESPERA_BD_S = 5.0

_ruta_bd = Path(os.environ.get("AINAHACK_BD_USUARIS") or (ARREL_REPO / "data" / "usuaris.sqlite"))
_preparades: set[str] = set()


def usa_base_dades(ruta: Path) -> None:
    global _ruta_bd
    _ruta_bd = Path(ruta)
    _preparades.discard(str(_ruta_bd))


def ara_local() -> str:
    return datetime.now().isoformat(timespec="seconds")


def ara_utc() -> datetime:
    return datetime.now(timezone.utc)


def _migra(con: sqlite3.Connection) -> None:
    columnes = {fila[1] for fila in con.execute("PRAGMA table_info(usuaris)")}
    if "idioma" not in columnes:
        con.execute("ALTER TABLE usuaris ADD COLUMN idioma TEXT NOT NULL DEFAULT 'es'")
        con.commit()


@contextmanager
def obre() -> Iterator[sqlite3.Connection]:
    _ruta_bd.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(_ruta_bd, timeout=ESPERA_BD_S)
    con.row_factory = sqlite3.Row
    try:
        if str(_ruta_bd) not in _preparades:
            con.executescript(_ESQUEMA)
            _migra(con)
            _preparades.add(str(_ruta_bd))
        with con:
            yield con
    finally:
        con.close()


def publica(fila: sqlite3.Row) -> dict[str, Any]:
    return {"id": fila["id"], "nom": fila["nom"], "email": fila["email"], "idioma": fila["idioma"]}


def crea_usuari(
    nom: str, email: str, hash_: str, sal: str, idioma: str = "es"
) -> dict[str, Any] | None:
    with obre() as con:
        try:
            cursor = con.execute(
                "INSERT INTO usuaris (nom, email, hash, sal, creat, idioma) VALUES (?, ?, ?, ?, ?, ?)",
                (nom, email, hash_, sal, ara_local(), idioma),
            )
        except sqlite3.IntegrityError:
            return None
        return {"id": cursor.lastrowid, "nom": nom, "email": email, "idioma": idioma}


def actualitza_usuari(usuari_id: int, canvis: dict[str, str]) -> dict[str, Any]:
    with obre() as con:
        for camp in ("nom", "idioma"):
            if camp in canvis:
                con.execute(f"UPDATE usuaris SET {camp} = ? WHERE id = ?", (canvis[camp], usuari_id))
        return publica(con.execute("SELECT * FROM usuaris WHERE id = ?", (usuari_id,)).fetchone())


def per_email(email: str) -> sqlite3.Row | None:
    with obre() as con:
        return con.execute("SELECT * FROM usuaris WHERE email = ?", (email,)).fetchone()


def desa_sessio(token: str, usuari_id: int, caduca: datetime) -> None:
    with obre() as con:
        con.execute(
            "INSERT INTO sessions (token, usuari_id, caduca) VALUES (?, ?, ?)",
            (token, usuari_id, caduca.isoformat()),
        )


def usuari_de_sessio(token: str) -> dict[str, Any] | None:
    with obre() as con:
        fila = con.execute(
            "SELECT s.caduca, u.id, u.nom, u.email, u.idioma FROM sessions s"
            " JOIN usuaris u ON u.id = s.usuari_id WHERE s.token = ?",
            (token,),
        ).fetchone()
        if fila is None:
            return None
        if datetime.fromisoformat(fila["caduca"]) <= ara_utc():
            con.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        return publica(fila)


def esborra_sessio(token: str) -> None:
    with obre() as con:
        con.execute("DELETE FROM sessions WHERE token = ?", (token,))


def desa_quiz(
    con: sqlite3.Connection, usuari_id: int, id_llico: str, encerts: int, total: int
) -> bool:
    primer = (
        con.execute(
            "SELECT 1 FROM quiz_resultats WHERE usuari_id = ? AND id_llico = ?",
            (usuari_id, id_llico),
        ).fetchone()
        is None
    )
    con.execute(
        "INSERT INTO quiz_resultats (usuari_id, id_llico, encerts, total, puntuat, data)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (usuari_id, id_llico, encerts, total, int(primer), ara_local()),
    )
    return primer


def desa_progres(
    con: sqlite3.Connection, usuari_id: int, id_llico: str, segon: float, completat: bool
) -> tuple[bool, bool]:
    abans = con.execute(
        "SELECT completat FROM progres_video WHERE usuari_id = ? AND id_llico = ?",
        (usuari_id, id_llico),
    ).fetchone()
    ja_completat = bool(abans and abans["completat"])
    con.execute(
        "INSERT INTO progres_video (usuari_id, id_llico, segon, completat, actualitzat)"
        " VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT (usuari_id, id_llico) DO UPDATE SET segon = excluded.segon,"
        " completat = MAX(completat, excluded.completat), actualitzat = excluded.actualitzat",
        (usuari_id, id_llico, segon, int(completat), ara_local()),
    )
    return ja_completat or completat, completat and not ja_completat


def desa_paraula(con: sqlite3.Connection, usuari_id: int, dades: dict[str, Any]) -> bool:
    cursor = con.execute(
        "INSERT OR IGNORE INTO paraules_usuari (usuari_id, id_llico, segment, paraula, tipus,"
        " traduccio, definicio, sinonim, data) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            usuari_id,
            dades["id_llico"],
            dades["segment"],
            dades["paraula"],
            dades.get("tipus"),
            dades.get("traduccio"),
            dades.get("definicio"),
            dades.get("sinonim"),
            dades.get("data") or ara_local(),
        ),
    )
    if cursor.rowcount == 1:
        return True
    if dades.get("traduccio"):
        con.execute(
            "UPDATE paraules_usuari SET traduccio = ?"
            " WHERE usuari_id = ? AND id_llico = ? AND paraula = ?",
            (dades["traduccio"], usuari_id, dades["id_llico"], dades["paraula"]),
        )
    return False


def traduccio_desada(hash_: str, idioma: str) -> str | None:
    with obre() as con:
        fila = con.execute(
            "SELECT traduccio FROM traduccions WHERE hash = ? AND idioma = ?", (hash_, idioma)
        ).fetchone()
    return fila["traduccio"] if fila else None


def desa_traduccio(hash_: str, idioma: str, traduccio: str) -> None:
    with obre() as con:
        con.execute(
            "INSERT OR REPLACE INTO traduccions (hash, idioma, traduccio) VALUES (?, ?, ?)",
            (hash_, idioma, traduccio),
        )


def progres_videos(usuari_id: int) -> dict[str, dict[str, Any]]:
    with obre() as con:
        files = con.execute(
            "SELECT id_llico, segon, completat FROM progres_video WHERE usuari_id = ?",
            (usuari_id,),
        ).fetchall()
    return {
        f["id_llico"]: {"estat": "completat" if f["completat"] else "començat", "segon": f["segon"]}
        for f in files
    }


def compta_paraules(usuari_id: int) -> int:
    with obre() as con:
        return con.execute(
            "SELECT COUNT(DISTINCT paraula) FROM paraules_usuari WHERE usuari_id = ?",
            (usuari_id,),
        ).fetchone()[0]
