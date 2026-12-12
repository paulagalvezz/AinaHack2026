from __future__ import annotations

import re
import string
from typing import Any

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.routers import cataleg
from app.services import auth, idiomes, punts, usuaris

encaminador = APIRouter(prefix="/api", tags=["usuaris"])

MINIM_CONTRASENYA = 8
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_VORA = string.punctuation + string.whitespace + "«»“”‘’¡¿…·—–"


class Registre(BaseModel):
    nom: str
    email: str
    contrasenya: str
    idioma: str


class CanvisUsuari(BaseModel):
    nom: str | None = None
    idioma: str | None = None


class Login(BaseModel):
    email: str
    contrasenya: str


class Usuari(BaseModel):
    id: int
    nom: str
    email: str
    idioma: str


class Progres(BaseModel):
    segon: float = Field(allow_inf_nan=False)
    completat: bool = False


class Punts(BaseModel):
    xp: int
    espurnes: int


class RespostaProgres(BaseModel):
    segon: float
    completat: bool
    punts: Punts


class Paraula(BaseModel):
    id_llico: str
    segment: int
    paraula: str
    tipus: str | None = None
    traduccio: str | None = None
    definicio: str | None = None
    sinonim: str | None = None


class RespostaParaula(BaseModel):
    nova: bool
    punts: Punts


class EstatVideo(BaseModel):
    estat: str
    segon: float


class Resum(BaseModel):
    xp: int
    nivell: int
    xp_seguent_nivell: int
    espurnes: int
    ratxa: int
    paraules_noves: int
    videos: dict[str, EstatVideo]


def _error(codi_http: int, codi: str, missatge: str) -> HTTPException:
    return HTTPException(status_code=codi_http, detail={"codi": codi, "missatge": missatge})


def _invalid(missatge: str) -> HTTPException:
    return _error(422, "DADES_INVALIDES", missatge)


def _durada(id_llico: str) -> float:
    try:
        return cataleg.obte_llico(id_llico).durada
    except HTTPException as error:
        if error.status_code != status.HTTP_404_NOT_FOUND:
            raise
    raise _error(
        status.HTTP_404_NOT_FOUND,
        "LLICO_DESCONEGUDA",
        f"No existeix cap lliçó amb l'identificador «{id_llico}».",
    )


def _comprova_idioma(idioma: str) -> None:
    if not idiomes.es_suportat(idioma):
        raise _error(422, "IDIOMA_NO_SUPORTAT", "Aquest idioma no és a la llista de traduccions.")


def normalitza_paraula(paraula: str) -> str:
    return paraula.strip(_VORA).lower()


@encaminador.post("/auth/registre", response_model=Usuari, status_code=status.HTTP_201_CREATED)
def registre(dades: Registre, resposta: Response) -> dict[str, Any]:
    nom = dades.nom.strip()
    email = dades.email.strip().lower()
    if not nom:
        raise _invalid("Cal escriure un nom.")
    if not _EMAIL.fullmatch(email):
        raise _invalid("El correu no és vàlid.")
    if len(dades.contrasenya) < MINIM_CONTRASENYA:
        raise _invalid(f"La contrasenya ha de tenir almenys {MINIM_CONTRASENYA} caràcters.")
    _comprova_idioma(dades.idioma)
    sal = auth.nova_sal()
    usuari = usuaris.crea_usuari(
        nom, email, auth.hash_contrasenya(dades.contrasenya, sal), sal, dades.idioma
    )
    if usuari is None:
        raise _error(status.HTTP_409_CONFLICT, "EMAIL_REPETIT", "Aquest correu ja està registrat.")
    auth.obre_sessio(resposta, usuari["id"])
    return usuari


@encaminador.post("/auth/login", response_model=Usuari)
def login(dades: Login, resposta: Response) -> dict[str, Any]:
    fila = usuaris.per_email(dades.email.strip())
    if fila is None:
        auth.simula_verificacio(dades.contrasenya)
    if fila is None or not auth.verifica(dades.contrasenya, fila["sal"], fila["hash"]):
        raise _error(
            status.HTTP_401_UNAUTHORIZED, "CREDENCIALS", "Correu o contrasenya incorrectes."
        )
    auth.obre_sessio(resposta, fila["id"])
    return usuaris.publica(fila)


@encaminador.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(sessio: str | None = Cookie(default=None)) -> Response:
    resposta = Response(status_code=status.HTTP_204_NO_CONTENT)
    auth.tanca_sessio(resposta, sessio)
    return resposta


@encaminador.get("/auth/jo", response_model=Usuari)
def jo(usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> dict[str, Any]:
    return usuari


@encaminador.patch("/auth/jo", response_model=Usuari)
def actualitza_jo(
    dades: CanvisUsuari, usuari: dict[str, Any] = Depends(auth.usuari_actual)
) -> dict[str, Any]:
    canvis: dict[str, str] = {}
    if dades.nom is not None:
        if not dades.nom.strip():
            raise _invalid("Cal escriure un nom.")
        canvis["nom"] = dades.nom.strip()
    if dades.idioma is not None:
        _comprova_idioma(dades.idioma)
        canvis["idioma"] = dades.idioma
    return usuaris.actualitza_usuari(usuari["id"], canvis)


@encaminador.put("/progres/{id_llico}", response_model=RespostaProgres)
def desa_progres(
    id_llico: str, dades: Progres, usuari: dict[str, Any] = Depends(auth.usuari_actual)
) -> dict[str, Any]:
    segon = min(max(dades.segon, 0.0), _durada(id_llico))
    with usuaris.obre() as con:
        completat, primer_cop = usuaris.desa_progres(
            con, usuari["id"], id_llico, segon, dades.completat
        )
        guanyat = (
            punts.atorga(con, usuari["id"], punts.VIDEO_COMPLETAT, "video_completat", f"video:{id_llico}")
            if primer_cop
            else {"xp": 0, "espurnes": 0}
        )
    return {"segon": segon, "completat": completat, "punts": guanyat}


@encaminador.post("/paraules", response_model=RespostaParaula)
def desa_paraula(dades: Paraula, usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> dict[str, Any]:
    paraula = normalitza_paraula(dades.paraula)
    if not paraula:
        raise _invalid("Cal indicar una paraula.")
    _durada(dades.id_llico)
    with usuaris.obre() as con:
        nova = usuaris.desa_paraula(con, usuari["id"], {**dades.model_dump(), "paraula": paraula})
        guanyat = (
            punts.atorga(
                con, usuari["id"], punts.PARAULA_NOVA, "paraula_nova", f"paraula:{dades.id_llico}:{paraula}"
            )
            if nova
            else {"xp": 0, "espurnes": 0}
        )
    return {"nova": nova, "punts": guanyat}


@encaminador.get("/jo/resum", response_model=Resum)
def resum(usuari: dict[str, Any] = Depends(auth.usuari_actual)) -> dict[str, Any]:
    saldos = punts.saldos(usuari["id"])
    return {
        "xp": saldos["xp"],
        "nivell": punts.nivell(saldos["xp"]),
        "xp_seguent_nivell": punts.xp_seguent_nivell(saldos["xp"]),
        "espurnes": saldos["espurnes"],
        "ratxa": punts.ratxa(usuari["id"]),
        "paraules_noves": usuaris.compta_paraules(usuari["id"]),
        "videos": usuaris.progres_videos(usuari["id"]),
    }
