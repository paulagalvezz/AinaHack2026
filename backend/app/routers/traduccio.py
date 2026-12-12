from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.llm.client_aina import ErrorModel
from app.services.traduccio import ErrorTraduccio, tradueix_text

encaminador = APIRouter(prefix="/api", tags=["traduccio"])

MAXIM_TEXT = 2000


class PeticioTraduccioText(BaseModel):
    text: str = Field(min_length=1, max_length=MAXIM_TEXT)
    idioma: str


class RespostaTraduccioText(BaseModel):
    traduccio: str
    idioma: str


@encaminador.post("/traduccio/text", response_model=RespostaTraduccioText)
async def tradueix(peticio: PeticioTraduccioText) -> dict[str, str]:
    if not peticio.text.strip():
        raise HTTPException(
            status_code=422, detail={"codi": "DADES_INVALIDES", "missatge": "Cal un text per traduir."}
        )
    try:
        traduccio = await tradueix_text(peticio.text.strip(), peticio.idioma)
    except ErrorTraduccio as error:
        raise HTTPException(status_code=422, detail={"codi": error.codi, "missatge": error.missatge}) from error
    except ErrorModel as error:
        raise HTTPException(
            status_code=503,
            detail={"codi": error.codi, "missatge": f"No s'ha pogut traduir ara mateix. {error.missatge}"},
        ) from error
    return {"traduccio": traduccio, "idioma": peticio.idioma}
