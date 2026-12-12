from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.services import auth, botiga

encaminador = APIRouter(prefix="/api", tags=["botiga"])

PROXIMAMENT = "Pròximament: t'avisarem quan el puguis recollir."


class Recompensa(BaseModel):
    id: str
    titol: str
    descripcio: str
    cost: int
    categoria: str
    icona: str
    pot_bescanviar: bool


class Botiga(BaseModel):
    recompenses: list[Recompensa]
    espurnes: int | None


class RespostaBescanvi(BaseModel):
    missatge: str
    espurnes: int


class Bescanvi(BaseModel):
    id: int
    recompensa_id: str
    titol: str
    icona: str
    cost: int
    data: str


class Credit(BaseModel):
    id: str
    titol: str
    autor: str | None
    llicencia: str
    font_url: str | None
    origen: str


@encaminador.get("/botiga", response_model=Botiga)
def obte_botiga(usuari: dict[str, Any] | None = Depends(auth.usuari_opcional)) -> dict[str, Any]:
    return botiga.llista(usuari["id"] if usuari else None)


@encaminador.get("/botiga/bescanvis", response_model=list[Bescanvi])
def obte_bescanvis(usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> list[dict[str, Any]]:
    return botiga.historial(usuari["id"])


@encaminador.post("/botiga/{id_recompensa}/bescanvia", response_model=RespostaBescanvi)
def bescanvia(id_recompensa: str, usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> dict[str, Any]:
    try:
        espurnes = botiga.bescanvia(usuari["id"], id_recompensa)
    except botiga.ErrorBotiga as error:
        raise HTTPException(
            status_code=error.estat, detail={"codi": error.codi, "missatge": error.missatge}
        ) from error
    return {"missatge": PROXIMAMENT, "espurnes": espurnes}


@encaminador.get("/credits", response_model=list[Credit])
def obte_credits() -> list[dict[str, Any]]:
    return botiga.credits()
