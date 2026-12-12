"""Cache compartida de preguntes i context; mai respostes ni punts d'usuaris."""

from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path

registre = logging.getLogger(__name__)
RUTA_BD = Path(os.environ.get("AINAHACK_BD_QUESTIONARIS") or (
    Path(__file__).resolve().parents[3] / "data" / "questionaris.sqlite"
))


def _connecta() -> sqlite3.Connection:
    RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
    connexio = sqlite3.connect(RUTA_BD, timeout=5)
    try:
        connexio.execute("""
            CREATE TABLE IF NOT EXISTS questionaris (
                clau TEXT PRIMARY KEY,
                questionari_json TEXT NOT NULL,
                context_json TEXT NOT NULL,
                creat_el TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connexio.commit()
    except Exception:
        connexio.close()
        raise
    return connexio


def recupera(clau: str) -> tuple[str, str] | None:
    try:
        with closing(_connecta()) as connexio:
            fila = connexio.execute(
                "SELECT questionari_json, context_json FROM questionaris WHERE clau = ?", (clau,)
            ).fetchone()
        return (fila[0], fila[1]) if fila else None
    except (sqlite3.Error, OSError):
        registre.warning("No s'ha pogut llegir la cache persistent de qüestionaris")
        return None


def desa(clau: str, questionari_json: str, context_json: str) -> None:
    try:
        with closing(_connecta()) as connexio:
            with connexio:
                connexio.execute(
                    "INSERT OR REPLACE INTO questionaris (clau, questionari_json, context_json) VALUES (?, ?, ?)",
                    (clau, questionari_json, context_json),
                )
    except (sqlite3.Error, OSError):
        # La cache no ha d'impedir servir un qüestionari que ja s'ha generat bé.
        registre.warning("No s'ha pogut desar la cache persistent de qüestionaris")
