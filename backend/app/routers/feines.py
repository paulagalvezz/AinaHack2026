"""Endpoints de les feines de «porta el teu vídeo» — B-12.

Dues formes i un sol camí: el formulari d'enllaç envia JSON i el de fitxer envia
`multipart/form-data`, i tots dos acaben a `POST /api/feines` amb la mateixa resposta
`{"id_feina": "..."}`. És el contracte que B-11 ja crida; no es toca sense avisar.

El sondeig és `GET /api/feines/{id_feina}`. Menys elegant que empènyer els canvis des
del servidor i no es trenca mai (CLAUDE.md §6, fricció 3).

Per enregistrar-lo cal una línia a `app/main.py`, que és COMPARTIT I CONGELAT:
    aplicacio.include_router(feines.encaminador)
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile

from app.contracte import Segment
from app.services import feines
from app.services.feines import ErrorMagatzem, EstatFeina, OrigenFeina
from app.services.validation import MAX_UPLOAD_BYTES, SUPPORTED_EXT

encaminador = APIRouter(prefix="/api/feines", tags=["feines"])

# ⚠️ **Aquest mòdul no toca la base de dades en importar-se, i no ha de fer-ho mai.**
# `main.py` l'importa, així que qualsevol excepció aquí s'emportaria l'aplicació
# sencera: el catàleg, el reproductor i les explicacions, no només les feines. I el
# catàleg precalculat és la xarxa de seguretat (CLAUDE.md §4, decisió 3). Les feines
# que un reinici ha deixat a mitges es tanquen soles al primer ús del magatzem, dins
# de `services/feines.py`. Mateix reflex que el commit ad3f7c9 amb yt-dlp.

MIDA_MAXIMA_MB = MAX_UPLOAD_BYTES / 1_048_576


class RespostaFeina(BaseModel):
    """El que esperen els dos formularis de B-11."""

    id_feina: str


class ErrorFeina(BaseModel):
    """El `code` i el `message` que ja dona `SourceError`, sense retocar."""

    codi: str
    missatge: str


class EstatDeLaFeina(BaseModel):
    """El cos del sondeig.

    Pensat perquè B-14 hi pugui afegir els estats visibles i la transcripció parcial
    sense trencar res: els camps nous s'hi sumen i la pantalla d'espera llegeix `pas`,
    que és text, no una llista tancada d'estats.
    """

    id_feina: str
    estat: EstatFeina
    pas: str
    origen: OrigenFeina
    referencia: str
    titol: str | None = None
    # L'identificador del mitjà a `media/`. Serà també el de la lliçó quan B-14 la
    # munti; fins llavors `id_llico` és buit perquè encara no existeix cap lliçó.
    id_mitja: str | None = None
    id_llico: str | None = None
    mitja_url: str | None = None
    durada: float | None = None
    nomes_audio: bool | None = None
    error: ErrorFeina | None = None
    creada_el: str
    segments_parcials: list[Segment] = Field(default_factory=list)
    trossos_fets: int = 0
    trossos_total: int = 0
    fases_completades: list[str] = Field(default_factory=list)
    actualitzada_el: str


def _resposta(feina: feines.Feina) -> EstatDeLaFeina:
    error = (
        ErrorFeina(codi=feina.codi_error, missatge=feina.missatge_error)
        if feina.codi_error and feina.missatge_error
        else None
    )
    return EstatDeLaFeina(
        id_feina=feina.id,
        estat=feina.estat,
        pas=feina.pas,
        origen=feina.origen,
        referencia=feina.referencia,
        titol=feina.titol,
        id_mitja=feina.id_mitja,
        id_llico=feina.id_llico,
        mitja_url=feina.mitja_url,
        durada=feina.durada,
        nomes_audio=feina.nomes_audio,
        error=error,
        creada_el=feina.creada_el,
        segments_parcials=feina.segments_parcials,
        trossos_fets=feina.trossos_fets,
        trossos_total=feina.trossos_total,
        fases_completades=feina.fases_completades,
        actualitzada_el=feina.actualitzada_el,
    )


def _mala_peticio(missatge: str) -> HTTPException:
    """Sempre `detail` com a text i en català: és el que pinta el formulari."""
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=missatge)


def _sense_magatzem(error: ErrorMagatzem) -> HTTPException:
    """503 i prou: les feines s'apaguen, la resta de l'API no se n'assabenta."""
    print(f"[feines] Magatzem inaccessible: {error.detall}")
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.missatge
    )


async def _llegeix_enllac(peticio: Request) -> tuple[OrigenFeina, str, str, None]:
    try:
        cos = await peticio.json()
    except Exception as error:  # noqa: BLE001 — cos il·legible, no cal distingir
        raise _mala_peticio(
            "No hem entès la petició. Envia l'enllaç del vídeo o puja el fitxer."
        ) from error

    url = cos.get("url") if isinstance(cos, dict) else None
    if not isinstance(url, str) or not url.strip():
        raise _mala_peticio("Falta l'enllaç del vídeo.")

    url = url.strip()
    if not url.lower().startswith(("http://", "https://")):
        raise _mala_peticio(
            "Això no sembla un enllaç. Ha de començar per http:// o https://."
        )
    if len(url) > 2000:
        raise _mala_peticio("L'enllaç és massa llarg.")

    return OrigenFeina.ENLLAC, url, feines.empremta_enllac(url), None


async def _llegeix_fitxer(peticio: Request) -> tuple[OrigenFeina, str, str, bytes]:
    formulari = await peticio.form()
    try:
        pujat = formulari.get("fitxer")
        if not isinstance(pujat, UploadFile):
            raise _mala_peticio("No hi ha cap fitxer a la petició.")

        nom = pujat.filename or "video"
        extensio = ("." + nom.rsplit(".", 1)[-1].lower()) if "." in nom else ""
        if extensio not in SUPPORTED_EXT:
            raise _mala_peticio(
                f"No sabem obrir fitxers {extensio or 'sense extensió'}. "
                "Prova amb mp4, mkv, mov, webm o mp3."
            )

        dades = await pujat.read()
    finally:
        await formulari.close()

    if not dades:
        raise _mala_peticio("El fitxer és buit.")
    if len(dades) > MAX_UPLOAD_BYTES:
        raise _mala_peticio(
            f"El fitxer fa {len(dades) / 1_048_576:,.0f} MB i el màxim és "
            f"{MIDA_MAXIMA_MB:,.0f} MB."
        )

    return OrigenFeina.FITXER, nom, feines.empremta_fitxer(dades), dades


@encaminador.post("", response_model=RespostaFeina, status_code=status.HTTP_202_ACCEPTED)
@encaminador.post(
    "/",
    response_model=RespostaFeina,
    status_code=status.HTTP_202_ACCEPTED,
    include_in_schema=False,
)
async def crea_feina(peticio: Request, tasques: BackgroundTasks) -> RespostaFeina:
    """Engega la preparació d'un vídeo i torna l'identificador per sondejar-la.

    Dues formes per al mateix endpoint: `{"url": "..."}` en JSON, o el camp `fitxer`
    en `multipart/form-data`. El tipus de contingut decideix, i el frontend no ha de
    saber que per dins són dues fonts diferents.
    """
    tipus = (peticio.headers.get("content-type") or "").lower()
    if tipus.startswith("multipart/form-data"):
        origen, referencia, empremta, dades = await _llegeix_fitxer(peticio)
    else:
        origen, referencia, empremta, dades = await _llegeix_enllac(peticio)

    try:
        feina, cal_engegar = feines.crea_o_recupera(origen, referencia, empremta)
    except feines.ErrorCuaPlena as error:
        raise HTTPException(status_code=429, detail=error.missatge) from error
    except ErrorMagatzem as error:
        raise _sense_magatzem(error) from error

    # Només s'engega quan la feina és nova o havia fallat. Això és el que fa que el
    # doble enviament de React en desenvolupament (StrictMode) no baixi res dues
    # vegades: el segon `POST` troba la mateixa empremta i torna el mateix id.
    if cal_engegar:
        tasques.add_task(feines.executa_feina, feina.id, dades)

    return RespostaFeina(id_feina=feina.id)


@encaminador.get("/{id_feina}", response_model=EstatDeLaFeina)
def obte_estat(id_feina: str) -> EstatDeLaFeina:
    try:
        feina = feines.obte_feina(id_feina)
    except ErrorMagatzem as error:
        raise _sense_magatzem(error) from error

    if feina is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aquesta preparació no existeix o ja s'ha esborrat.",
        )
    return _resposta(feina)
