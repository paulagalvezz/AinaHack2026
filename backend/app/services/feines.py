"""Magatzem i execució de les feines de «porta el teu vídeo» — B-12.

Una **feina** és el que passa entre que l'usuari enganxa una URL o puja un fitxer i
que el mitjà és a `media/`, reproduïble i amb peticions per rang. Aquí hi ha les dues
meitats: on es desa l'estat (SQLite) i què fa la feina (baixar o rebre, normalitzar i
copiar).

Dues regles que manen sobre la forma d'aquest fitxer:

* **L'estat va a disc, mai a memòria.** `uvicorn --reload` reinicia el procés i es
  menja qualsevol feina a mitges (CLAUDE.md §6, fricció 3). Per això també hi ha
  `recupera_interrompudes()`: una feina que el reinici ha tallat ha de quedar
  explicada en català, no girant per sempre.
* **Una empremta, una feina.** El mateix enllaç o el mateix fitxer tornen sempre la
  feina que ja existeix. Això és la memòria cau de B-16 i, de passada, el que fa que
  el doble `POST` de React en desenvolupament (StrictMode) no baixi res dues vegades.

Des de B-15a la feina no s'atura amb el mitjà a `media/`: hi encadena la canonada
sencera i acaba amb la `Lliçó` desada i `id_llico` omplert, que és el que porta
l'usuari a `/llico/<id>` amb la transcripció sincronitzada. Les explicacions es
queden mandroses —es generen al clic, amb la seva memòria cau— i el prefetch per
davant del punt de reproducció és B-15b, que no entra aquí.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sqlite3
import sys
import threading
import traceback
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any

from app.contracte import Llico, Origen, Segment
from app.pipeline.ffmpeg_eines import ErrorFfmpeg
from app.pipeline.magatzem import desa_llico, llegeix_llico
from app.pipeline import magatzem
from app.services import transcripcions
from app.services.validation import DATA_DIR, SourceError, comprova_idioma
from app.sources import (
    ErrorFont,
    MitjaPreparat,
    download,
    extract_video_id,
    ingest_bytes,
    prepara_fitxer_local,
)

ARREL_REPO = Path(__file__).resolve().parents[3]
CARPETA_DADES = ARREL_REPO / "data"
CARPETA_MITJANS = ARREL_REPO / "media"
CARPETA_TREBALL = CARPETA_MITJANS / "_treball"

# El que la canonada no pot deduir d'un vídeo que porta algú. No s'inventa ni es
# demana a cap model: són valors per defecte honestos i es veuen tal qual a la
# targeta del catàleg.
TEMATICA_PORTADA = "Portat per tu"
NIVELL_DESCONEGUT = "Sense nivell"
LLICENCIA_ENLLAC = (
    "Vídeo portat per qui fa servir l'aplicació. Els drets són de qui el va publicar; "
    "aquí només se'n fa un ús personal d'aprenentatge."
)
LLICENCIA_FITXER = (
    "Fitxer pujat per qui fa servir l'aplicació. Els drets són de qui el va crear; "
    "aquí només se'n fa un ús personal d'aprenentatge."
)


class EstatFeina(StrEnum):
    """Els estats de B-12, amb el d'escoltar que hi afegeix B-15a.

    La llista no és tancada per al frontend: la pantalla d'espera llegeix `pas`, que
    és text, i per això afegir-n'hi un no trenca res.
    """

    ENCUADA = "encuada"
    DESCARREGANT = "descarregant"
    PREPARANT = "preparant"
    TRANSCRIVINT = "transcrivint"
    ESCOLTANT = "escoltant"
    ENTENENT = "entenent"
    ENLLESTIDA = "enllestida"
    FALLADA = "fallada"


class OrigenFeina(StrEnum):
    ENLLAC = "enllac"
    FITXER = "fitxer"


ESTATS_TERMINALS = frozenset({EstatFeina.ENLLESTIDA, EstatFeina.FALLADA})

# El text que llegeix la pantalla d'espera. Viu aquí, no al frontend, perquè B-14 el
# pugui afinar per pas sense tocar React.
PASSOS: dict[EstatFeina, str] = {
    EstatFeina.ENCUADA: "A la cua, a punt de començar.",
    EstatFeina.DESCARREGANT: "Baixant el vídeo…",
    EstatFeina.PREPARANT: "Preparant el vídeo perquè es pugui reproduir…",
    EstatFeina.TRANSCRIVINT: "Escoltant el vídeo i escrivint la transcripció…",
    EstatFeina.ESCOLTANT: "Escoltant el vídeo i escrivint la transcripció…",
    EstatFeina.ENTENENT: "Entenent les frases i ordenant la transcripció…",
    EstatFeina.ENLLESTIDA: "La lliçó ja és a punt.",
    EstatFeina.FALLADA: "No s'ha pogut preparar el vídeo.",
}

PAS_REBENT_FITXER = "Comprovant i convertint el fitxer…"
PAS_JA_FETA = "Aquest vídeo ja estava preparat."
# Si la transcripció cau, el vídeo ja baixat no es llença: la feina acaba bé i es
# diu clar què falta. El catàleg i la resta de lliçons no se n'assabenten.
PAS_SENSE_TRANSCRIPCIO = (
    "El vídeo ja es pot reproduir, però no n'hem pogut fer la transcripció. "
    "Torna-ho a provar d'aquí una estona."
)

MISSATGE_INTERROMPUDA = (
    "La preparació s'ha interromput perquè el servidor s'ha reiniciat. "
    "Torna-ho a enviar i continuem."
)
MISSATGE_DESCONEGUT = (
    "Hi ha hagut un problema inesperat preparant aquest vídeo. "
    "Torna-ho a provar o puja el fitxer directament."
)


# ---------------------------------------------------------------------------
# base de dades
# ---------------------------------------------------------------------------

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS feines (
    id              TEXT PRIMARY KEY,
    origen          TEXT NOT NULL,
    referencia      TEXT NOT NULL,
    empremta        TEXT NOT NULL UNIQUE,
    estat           TEXT NOT NULL,
    pas             TEXT NOT NULL DEFAULT '',
    codi_error      TEXT,
    missatge_error  TEXT,
    id_mitja        TEXT,
    id_llico        TEXT,
    titol           TEXT,
    mitja_url       TEXT,
    durada          REAL,
    nomes_audio     INTEGER,
    creada_el       TEXT NOT NULL,
    actualitzada_el TEXT NOT NULL
);
"""

class ErrorMagatzem(Exception):
    """La base de dades de les feines no respon.

    Existeix perquè una fallada del magatzem **només** pugui apagar les feines. El
    catàleg precalculat és la xarxa de seguretat (CLAUDE.md §4, decisió 3): si el
    bloc B el pot tombar, la xarxa de seguretat ja no existeix. Mateix reflex que
    `downloader.py` amb la falta de yt-dlp: l'error es fabrica al punt d'ús, mai a
    l'import.
    """

    codi = "MAGATZEM_CAIGUT"
    missatge = (
        "Ara mateix no podem preparar vídeos nous: el registre de feines no respon. "
        "Mentrestant tens tot el catàleg a punt."
    )

    def __init__(self, detall: str = "") -> None:
        super().__init__(f"[{self.codi}] {self.missatge}")
        self.detall = detall


# `AINAHACK_BD_FEINES` permet apuntar la base de dades a una altra banda sense tocar
# codi: va bé per a les proves i per comprovar que, amb el magatzem caigut, la resta
# de l'API segueix dempeus.
# Segons que s'espera una base de dades ocupada abans de rendir-se. Curt a posta: la
# pantalla d'espera pregunta cada 2 s, i un magatzem encallat ha de donar el 503
# explicat de seguida, no deixar la petició penjada mig minut i amuntegar-ne més.
ESPERA_BD_S = 5.0
MAX_FEINES_PENDENTS = 8
MAX_FEINES_SIMULTANIES = 1
_torns = threading.Semaphore(MAX_FEINES_SIMULTANIES)
FASES = ["descarregant", "escoltant", "entenent", "preparant"]


class ErrorCuaPlena(Exception):
    missatge = "Ara mateix la cua és plena. Torna-ho a provar d’aquí una estona o explora el catàleg."


_ruta_bd: Path = Path(os.environ.get("AINAHACK_BD_FEINES") or (CARPETA_DADES / "feines.sqlite"))
_preparades: set[str] = set()
_preparacio_bd = threading.Lock()
_recuperacio_provada = False


def ruta_base_dades() -> Path:
    return _ruta_bd


def usa_base_dades(ruta: Path) -> None:
    """Canvia on viu la base de dades. Per a les proves, sobretot."""
    global _ruta_bd, _recuperacio_provada
    _ruta_bd = Path(ruta)
    _preparades.discard(str(_ruta_bd))
    # La neteja de les feines interrompudes es fa sola la primera vegada que algú
    # toca el magatzem; aquí només es torna a armar.
    _recuperacio_provada = False


def _ara() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connexio() -> sqlite3.Connection:
    """Una connexió nova per operació: la feina de fons viu en un altre fil.

    `isolation_level=None` perquè les transaccions les obrim nosaltres amb
    `BEGIN IMMEDIATE` quan cal que ningú s'hi fiqui pel mig.

    Qualsevol fallada de SQLite surt d'aquí com a `ErrorMagatzem`, mai com a
    `sqlite3.OperationalError` crua: qui crida ha de poder explicar-ho en català i
    seguir servint la resta.
    """
    try:
        _ruta_bd.parent.mkdir(parents=True, exist_ok=True)
        connexio = sqlite3.connect(_ruta_bd, timeout=ESPERA_BD_S, isolation_level=None)
        connexio.row_factory = sqlite3.Row
        with _preparacio_bd:
            if str(_ruta_bd) not in _preparades:
                _prova_wal(connexio)
                connexio.executescript(_ESQUEMA)
                # Migració additiva: preserva totes les feines de la BD de B-12.
                columnes = {fila[1] for fila in connexio.execute("PRAGMA table_info(feines)")}
                noves_columnes = {
                    "segments_parcials": "TEXT NOT NULL DEFAULT '[]'",
                    "trossos_fets": "INTEGER NOT NULL DEFAULT 0",
                    "trossos_total": "INTEGER NOT NULL DEFAULT 0",
                    "fases_completades": "TEXT NOT NULL DEFAULT '[]'",
                }
                for nom, tipus in noves_columnes.items():
                    if nom not in columnes:
                        connexio.execute(f"ALTER TABLE feines ADD COLUMN {nom} {tipus}")
                _preparades.add(str(_ruta_bd))
        return connexio
    except (sqlite3.Error, OSError) as error:
        raise ErrorMagatzem(f"{_ruta_bd}: {error}") from error


@contextmanager
def _obre() -> Iterator[sqlite3.Connection]:
    """Obre, tanca i tradueix: cap `sqlite3.Error` surt viu d'aquí.

    Embolicar només `sqlite3.connect()` no n'hi havia prou. Una base de dades
    bloquejada per un altre procés connecta bé i peta a la **consulta**, i aleshores
    l'`OperationalError` arribava crua a FastAPI i sortia un 500 en anglès en comptes
    del 503 explicat. Tot el bloc ha d'estar cobert.
    """
    connexio = _connexio()
    try:
        yield connexio
    except sqlite3.Error as error:
        raise ErrorMagatzem(f"{_ruta_bd}: {error}") from error
    finally:
        connexio.close()


def _prova_wal(connexio: sqlite3.Connection) -> None:
    """Demana el mode WAL, i si no pot ser, tant se val.

    WAL va bé perquè el fil de la feina escriu mentre el sondeig del navegador
    llegeix, però **canviar de mode no respecta el temps d'espera per ocupació**:
    amb una altra connexió oberta —un `uvicorn --reload` recarregant, una feina de
    fons a mitges— torna `database is locked` a l'instant. Això va tombar l'API
    sencera una vegada. Si ja hi és, no cal tocar-ho; i si falla, el mode per
    defecte també funciona, només va una mica més just.
    """
    try:
        mode = connexio.execute("PRAGMA journal_mode").fetchone()
        if mode is not None and str(mode[0]).lower() == "wal":
            return
        connexio.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error as error:
        print(f"[feines] No s'ha pogut activar el mode WAL, se segueix igualment: {error}")


def _assegura_recuperacio() -> None:
    """Tanca les feines interrompudes el primer cop que algú toca el magatzem.

    Peresós a propòsit: fer-ho a l'import del router vol dir que un `sqlite3` enfadat
    s'emporta `app.main` sencer i amb ell el catàleg. Aquí, com a molt, s'emporta la
    petició que l'ha despertat.

    Es prova **una sola vegada per procés**, passi el que passi: si el primer intent
    falla i el segon arribés més tard, podria trobar-se feines d'aquest mateix procés
    treballant i matar-les. Val més deixar-ho per al pròxim arrencada.
    """
    global _recuperacio_provada
    if _recuperacio_provada:
        return
    _recuperacio_provada = True
    try:
        tancades = recupera_interrompudes()
        if tancades:
            print(f"[feines] {tancades} feines interrompudes tancades en arrencar.")
    except ErrorMagatzem as error:
        print(f"[feines] No s'han pogut tancar les feines interrompudes: {error.detall}")


# ---------------------------------------------------------------------------
# el registre
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Feina:
    id: str
    origen: OrigenFeina
    referencia: str
    estat: EstatFeina
    pas: str
    creada_el: str
    actualitzada_el: str
    codi_error: str | None = None
    missatge_error: str | None = None
    id_mitja: str | None = None
    id_llico: str | None = None
    titol: str | None = None
    mitja_url: str | None = None
    durada: float | None = None
    nomes_audio: bool | None = None

    segments_parcials: list[dict[str, Any]] = field(default_factory=list)
    trossos_fets: int = 0
    trossos_total: int = 0
    fases_completades: list[str] = field(default_factory=list)

    def com_a_diccionari(self) -> dict[str, Any]:
        return asdict(self)


def _des_de_fila(fila: sqlite3.Row) -> Feina:
    nomes_audio = fila["nomes_audio"]
    return Feina(
        segments_parcials=json.loads(fila["segments_parcials"]),
        trossos_fets=fila["trossos_fets"],
        trossos_total=fila["trossos_total"],
        fases_completades=json.loads(fila["fases_completades"]),
        id=fila["id"],
        origen=OrigenFeina(fila["origen"]),
        referencia=fila["referencia"],
        estat=EstatFeina(fila["estat"]),
        pas=fila["pas"],
        creada_el=fila["creada_el"],
        actualitzada_el=fila["actualitzada_el"],
        codi_error=fila["codi_error"],
        missatge_error=fila["missatge_error"],
        id_mitja=fila["id_mitja"],
        id_llico=fila["id_llico"],
        titol=fila["titol"],
        mitja_url=fila["mitja_url"],
        durada=fila["durada"],
        nomes_audio=None if nomes_audio is None else bool(nomes_audio),
    )


def empremta_enllac(url: str) -> str:
    """Dos enllaços del mateix vídeo han de ser la mateixa feina.

    `youtu.be/X` i `youtube.com/watch?v=X&t=30` porten al mateix lloc, i amb
    l'identificador del vídeo n'hi ha prou per saber-ho sense tocar la xarxa. Quan no
    se'n pot treure cap (enllaços curts de TikTok, per exemple) ens quedem amb l'URL
    tal qual: perdre una deduplicació és molt menys greu que ajuntar dos vídeos.
    """
    identificador = extract_video_id(url)
    return f"enllac:{identificador}" if identificador else f"enllac:{url.strip()}"


def empremta_fitxer(dades: bytes) -> str:
    """El mateix contingut és la mateixa feina, encara que el fitxer es digui diferent.

    És exactament l'identificador que `uploader.file_id()` calcula del fitxer ja desat,
    així que l'empremta de la feina i la de la memòria cau no es poden separar mai.
    """
    return f"fitxer:up_{hashlib.sha256(dades).hexdigest()[:11]}"


def crea_o_recupera(
    origen: OrigenFeina, referencia: str, empremta: str
) -> tuple[Feina, bool]:
    """Retorna la feina d'aquesta empremta i si cal engegar-la.

    Tres casos, i tots tres surten d'una sola transacció perquè dos `POST` alhora
    —el doble enviament de React en desenvolupament— no puguin crear dues feines:

    * no existeix → se'n crea una i cal engegar-la;
    * existeix i encara treballa o ja té la lliçó → es torna tal qual, sense engegar
      res (ni dues baixades del mateix vídeo, ni dues transcripcions);
    * existeix i havia fallat → es reinicia i es torna a engegar, que és el que
      espera qui torna a prémer el botó.

    Una feina enllestida **sense lliçó** compta com a pendent: el mitjà hi és però la
    transcripció no, i tornar a enviar l'enllaç ha de reprendre-la. La baixada ja és
    a la memòria cau, així que reprendre-la no costa res (B-15a).
    """
    _assegura_recuperacio()
    ara = _ara()
    with _obre() as connexio:
        connexio.execute("BEGIN IMMEDIATE")
        try:
            fila = connexio.execute(
                "SELECT * FROM feines WHERE empremta = ?", (empremta,)
            ).fetchone()

            cal_admetre = fila is None or fila["estat"] == "fallada" or (
                fila["estat"] == "enllestida" and not fila["id_llico"]
            )
            if cal_admetre:
                ocupades = connexio.execute(
                    "SELECT COUNT(*) FROM feines WHERE estat NOT IN ('enllestida', 'fallada')"
                ).fetchone()[0]
                if ocupades >= MAX_FEINES_PENDENTS:
                    raise ErrorCuaPlena()
            if fila is None:
                id_feina = uuid.uuid4().hex[:12]
                connexio.execute(
                    "INSERT INTO feines (id, origen, referencia, empremta, estat, pas,"
                    " creada_el, actualitzada_el) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        id_feina,
                        str(origen),
                        referencia,
                        empremta,
                        str(EstatFeina.ENCUADA),
                        PASSOS[EstatFeina.ENCUADA],
                        ara,
                        ara,
                    ),
                )
                cal_engegar = True
            else:
                id_feina = fila["id"]
                estat_anterior = EstatFeina(fila["estat"])
                cal_engegar = estat_anterior is EstatFeina.FALLADA or (
                    estat_anterior is EstatFeina.ENLLESTIDA and not fila["id_llico"]
                )
                if cal_engegar:
                    connexio.execute(
                        "UPDATE feines SET estat = ?, pas = ?, codi_error = NULL,"
                        " missatge_error = NULL, fases_completades = '[]', segments_parcials = '[]',"
                        " trossos_fets = 0, trossos_total = 0, id_llico = NULL, id_mitja = NULL,"
                        " mitja_url = NULL, titol = NULL, durada = NULL, nomes_audio = NULL,"
                        " referencia = ?, actualitzada_el = ?"
                        " WHERE id = ?",
                        (
                            str(EstatFeina.ENCUADA),
                            PASSOS[EstatFeina.ENCUADA],
                            referencia,
                            ara,
                            id_feina,
                        ),
                    )

            fila = connexio.execute(
                "SELECT * FROM feines WHERE id = ?", (id_feina,)
            ).fetchone()
            connexio.execute("COMMIT")
        except Exception:
            try:
                connexio.execute("ROLLBACK")
            except sqlite3.Error:
                pass  # si ni desfer-ho es pot, mana l'error original
            raise

    return _des_de_fila(fila), cal_engegar


def obte_feina(id_feina: str) -> Feina | None:
    _assegura_recuperacio()
    with _obre() as connexio:
        fila = connexio.execute(
            "SELECT * FROM feines WHERE id = ?", (id_feina,)
        ).fetchone()
    return None if fila is None else _des_de_fila(fila)


def _actualitza(id_feina: str, camps: dict[str, Any]) -> None:
    camps = {**camps, "actualitzada_el": _ara()}
    assignacions = ", ".join(f"{nom} = ?" for nom in camps)
    with _obre() as connexio:
        connexio.execute(
            f"UPDATE feines SET {assignacions} WHERE id = ?",
            (*camps.values(), id_feina),
        )


def marca_estat(id_feina: str, estat: EstatFeina, pas: str | None = None) -> None:
    camps: dict[str, Any] = {"estat": str(estat), "pas": pas or PASSOS[estat]}
    if str(estat) in FASES:
        camps["fases_completades"] = json.dumps(FASES[:FASES.index(str(estat))])
    _actualitza(id_feina, camps)


def desa_progres(id_feina: str, segments: list[Segment], fets: int, total: int) -> None:
    _actualitza(id_feina, {
        "segments_parcials": json.dumps(
            [segment.model_dump() for segment in segments], ensure_ascii=False
        ),
        "trossos_fets": fets,
        "trossos_total": total,
    })


def marca_fallada(id_feina: str, codi: str, missatge: str) -> None:
    """El missatge ja ve en català de `SourceError`; aquí no se'n fabrica cap."""
    _actualitza(
        id_feina,
        {
            "estat": str(EstatFeina.FALLADA),
            "pas": PASSOS[EstatFeina.FALLADA],
            "codi_error": codi,
            "missatge_error": missatge,
        },
    )


def marca_enllestida(
    id_feina: str,
    *,
    id_mitja: str,
    titol: str,
    mitja_url: str,
    durada: float,
    nomes_audio: bool,
    id_llico: str | None = None,
    pas: str | None = None,
) -> None:
    """Tanca la feina. `id_llico` buit vol dir mitjà a punt però sense lliçó."""
    _actualitza(
        id_feina,
        {
            "estat": str(EstatFeina.ENLLESTIDA),
            "pas": pas or PASSOS[EstatFeina.ENLLESTIDA],
            "codi_error": None,
            "missatge_error": None,
            **({"fases_completades": json.dumps(FASES)} if id_llico else {}),
            "id_llico": id_llico,
            "id_mitja": id_mitja,
            "titol": titol,
            "mitja_url": mitja_url,
            "durada": durada,
            "nomes_audio": int(nomes_audio),
        },
    )


def recupera_interrompudes() -> int:
    """Tanca les feines que el reinici del servidor ha deixat a mitges.

    Les tasques de fons moren amb el procés (CLAUDE.md §6, fricció 3). Una feina que
    es va quedar baixant no es reprendrà sola, i deixar-la girant per sempre a la
    pantalla d'espera és pitjor que dir-ho: queda com a fallada amb el motiu, i
    tornar-la a enviar la reinicia.
    """
    with _obre() as connexio:
        cursor = connexio.execute(
            "UPDATE feines SET estat = ?, pas = ?, codi_error = ?, missatge_error = ?,"
            " actualitzada_el = ? WHERE estat NOT IN (?, ?)",
            (
                str(EstatFeina.FALLADA),
                PASSOS[EstatFeina.FALLADA],
                "INTERROMPUDA",
                MISSATGE_INTERROMPUDA,
                _ara(),
                str(EstatFeina.ENLLESTIDA),
                str(EstatFeina.FALLADA),
            ),
        )
        return cursor.rowcount or 0


# ---------------------------------------------------------------------------
# la feina de fons
# ---------------------------------------------------------------------------


async def executa_feina(id_feina: str, dades_fitxer: bytes | None = None) -> None:
    """Porta la feina fins que el mitjà és a `media/`.

    ⚠️ **Tot el pes va a `asyncio.to_thread`.** `download()`, `ingest_bytes()` i
    ffmpeg són síncrons i bloquejants, i la canonada que hi entrarà a B-14 crida
    `asyncio.run()` per dins: cridar-la des d'una funció `async` peta amb
    «asyncio.run() cannot be called from a running event loop». Dins d'un fil, no.
    """
    try:
        await asyncio.to_thread(_treballa_amb_torn, id_feina, dades_fitxer)
    except SourceError as error:
        # El codi i el missatge en català els dona la font: aquí no es reescriuen.
        _apunta_fallada(id_feina, error.code, error.message)
    except (ErrorFont, ErrorFfmpeg) as error:
        _apunta_fallada(id_feina, "MITJA_NO_VALID", str(error))
    except ErrorMagatzem as error:
        # Sense magatzem no hi ha on apuntar-ho: queda al registre del servidor i la
        # pantalla d'espera ho veurà com un error de consulta, també en català.
        print(f"[feines] El magatzem no respon mentre treballava {id_feina}: {error.detall}")
    except Exception:  # noqa: BLE001 — una feina caiguda no pot tombar el servidor
        print(f"[feines] Fallada inesperada a la feina {id_feina}:\n{traceback.format_exc()}")
        _apunta_fallada(id_feina, "DESCONEGUT", MISSATGE_DESCONEGUT)


def _treballa_amb_torn(id_feina: str, dades_fitxer: bytes | None) -> None:
    # La cua queda a SQLite i només un vídeo pot usar ffmpeg/Whisper alhora.
    with _torns:
        _treballa(id_feina, dades_fitxer)


def _registra(missatge: str) -> None:
    """Escriu al registre sense que la consola pugui tombar la canonada.

    A Windows la consola és cp1252, i tant el resum de la canonada (que porta
    fletxes) com el text que torna Whisper (que pot portar de tot) hi caben
    malament: un `print` d'això llença `UnicodeEncodeError` **després** d'haver
    pagat les crides, i la lliçó es perd sencera. Ja va passar a `precalcula.py`;
    aquí no pot tornar a passar.
    """
    flux = sys.stdout
    if flux is None:
        return
    codificacio = getattr(flux, "encoding", None) or "utf-8"
    try:
        flux.write(
            missatge.encode(codificacio, "replace").decode(codificacio, "replace") + "\n"
        )
    except Exception:  # noqa: BLE001 — el registre mai no pot ser el que falla
        pass


def _apunta_fallada(id_feina: str, codi: str, missatge: str) -> None:
    """Desa la fallada, i si ni això es pot, que almenys quedi al registre."""
    try:
        marca_fallada(id_feina, codi, missatge)
    except ErrorMagatzem as error:
        print(
            f"[feines] No s'ha pogut desar la fallada de {id_feina} "
            f"({codi}): {error.detall}"
        )


def _neteja_restes(identificador: str) -> None:
    """Esborra els `.part` d'una baixada que un reinici va tallar.

    `downloader.cached_path()` busca `<id>.*` i no mira l'extensió: un `.part` a
    mitges es prendria per un vídeo ja baixat i acabaríem servint un fitxer trencat.
    """
    if not identificador or not DATA_DIR.is_dir():
        return
    for resta in DATA_DIR.glob(f"{identificador}.*"):
        if resta.suffix in {".part", ".ytdl", ".tmp"}:
            resta.unlink(missing_ok=True)


def _treballa(id_feina: str, dades_fitxer: bytes | None) -> None:
    """La part bloquejant, sempre dins d'un fil."""
    feina = obte_feina(id_feina)
    if feina is None:
        return

    if feina.origen is OrigenFeina.ENLLAC:
        marca_estat(id_feina, EstatFeina.DESCARREGANT)
        _neteja_restes(extract_video_id(feina.referencia) or "")
        resultat = download(feina.referencia)
        ruta_origen = resultat.path
        identificador = resultat.info.video_id
        titol = resultat.info.title
    else:
        if dades_fitxer is None:
            raise ErrorFont(
                "El fitxer no ha arribat sencer al servidor. Torna'l a pujar."
            )
        marca_estat(id_feina, EstatFeina.DESCARREGANT, PAS_REBENT_FITXER)
        pujada = ingest_bytes(dades_fitxer, feina.referencia)
        ruta_origen = pujada.path
        identificador = pujada.info.video_id
        titol = pujada.info.title

    # El mitjà ha d'acabar a `media/`, que és el que el servidor serveix amb
    # StaticFiles i per tant amb peticions per rang. Sense rang no hi ha salt dins
    # del vídeo, i el salt és mig producte (CLAUDE.md §6, fricció 1).
    mitja = prepara_fitxer_local(
        ruta_origen,
        identificador=identificador,
        titol=titol,
        carpeta_mitjans=CARPETA_MITJANS,
    )

    # B-15a: el mitjà sol no és res. La feina no s'acaba fins que hi ha `Lliçó`, que
    # és el que fa que l'usuari surti a `/llico/<id>` amb la transcripció
    # sincronitzada, el clic a la paraula i tota la resta del bloc A.
    llico, pas = _assegura_llico(id_feina, feina, mitja)

    marca_enllestida(
        id_feina,
        id_mitja=mitja.id,
        titol=llico.titol if llico else mitja.titol,
        mitja_url=mitja.mitja_url,
        durada=mitja.durada,
        nomes_audio=mitja.nomes_audio,
        id_llico=llico.id if llico else None,
        pas=pas,
    )


def _assegura_llico(
    id_feina: str, feina: Feina, mitja: MitjaPreparat
) -> tuple[Llico | None, str | None]:
    """La `Lliçó` d'aquest mitjà: la que ja hi havia, o una de nova.

    **Processat un cop, guardat per sempre** (B-16): si la lliçó ja és al magatzem,
    aquí no es torna a tallar res ni es gasta cap crida a Whisper, encara que el
    servidor s'hagi reiniciat pel mig.

    Si la transcripció falla, la feina **no** es tira a terra: el vídeo ja baixat
    segueix sent reproduïble i es diu clar què falta. Val més mig camí explicat que
    perdre el que ja s'havia pagat.
    """
    ja_feta = llegeix_llico(mitja.id)
    if ja_feta is not None:
        _registra(f"[feines] La lliçó «{mitja.id}» ja estava feta: no es torna a transcriure.")
        return ja_feta, PAS_JA_FETA

    # La BD anterior ja pot tenir el vídeo amb l'ID original de YouTube mentre
    # la canonada normalitza el nom del fitxer. L'URL exacta els relaciona.
    per_enllac = feina.origen is OrigenFeina.ENLLAC
    base = Llico(
        id=mitja.id, titol=mitja.titol,
        origen=Origen.YOUTUBE if per_enllac else Origen.FITXER,
        llicencia=LLICENCIA_ENLLAC if per_enllac else LLICENCIA_FITXER,
        tematica=TEMATICA_PORTADA, nivell=NIVELL_DESCONEGUT,
        mitja_url=mitja.mitja_url, nomes_audio=mitja.nomes_audio,
        font_url=feina.referencia if per_enllac else None,
        durada=mitja.durada, segments=[],
    )
    try:
        recuperada = transcripcions.carrega(
            mitja.id, transcripcions.ruta_bd(magatzem.CARPETA_LLICONS), base,
        )
    except (sqlite3.Error, OSError, ValueError) as error:
        _registra(f"[feines] No s'ha pogut llegir la memòria cau de transcripcions: {error}")
    else:
        if recuperada is not None:
            desa_llico(recuperada)
            _registra(f"[feines] Transcripció de «{mitja.id}» recuperada de SQLite, sense Whisper.")
            return recuperada, PAS_JA_FETA

    # Dins de la funció i no a dalt: `main.py` importa aquest mòdul, i una canonada
    # que no es pugui importar s'emportaria el catàleg sencer, que és la xarxa de
    # seguretat de la demo (CLAUDE.md §4, decisió 3). Mateix reflex que `ad3f7c9`.
    from app.pipeline.muntatge import MetadadesLlico, construeix_llico

    marca_estat(id_feina, EstatFeina.ESCOLTANT, "Comprovant si es parla en català…")

    def comprova_mostra(mostra: str) -> None:
        comprova_idioma(mostra)
        marca_estat(id_feina, EstatFeina.ESCOLTANT)

    metadades = MetadadesLlico(
        id=mitja.id,
        titol=mitja.titol,
        # El contracte només té `youtube` i `fitxer` per al que no és catàleg: un
        # enllaç de TikTok també cau a `youtube`, que aquí vol dir «ve d'un enllaç».
        origen=Origen.YOUTUBE if per_enllac else Origen.FITXER,
        llicencia=LLICENCIA_ENLLAC if per_enllac else LLICENCIA_FITXER,
        tematica=TEMATICA_PORTADA,
        nivell=NIVELL_DESCONEGUT,
        mitja_url=mitja.mitja_url,
        nomes_audio=mitja.nomes_audio,
        font_url=feina.referencia if per_enllac else None,
    )

    try:
        llico = construeix_llico(
            mitja.ruta_mitja,
            metadades,
            CARPETA_TREBALL / mitja.id,
            informa=lambda text: _registra(f"[canonada {mitja.id}] {text}"),
            comprova_mostra=comprova_mostra,
            en_progres=lambda segments, fets, total: desa_progres(id_feina, segments, fets, total),
            en_entenent=lambda: marca_estat(id_feina, EstatFeina.ENTENENT),
        )
        if not llico.segments:
            raise SourceError(
                "NO_SPEECH",
                "No hem pogut transcriure cap frase. Prova amb un fragment on la veu se senti millor.",
            )
    except (SourceError, ErrorMagatzem):
        raise
    except Exception:  # noqa: BLE001 — cap fallada de la canonada val el vídeo baixat
        _registra(
            f"[feines] No s'ha pogut muntar la lliçó de {mitja.id}:\n"
            f"{traceback.format_exc()}"
        )
        return None, PAS_SENSE_TRANSCRIPCIO

    marca_estat(id_feina, EstatFeina.PREPARANT)
    if desa_llico(llico) is None:
        # Només falta si no s'ha pogut guardar ni a SQLite ni al JSON.
        return None, PAS_SENSE_TRANSCRIPCIO

    _registra(f"[feines] Lliçó «{llico.id}» desada amb {len(llico.segments)} segments.")
    return llico, None
