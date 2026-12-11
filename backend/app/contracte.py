"""Contracte `Lliçó`: l'única estructura que travessa tot el sistema.

Aquest fitxer és COMPARTIT I CONGELAT (CLAUDE.md §5 i §10). El catàleg, una URL de
YouTube i una pujada de fitxer produeixen el mateix objecte; el reproductor, el
qüestionari i la col·lecció només coneixen aquest objecte i mai no saben d'on ve.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Origen(StrEnum):
    CATALEG = "cataleg"
    YOUTUBE = "youtube"
    FITXER = "fitxer"


class Segment(BaseModel):
    """Una frase de la transcripció.

    Els temps surten del tall per silencis amb ffmpeg, no de Whisper: la transcripció
    arriba sense marques de temps (CLAUDE.md §4.1).
    """

    inici: float = Field(ge=0, description="Segons des de l'inici del mitjà")
    fi: float = Field(ge=0, description="Segons des de l'inici del mitjà")
    text: str


class Explicacio(BaseModel):
    """Explicació d'una paraula o d'una frase.

    `cita` hi és perquè exigim al model que l'explicació se sustenti en la frase del
    vídeo i la citi: és el control contra definicions inventades (CLAUDE.md §7).
    """

    terme: str
    que_vol_dir: str
    que_vol_dir_aqui: str
    sinonim_facil: str | None = None
    cita: str | None = None
    audio_normal_url: str | None = None
    audio_lent_url: str | None = None


class Opcio(BaseModel):
    """Una opció de resposta del qüestionari (bloc C, encara sense ús)."""

    text: str
    correcta: bool = False


class Pregunta(BaseModel):
    """Pregunta del qüestionari (bloc C, encara sense ús).

    `segon_resposta` és el punt del vídeo al qual es torna quan la resposta falla.
    """

    enunciat: str
    opcions: list[Opcio] = Field(default_factory=list)
    segon_resposta: float | None = None


class Llico(BaseModel):
    id: str
    titol: str
    origen: Origen
    font_url: str | None = None
    llicencia: str
    durada: float = Field(ge=0, description="Segons")
    tematica: str
    nivell: str
    mitja_url: str = Field(description="Ruta servida estàticament, p. ex. /media/<id>.mp4")
    nomes_audio: bool = False
    portada_url: str | None = None
    segments: list[Segment] = Field(default_factory=list)
    explicacions: list[Explicacio] = Field(default_factory=list)
    preguntes: list[Pregunta] = Field(default_factory=list)


class ResumLlico(BaseModel):
    """Només les metadades: el que necessita la graella del catàleg.

    La llista del catàleg no ha d'arrossegar segments ni explicacions de 20 lliçons.
    """

    id: str
    titol: str
    durada: float
    tematica: str
    nivell: str
    portada_url: str | None = None
    nomes_audio: bool = False
