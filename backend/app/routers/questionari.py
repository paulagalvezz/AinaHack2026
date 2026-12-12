"""Endpoints del qüestionari final (C-17).

Dos endpoints i una regla que els separa:

- `POST /api/questionari` genera (o recupera de la cache) les 3 preguntes. Les dues
  d'opció múltiple viatgen amb `correcta` posat, perquè la correcció és **al client i
  instantània, sense cap crida a cap model**.
- `POST /api/questionari/avalua` és l'únic que crida CatDecide, i només per a la
  resposta oberta. El que fa falta per avaluar-la no surt mai del servidor.

Cap crida als models surt del navegador (CLAUDE.md §7).

Per enregistrar-lo cal una línia a `app/main.py`, que és COMPARTIT I CONGELAT:
    aplicacio.include_router(questionari.encaminador)
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.services import auth, punts, usuaris
from app.services.questionari import (
    MAXIM_RESPOSTA,
    Avaluacio,
    ErrorLlico,
    ErrorModel,
    Questionari,
    avalua_resposta,
    obte_questionari,
    total_servit,
)

encaminador = APIRouter(prefix="/api/questionari", tags=["questionari"])


class PeticioQuestionari(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)


class PeticioAvaluacio(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    enunciat: str = Field(
        min_length=1,
        max_length=500,
        description="L'enunciat de la pregunta oberta que l'usuari té a la pantalla",
    )
    resposta: str = Field(min_length=1, max_length=MAXIM_RESPOSTA)


class PeticioResultat(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    encerts: int = Field(ge=0)
    total: int = Field(ge=1)


class RespostaResultat(BaseModel):
    primer_intent: bool
    punts: dict[str, int]


def _sense_servei(error: ErrorModel) -> HTTPException:
    # El missatge ja ve en català i no porta mai la clau.
    return HTTPException(status_code=503, detail={"codi": error.codi, "missatge": error.missatge})


def _sense_llico(error: ErrorLlico) -> HTTPException:
    return HTTPException(status_code=404, detail={"codi": error.codi, "missatge": error.missatge})


@encaminador.post("", response_model=Questionari)
@encaminador.post("/", response_model=Questionari, include_in_schema=False)
async def genera_questionari(peticio: PeticioQuestionari) -> Questionari:
    """Les 3 preguntes de la lliçó. La segona vegada no paga cap crida.

    `codi` val `ok` quan les ha generat ALIA i `plantilla` quan ha fallat dues
    vegades. En aquest cas es fan dos exercicis amb fragments literals i una
    pregunta oberta. Si no hi ha prou paraules diferents, només es fa l'oberta.
    """
    try:
        return await obte_questionari(peticio.id_llico)
    except ErrorLlico as error:
        raise _sense_llico(error) from error
    except ErrorModel as error:
        raise _sense_servei(error) from error


@encaminador.post("/avalua", response_model=Avaluacio)
async def avalua(peticio: PeticioAvaluacio) -> Avaluacio:
    """La resposta oberta, jutjada per CatDecide.

    Si el model no està segur de la seva decisió, la resposta es dona per bona
    (CLAUDE.md §7): no es castiga l'usuari pel dubte de la màquina.
    """
    try:
        return await avalua_resposta(peticio.id_llico, peticio.enunciat, peticio.resposta)
    except ErrorLlico as error:
        raise _sense_llico(error) from error
    except ErrorModel as error:
        raise _sense_servei(error) from error


@encaminador.post("/resultat", response_model=RespostaResultat)
def desa_resultat(
    peticio: PeticioResultat, usuari: dict[str, Any] = Depends(auth.usuari_actual)
) -> dict[str, Any]:
    servit = total_servit(peticio.id_llico)
    if servit is None:
        raise HTTPException(
            status_code=409,
            detail={
                "codi": "QUESTIONARI_DESCONEGUT",
                "missatge": "Aquest qüestionari no s'ha preparat al servidor. Torna'l a obrir.",
            },
        )
    if peticio.total != servit or peticio.encerts > peticio.total:
        raise HTTPException(
            status_code=422,
            detail={
                "codi": "RESULTAT_INVALID",
                "missatge": "El resultat no quadra amb les preguntes del qüestionari.",
            },
        )
    with usuaris.obre() as con:
        primer = usuaris.desa_quiz(
            con, usuari["id"], peticio.id_llico, peticio.encerts, peticio.total
        )
        quantitat = peticio.encerts * punts.PUNTS_PER_ENCERT
        guanyat = (
            punts.atorga(
                con,
                usuari["id"],
                {"xp": quantitat, "espurnes": quantitat},
                "quiz",
                f"quiz:{peticio.id_llico}",
            )
            if primer
            else {"xp": 0, "espurnes": 0}
        )
    return {"primer_intent": primer, "punts": guanyat}
