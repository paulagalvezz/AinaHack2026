from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from app.services import usuaris

XP_PER_NIVELL = 100
PARAULA_NOVA = {"xp": 2, "espurnes": 0}
VIDEO_COMPLETAT = {"xp": 20, "espurnes": 5}
PUNTS_PER_ENCERT = 10


def nivell(xp: int) -> int:
    return 1 + xp // XP_PER_NIVELL


def xp_seguent_nivell(xp: int) -> int:
    return nivell(xp) * XP_PER_NIVELL


def afegeix_moviment(
    con: sqlite3.Connection,
    usuari_id: int,
    moneda: str,
    quantitat: int,
    motiu: str,
    ref: str,
    data: str | None = None,
) -> bool:
    cursor = con.execute(
        "INSERT OR IGNORE INTO moviments (usuari_id, moneda, quantitat, motiu, ref, data)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (usuari_id, moneda, quantitat, motiu, ref, data or usuaris.ara_local()),
    )
    return cursor.rowcount == 1


def atorga(
    con: sqlite3.Connection, usuari_id: int, premi: dict[str, int], motiu: str, ref: str
) -> dict[str, int]:
    guanyat = {"xp": 0, "espurnes": 0}
    for moneda, quantitat in premi.items():
        if quantitat and afegeix_moviment(con, usuari_id, moneda, quantitat, motiu, ref):
            guanyat[moneda] = quantitat
    return guanyat


def saldos(usuari_id: int) -> dict[str, int]:
    with usuaris.obre() as con:
        files = con.execute(
            "SELECT moneda, COALESCE(SUM(quantitat), 0) AS total FROM moviments"
            " WHERE usuari_id = ? GROUP BY moneda",
            (usuari_id,),
        ).fetchall()
    totals = {"xp": 0, "espurnes": 0}
    totals.update({f["moneda"]: f["total"] for f in files})
    return totals


def ratxa(usuari_id: int, avui: date | None = None) -> int:
    with usuaris.obre() as con:
        files = con.execute(
            "SELECT substr(actualitzat, 1, 10) FROM progres_video WHERE usuari_id = ?1"
            " UNION SELECT substr(data, 1, 10) FROM paraules_usuari WHERE usuari_id = ?1"
            " UNION SELECT substr(data, 1, 10) FROM moviments WHERE usuari_id = ?1",
            (usuari_id,),
        ).fetchall()
    dies = {f[0] for f in files}
    dia = avui or date.today()
    if dia.isoformat() not in dies:
        dia -= timedelta(days=1)
    compte = 0
    while dia.isoformat() in dies:
        compte += 1
        dia -= timedelta(days=1)
    return compte
