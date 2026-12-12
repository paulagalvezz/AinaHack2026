from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.services import llicons, punts, usuaris

RECOMPENSES_PATH = usuaris.ARREL_REPO / "data" / "recompenses.json"


class ErrorBotiga(Exception):
    def __init__(self, estat: int, codi: str, missatge: str) -> None:
        super().__init__(missatge)
        self.estat, self.codi, self.missatge = estat, codi, missatge


def recompenses() -> list[dict[str, Any]]:
    return json.loads(Path(RECOMPENSES_PATH).read_text(encoding="utf-8"))


def _saldo(con, usuari_id: int) -> int:
    return con.execute(
        "SELECT COALESCE(SUM(quantitat), 0) FROM moviments WHERE usuari_id = ? AND moneda = 'espurnes'",
        (usuari_id,),
    ).fetchone()[0]


def llista(usuari_id: int | None) -> dict[str, Any]:
    espurnes = punts.saldos(usuari_id)["espurnes"] if usuari_id is not None else None
    return {
        "recompenses": [
            {**r, "pot_bescanviar": espurnes is not None and espurnes >= r["cost"]} for r in recompenses()
        ],
        "espurnes": espurnes,
    }


def bescanvia(usuari_id: int, recompensa_id: str) -> int:
    recompensa = next((r for r in recompenses() if r["id"] == recompensa_id), None)
    if recompensa is None:
        raise ErrorBotiga(404, "RECOMPENSA_INEXISTENT", "Aquesta recompensa no existeix.")
    with usuaris.obre() as con:
        con.execute("BEGIN IMMEDIATE")
        if _saldo(con, usuari_id) < recompensa["cost"]:
            raise ErrorBotiga(409, "SALDO_INSUFICIENT", "No tens prou espurnes.")
        cursor = con.execute(
            "INSERT INTO bescanvis (usuari_id, recompensa_id, cost, data) VALUES (?, ?, ?, ?)",
            (usuari_id, recompensa_id, recompensa["cost"], usuaris.ara_local()),
        )
        punts.afegeix_moviment(
            con, usuari_id, "espurnes", -recompensa["cost"], "bescanvi", f"bescanvi:{cursor.lastrowid}"
        )
        return _saldo(con, usuari_id)


def historial(usuari_id: int) -> list[dict[str, Any]]:
    per_id = {r["id"]: r for r in recompenses()}
    with usuaris.obre() as con:
        files = con.execute(
            "SELECT id, recompensa_id, cost, data FROM bescanvis WHERE usuari_id = ? ORDER BY id DESC",
            (usuari_id,),
        ).fetchall()
    return [
        {
            **dict(f),
            "titol": per_id.get(f["recompensa_id"], {}).get("titol", f["recompensa_id"]),
            "icona": per_id.get(f["recompensa_id"], {}).get("icona", "🎁"),
        }
        for f in files
    ]


def credits() -> list[dict[str, Any]]:
    resultat = []
    for resum in llicons.llista_resums():
        llico = llicons.obte_llico(resum.id)
        if llico is None or llico.origen != "cataleg":
            continue
        try:
            sidecar = json.loads((llicons.CARPETA_VIDEOS / f"{llico.id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            sidecar = {}
        resultat.append(
            {
                "id": llico.id,
                "titol": llico.titol,
                "autor": sidecar.get("channel") or sidecar.get("uploader"),
                "llicencia": llico.llicencia,
                "font_url": llico.font_url,
                "origen": llico.origen,
            }
        )
    return resultat
