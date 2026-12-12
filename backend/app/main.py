"""Arrencada de l'aplicació. COMPARTIT I CONGELAT (CLAUDE.md §10)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routers import botiga, cataleg, explicacio, feines, perfil, questionari, traduccio, usuaris

ARREL_REPO = Path(__file__).resolve().parents[2]
CARPETA_MITJANS = ARREL_REPO / "media"

aplicacio = FastAPI(title="AinaHack 2026 — API", version="0.1.0")

aplicacio.include_router(cataleg.encaminador)
aplicacio.include_router(explicacio.encaminador)
aplicacio.include_router(feines.encaminador)
aplicacio.include_router(questionari.encaminador)
aplicacio.include_router(usuaris.encaminador)
aplicacio.include_router(perfil.encaminador)
aplicacio.include_router(botiga.encaminador)
aplicacio.include_router(traduccio.encaminador)


@aplicacio.get("/api/salut")
def salut() -> dict[str, str]:
    return {"estat": "ok"}


# El vídeo s'ha de servir amb StaticFiles perquè respon les peticions per rang (Range)
# amb 206. Un endpoint propi que retorni el fitxer sencer trenca el salt dins del vídeo,
# i el salt és el clic a la frase i la tornada al segon de la resposta (CLAUDE.md §6).
CARPETA_MITJANS.mkdir(parents=True, exist_ok=True)
aplicacio.mount("/media/videos", StaticFiles(directory=ARREL_REPO / "data" / "videos"), name="videos")
aplicacio.mount("/media", StaticFiles(directory=CARPETA_MITJANS), name="media")

# Alias perquè `uvicorn app.main:app` també funcioni.
app = aplicacio
