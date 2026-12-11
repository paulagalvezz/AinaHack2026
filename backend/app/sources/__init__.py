"""Fonts: d'on surt el mitjà abans que la canonada el converteixi en `Lliçó`.

De moment només hi ha la font de fitxer local. La font d'URL de YouTube és el bloc B
i encara no toca. La de fitxer no és un pedaç: és el camí alternatiu obligatori de
CLAUDE.md §4, decisió 4 — la descàrrega de YouTube es trencarà algun dia i la pujada
de fitxer ha de ser visible, no amagada.
"""

from __future__ import annotations

from app.sources.fitxer_local import (
    ErrorFont,
    MitjaPreparat,
    EXTENSIONS_ADMESES,
    prepara_fitxer_local,
)

__all__ = [
    "EXTENSIONS_ADMESES",
    "ErrorFont",
    "MitjaPreparat",
    "prepara_fitxer_local",
]
