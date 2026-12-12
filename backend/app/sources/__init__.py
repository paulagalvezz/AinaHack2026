"""Fonts: d'on surt el mitjà abans que la canonada el converteixi en `Lliçó`.

Tres entrades i un sol contracte (CLAUDE.md §5):

* **enllaç** — `download()` baixa amb yt-dlp i normalitza (YouTube, TikTok, Instagram);
* **fitxer pujat** — `ingest_bytes()` rep els bytes d'un `UploadFile` i els normalitza;
* **fitxer local** — `prepara_fitxer_local()` deixa el mitjà a `media/`, que és la
  carpeta que el servidor serveix amb peticions per rang.

La font de fitxer no és un pedaç: és el camí alternatiu obligatori de CLAUDE.md §4,
decisió 4 — la descàrrega es trencarà algun dia i la pujada ha de ser visible.
"""

from __future__ import annotations

from app.sources.downloader import (
    DownloadError,
    DownloadResult,
    download,
    extract_video_id,
    platform_label,
    probe,
)
from app.sources.fitxer_local import (
    EXTENSIONS_ADMESES,
    ErrorFont,
    MitjaPreparat,
    prepara_fitxer_local,
)
from app.sources.uploader import IngestResult, UploadError, ingest, ingest_bytes

__all__ = [
    "DownloadError",
    "DownloadResult",
    "EXTENSIONS_ADMESES",
    "ErrorFont",
    "IngestResult",
    "MitjaPreparat",
    "UploadError",
    "download",
    "extract_video_id",
    "ingest",
    "ingest_bytes",
    "platform_label",
    "prepara_fitxer_local",
    "probe",
]
