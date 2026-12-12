from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.contracte import ResumLlico
from app.services import auth, estadistiques

encaminador = APIRouter(prefix="/api/jo", tags=["perfil"])


class ResumQuiz(BaseModel):
    fets: int
    encerts: int
    total: int


class Dia(BaseModel):
    data: str
    xp: int


class Estadistiques(BaseModel):
    paraules_noves: int
    minuts: int
    videos_completats: int
    videos_comencats: int
    quiz: ResumQuiz
    activitat_7_dies: list[Dia]


class ParaulaColleccio(BaseModel):
    paraula: str
    id_llico: str
    titol_llico: str | None
    segment: int | None
    segon: float | None
    tipus: str | None
    traduccio: str | None
    definicio: str | None
    sinonim: str | None
    raresa: str
    data: str


class Puntuacio(BaseModel):
    encerts: int
    total: int


class MevaLlico(BaseModel):
    id: str
    titol: str
    tematica: str
    durada: float
    estat: str
    segon: float
    actualitzat: str
    quiz: Puntuacio | None


class MevesLlicons(BaseModel):
    meves: list[MevaLlico]
    pendents: list[ResumLlico]


@encaminador.get("/estadistiques", response_model=Estadistiques)
def obte_estadistiques(usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> dict[str, Any]:
    return estadistiques.estadistiques(usuari["id"])


@encaminador.get("/paraules", response_model=list[ParaulaColleccio])
def obte_paraules(
    raresa: str | None = None,
    id_llico: str | None = None,
    usuari: dict[str, Any] = Depends(auth.usuari_actual),
) -> list[dict[str, Any]]:
    if raresa and raresa not in estadistiques.RARESES:
        raise HTTPException(
            status_code=422,
            detail={
                "codi": "DADES_INVALIDES",
                "missatge": "La raresa ha de ser «comuna», «poc-comuna» o «rara».",
            },
        )
    return estadistiques.paraules(usuari["id"], raresa or None, id_llico or None)


@encaminador.get("/llicons", response_model=MevesLlicons)
def obte_llicons(usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> dict[str, Any]:
    return estadistiques.llicons_usuari(usuari["id"])
