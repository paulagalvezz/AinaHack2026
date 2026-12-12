from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.llm.client_aina import ErrorModel
from app.services import idiomes, traduccions

encaminador = APIRouter(prefix="/api", tags=["traduccio"])

MAXIM_TEXT = 2000


class PeticioTraduccio(BaseModel):
    text: str = Field(min_length=1, max_length=MAXIM_TEXT)
    idioma: str


class RespostaTraduccio(BaseModel):
    traduccio: str
    idioma: str


class Idioma(BaseModel):
    codi: str
    nom: str


@encaminador.get("/idiomes", response_model=list[Idioma])
def llista_idiomes() -> list[dict[str, str]]:
    return idiomes.llista()


@encaminador.post("/traduccio", response_model=RespostaTraduccio)
async def tradueix(peticio: PeticioTraduccio) -> dict[str, str]:
    if not idiomes.es_suportat(peticio.idioma):
        raise HTTPException(
            status_code=422,
            detail={"codi": "IDIOMA_NO_SUPORTAT", "missatge": "Aquest idioma no és a la llista de traduccions."},
        )
    if not peticio.text.strip():
        raise HTTPException(
            status_code=422, detail={"codi": "DADES_INVALIDES", "missatge": "Cal un text per traduir."}
        )
    try:
        traduccio = await traduccions.tradueix(peticio.text.strip(), peticio.idioma)
    except ErrorModel as error:
        raise HTTPException(
            status_code=503,
            detail={"codi": error.codi, "missatge": f"No s'ha pogut traduir ara mateix. {error.missatge}"},
        ) from error
    return {"traduccio": traduccio, "idioma": peticio.idioma}
