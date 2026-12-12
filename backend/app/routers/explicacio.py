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
from app.services.audio_frases import AudioFrase, ErrorSegment, Versio, obte_audio_frase
from app.services.audio_paraules import AudiosParaula, obte_audios
from app.services.explicacions import ErrorModel, obte_explicacio, obte_explicacio_frase
from app.services.resum import ErrorResum, obte_resum
from app.services.traduccio import ErrorTraduccio, Traduccio, idiomes_disponibles, obte_traduccio

encaminador = APIRouter(prefix="/api", tags=["explicacio"])


class PeticioExplicacio(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    paraula: str = Field(min_length=1, max_length=80)
    frase: str = Field(min_length=1, max_length=2000, description="La frase sencera del segment")


class PeticioFrase(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    frase: str = Field(min_length=1, max_length=2000, description="La frase sencera del segment")


class RespostaExplicacio(BaseModel):
    """`codi` diu d'on surt el contingut, perquè la targeta ho pugui distingir.

    - `ok`: ALIA ha respost i la resposta valida contra l'esquema.
    - `paraula_buida`: és un article, una preposició o un pronom feble; no s'hi ha
      gastat cap crida i el text surt d'un vocabulari tancat.
    - `resposta_illegible`: ALIA ha respost dues vegades i cap resposta s'ha pogut
      llegir. El cos porta la plantilla per defecte, que diu honestament que no s'ha
      pogut generar l'explicació.
    - `frase_copiada`: explicant una frase, ALIA l'ha tornada copiada al primer bloc
      les dues vegades. El bloc diu que no s'ha pogut simplificar; la resta de
      l'explicació, que sol ser bona, es manté.

    Que **no hi hagi servei** no és un codi d'aquí: és un 503 amb
    `detail.codi = "SENSE_SERVEI"`.
    """

    explicacio: Explicacio
    codi: Literal["ok", "paraula_buida", "resposta_illegible", "frase_copiada"]


def _sense_servei(error: ErrorModel) -> HTTPException:
    # El missatge ja ve en català i no porta mai la clau.
    return HTTPException(status_code=503, detail={"codi": error.codi, "missatge": error.missatge})


@encaminador.post("/explicacio", response_model=RespostaExplicacio)
async def explica_paraula(peticio: PeticioExplicacio) -> RespostaExplicacio:
    try:
        explicacio, codi = await obte_explicacio(
            peticio.id_llico,
            peticio.paraula,
            peticio.frase,
        )
    except ErrorModel as error:
        raise _sense_servei(error) from error

    return RespostaExplicacio(explicacio=explicacio, codi=codi)  # type: ignore[arg-type]


@encaminador.post("/explicacio-frase", response_model=RespostaExplicacio)
async def explica_frase(peticio: PeticioFrase) -> RespostaExplicacio:
    """A-7: la frase sencera. Mateixa resposta i mateixos codis que la paraula."""
    try:
        explicacio, codi = await obte_explicacio_frase(peticio.id_llico, peticio.frase)
    except ErrorModel as error:
        raise _sense_servei(error) from error

    return RespostaExplicacio(explicacio=explicacio, codi=codi)  # type: ignore[arg-type]


class PeticioAudio(BaseModel):
    paraula: str = Field(min_length=1, max_length=80)


@encaminador.post("/audio-paraula", response_model=AudiosParaula)
async def audio_paraula(peticio: PeticioAudio) -> AudiosParaula:
    """A-9: les URLs de l'àudio normal i lent d'una paraula.

    És un endpoint a part de `/explicacio` a propòsit: l'explicació d'ALIA i el so de
    Matxa no s'esperen l'un a l'altre. Retorna **URLs** de `/media`, mai els bytes.
    """
    try:
        return await obte_audios(peticio.paraula)
    except ErrorModel as error:
        raise _sense_servei(error) from error


class PeticioAudioFrase(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    index_segment: int = Field(ge=0, description="Posició del segment dins de la lliçó")
    versio: Versio = Field(description="«original» és el retall del vídeo; «clar», Matxa")


@encaminador.post("/audio-frase", response_model=AudioFrase)
async def audio_frase(peticio: PeticioAudioFrase) -> AudioFrase:
    """A-10: la URL d'una de les dues versions de la frase.

    Una versió per petició a propòsit: el retall és immediat i Matxa pot trigar, i qui
    escolta «com ho diu ell» no ha d'esperar la veu sintètica (ni al revés). Els temps
    i el text surten del catàleg, no de la petició.
    """
    try:
        return await obte_audio_frase(peticio.id_llico, peticio.index_segment, peticio.versio)
    except ErrorSegment as error:
        raise HTTPException(
            status_code=404, detail={"codi": error.codi, "missatge": error.missatge}
        ) from error
    except ErrorModel as error:
        raise _sense_servei(error) from error


# ---------------------------------------------------------------------------
# R-1: resum de la lliçó
#
# Viu en aquest fitxer, i no en un router propi, perquè enregistrar-ne un de nou
# demanaria tocar `app/main.py`, que és COMPARTIT I CONGELAT (CLAUDE.md §10). Afegir
# una ruta a un router que ja està enregistrat no bloqueja ningú.
# ---------------------------------------------------------------------------


class PeticioResum(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)


class RespostaResum(BaseModel):
    """`codi` diu d'on surt el text, com a `/api/explicacio`.

    - `ok`: ALIA ha respost i la resposta valida contra l'esquema.
    - `resposta_illegible`: ha respost dues vegades i cap resposta s'ha pogut llegir.
      El cos porta la plantilla per defecte, que ho diu honestament.

    Els dos casos en què no hi ha res a resumir són errors, no codis:
    **404** si no existeix la lliçó i **422** si existeix però encara no té
    transcripció —la lliçó hi és, el que falta és el material del resum—, tots dos amb
    `detail = {codi, missatge}` en català. Sense servei de models, **503**.
    """

    resum: str
    punts: list[str]
    codi: Literal["ok", "resposta_illegible"]


@encaminador.post("/resum", response_model=RespostaResum)
async def resumeix_llico(peticio: PeticioResum) -> RespostaResum:
    try:
        resum, codi = await obte_resum(peticio.id_llico)
    except ErrorResum as error:
        estat = 404 if error.codi == "SENSE_LLICO" else 422
        raise HTTPException(
            status_code=estat, detail={"codi": error.codi, "missatge": error.missatge}
        ) from error
    except ErrorModel as error:
        raise _sense_servei(error) from error

    return RespostaResum(resum=resum.resum, punts=resum.punts, codi=codi)  # type: ignore[arg-type]


class PeticioTraduccio(BaseModel):
    id_llico: str = Field(min_length=1, max_length=200)
    idioma: str = Field(min_length=2, max_length=8)


@encaminador.get("/traduccio/idiomes", response_model=list[dict[str, str]])
def llista_idiomes_traduccio() -> list[dict[str, str]]:
    return idiomes_disponibles()


@encaminador.post("/traduccio", response_model=Traduccio)
async def tradueix_transcripcio(peticio: PeticioTraduccio) -> Traduccio:
    try:
        return await obte_traduccio(peticio.id_llico, peticio.idioma)
    except ErrorTraduccio as error:
        raise HTTPException(status_code=404 if error.codi == "SENSE_LLICO" else 422,
                            detail={"codi": error.codi, "missatge": error.missatge}) from error
    except ErrorModel as error:
        raise _sense_servei(error) from error
