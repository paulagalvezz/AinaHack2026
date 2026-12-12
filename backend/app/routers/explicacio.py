"""Endpoint de l'explicació d'una paraula (A-5b i A-6).

Cap crida als models surt del navegador: el frontend demana aquí i el backend parla
amb ALIA (CLAUDE.md §7).

Per enregistrar-lo cal una línia a `app/main.py`, que és COMPARTIT I CONGELAT:
    aplicacio.include_router(explicacio.encaminador)
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.contracte import Explicacio
from app.services.explicacions import ErrorModel, obte_explicacio

encaminador = APIRouter(prefix="/api", tags=["explicacio"])


class PeticioExplicacio(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    paraula: str = Field(min_length=1, max_length=80)
    frase: str = Field(min_length=1, max_length=2000, description="La frase sencera del segment")


class RespostaExplicacio(BaseModel):
    """`codi` diu d'on surt el contingut, perquè la targeta ho pugui distingir.

    - `ok`: ALIA ha respost i la resposta valida contra l'esquema.
    - `paraula_buida`: és un article, una preposició o un pronom feble; no s'hi ha
      gastat cap crida i el text surt d'un vocabulari tancat.
    - `resposta_illegible`: ALIA ha respost dues vegades i cap resposta s'ha pogut
      llegir. El cos porta la plantilla per defecte, que diu honestament que no s'ha
      pogut generar l'explicació.

    Que **no hi hagi servei** no és un codi d'aquí: és un 503 amb
    `detail.codi = "SENSE_SERVEI"`.
    """

    explicacio: Explicacio
    codi: Literal["ok", "paraula_buida", "resposta_illegible"]


@encaminador.post("/explicacio", response_model=RespostaExplicacio)
async def explica_paraula(peticio: PeticioExplicacio) -> RespostaExplicacio:
    try:
        explicacio, codi = await obte_explicacio(
            peticio.id_llico,
            peticio.paraula,
            peticio.frase,
        )
    except ErrorModel as error:
        # El missatge ja ve en català i no porta mai la clau.
        raise HTTPException(
            status_code=503,
            detail={"codi": error.codi, "missatge": error.missatge},
        ) from error

    return RespostaExplicacio(explicacio=explicacio, codi=codi)  # type: ignore[arg-type]
