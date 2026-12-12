"""Lògica de domini de l'explicació d'una paraula (A-5b i A-6).

Aquí es decideix què arriba a la targeta: es filtren les paraules buides, es valida
que la cita sigui literal, s'evita que els dos blocs diguin el mateix i es guarda el
resultat perquè el segon clic a la mateixa paraula no pagui cap crida.

El mòdul no sap res de FastAPI ni d'HTTP: el router hi posa els codis d'estat.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections import OrderedDict

from app.contracte import Explicacio
from app.llm.client_aina import ErrorModel, demana_alia
from app.llm.json_tolerant import ErrorJson, ExplicacioCrua, llegeix_explicacions
from app.llm.prompts import max_tokens_paraules, missatges_paraules

# ---------------------------------------------------------------------------
# Codis de resultat. Els errors (sense servei) els llença `ErrorModel`.
# ---------------------------------------------------------------------------

CODI_OK = "ok"
CODI_PARAULA_BUIDA = "paraula_buida"
CODI_RESPOSTA_ILLEGIBLE = "resposta_illegible"

# ---------------------------------------------------------------------------
# Paraules buides
# ---------------------------------------------------------------------------

# Articles, preposicions bàsiques, conjuncions i pronoms febles: no tenen significat
# propi, lliguen la frase. No s'hi gasta cap crida (CLAUDE.md §6) i la targeta s'omple
# a l'instant amb un text que no inventa res, perquè surt d'un vocabulari tancat
# (CLAUDE.md §11).
#
# La llista és curta a propòsit. Els verbs no hi són —«és», «ha», «van» s'expliquen—,
# i tampoc les preposicions i conjuncions que sí que tenen contingut per a qui aprèn:
# «sota», «entre», «durant», «però», «perquè», «mentre». La comparació es fa amb els
# accents posats: «es» (pronom) és buida, «és» (verb) no.
PARAULES_BUIDES: frozenset[str] = frozenset(
    """
    el la els les lo los l un una uns unes
    a al als de del dels d en amb per
    i o u ni que
    em et es ens us li hi ho me te se nos vos ne n s m t
    """.split()
)

_PUNTUACIO_VORA = " ,.;:!?¿¡«»\"'’“”()[]…·-"


def normalitza_paraula(paraula: str) -> str:
    """Forma canònica d'una paraula: sense puntuació a la vora, en minúscules."""
    return paraula.strip(_PUNTUACIO_VORA).casefold()


def es_paraula_buida(paraula: str) -> bool:
    net = normalitza_paraula(paraula)
    if not net:
        return True
    return net in PARAULES_BUIDES


def filtra_paraules_buides(paraules: list[str]) -> list[str]:
    """Les que val la pena preguntar al model, en ordre i sense repetits."""
    triades: list[str] = []
    vistes: set[str] = set()
    for paraula in paraules:
        clau = normalitza_paraula(paraula)
        if not clau or clau in vistes or es_paraula_buida(paraula):
            continue
        vistes.add(clau)
        triades.append(paraula)
    return triades


# ---------------------------------------------------------------------------
# Clau de cache
# ---------------------------------------------------------------------------


def clau_cache(id_llico: str, frase: str, paraula: str) -> str:
    """Lliçó + segment + paraula, determinista.

    El segment s'identifica per la seva frase: és el que arriba del navegador i és el
    que identifica el segment dins de la lliçó, vingui del catàleg o d'un enllaç que
    encara no és enlloc. La frase es resumeix per no arrossegar-la sencera, i els
    espais i les majúscules no compten perquè «Delicte» i «delicte» són el mateix clic.
    """
    resum = hashlib.sha1(" ".join(frase.split()).encode("utf-8")).hexdigest()[:16]
    return f"{id_llico}#{resum}#{normalitza_paraula(paraula)}"


_MIDA_CACHE = 2000
_memoria: OrderedDict[str, Explicacio] = OrderedDict()
_en_curs: dict[str, asyncio.Task[tuple[Explicacio, str]]] = {}


def _desa(clau: str, explicacio: Explicacio) -> None:
    _memoria[clau] = explicacio
    _memoria.move_to_end(clau)
    while len(_memoria) > _MIDA_CACHE:
        _memoria.popitem(last=False)


def buida_cache() -> None:
    """Només per a les proves."""
    _memoria.clear()


# ---------------------------------------------------------------------------
# La cita ha de ser literal
# ---------------------------------------------------------------------------

_COMETES = "«»\"'’‘“”„ \t\n\r"


def _compacta(text: str) -> tuple[str, list[int]]:
    """Text sense espais repetits i en minúscules, amb l'índex original de cada lletra."""
    sortida: list[str] = []
    posicions: list[int] = []
    espai_pendent = False
    for posicio, lletra in enumerate(text):
        if lletra.isspace():
            espai_pendent = bool(sortida)
            continue
        if espai_pendent:
            sortida.append(" ")
            posicions.append(posicio)
            espai_pendent = False
        sortida.append(lletra.casefold())
        posicions.append(posicio)
    return "".join(sortida), posicions


def valida_cita(cita: str | None, frase: str) -> str | None:
    """Torna el fragment **tal com surt a la frase**, o `None` si no hi és.

    És el control contra definicions inventades (CLAUDE.md §7): el model hi afegeix
    cometes baixes i de tant en tant reescriu la frase —mesurat: 5 cites literals de
    8—, i una cita reescrita és pitjor que cap cita. Si no és literal, `None`.
    """
    if not cita:
        return None

    net = cita.strip(_COMETES)
    if not net:
        return None

    if net in frase:
        return net

    # Mateix text amb una altra caixa o amb els espais col·locats d'una altra manera:
    # segueix sent literal, i el que es mostra surt de la frase, no del model.
    compacte_frase, posicions = _compacta(frase)
    compacta_cita, _ = _compacta(net)
    if not compacta_cita:
        return None

    inici = compacte_frase.find(compacta_cita)
    if inici == -1:
        return None

    fi = inici + len(compacta_cita) - 1
    return frase[posicions[inici] : posicions[fi] + 1]


# ---------------------------------------------------------------------------
# Els dos blocs no poden dir el mateix
# ---------------------------------------------------------------------------

_FINAL = " .;,:!?…"

# Quan el model col·lapsa «què vol dir» i «què vol dir aquí» en el mateix text, la
# targeta no pot pintar-lo dues vegades. Es resol aquí, al backend, perquè el
# contracte `Explicacio` no es toca i cap component de React se n'ha d'assabentar.
TEXT_SENSE_MATIS = "El model no hi ha vist cap matís diferent del significat general."


def _mateix_text(un: str, altre: str) -> bool:
    return un.strip().rstrip(_FINAL).casefold() == altre.strip().rstrip(_FINAL).casefold()


# ---------------------------------------------------------------------------
# Plantilla per defecte: honesta, mai inventada
# ---------------------------------------------------------------------------

_PLANTILLA_QUE_VOL_DIR = "No s'ha pogut generar l'explicació d'aquesta paraula."
_PLANTILLA_AQUI = "El servei de models ha respost, però la resposta no s'ha pogut llegir."


def plantilla_per_defecte(paraula: str) -> Explicacio:
    return Explicacio(
        terme=paraula,
        que_vol_dir=_PLANTILLA_QUE_VOL_DIR,
        que_vol_dir_aqui=_PLANTILLA_AQUI,
        sinonim_facil=None,
        cita=None,
    )


def explicacio_paraula_buida(paraula: str) -> Explicacio:
    return Explicacio(
        terme=paraula,
        que_vol_dir=(
            f"«{paraula}» és una paraula de servei: article, preposició, conjunció o "
            "pronom feble. No té significat propi; lliga les altres paraules de la frase."
        ),
        que_vol_dir_aqui=(
            "Aquí fa la mateixa feina: uneix les paraules del voltant. Prova de clicar "
            "una paraula amb contingut per veure'n l'explicació."
        ),
        sinonim_facil=None,
        cita=None,
    )


# ---------------------------------------------------------------------------
# Muntatge
# ---------------------------------------------------------------------------


def _tria(crues: list[ExplicacioCrua], paraula: str) -> ExplicacioCrua:
    objectiu = normalitza_paraula(paraula)
    for crua in crues:
        if normalitza_paraula(crua.terme) == objectiu:
            return crua
    return crues[0]


def munta_explicacio(crua: ExplicacioCrua, paraula: str, frase: str) -> Explicacio:
    """Resposta validada del model → contracte `Explicacio`."""
    aqui = crua.que_vol_dir_aqui
    if _mateix_text(crua.que_vol_dir, aqui):
        aqui = TEXT_SENSE_MATIS

    sinonim = (crua.sinonim_facil or "").strip(_COMETES) or None
    if sinonim and normalitza_paraula(sinonim) == normalitza_paraula(paraula):
        sinonim = None

    return Explicacio(
        # El terme el posem nosaltres: és el que ha clicat l'usuari, no el que el
        # model hagi decidit escriure.
        terme=paraula,
        que_vol_dir=crua.que_vol_dir,
        que_vol_dir_aqui=aqui,
        sinonim_facil=sinonim,
        cita=valida_cita(crua.cita, frase),
    )


# ---------------------------------------------------------------------------
# Orquestració
# ---------------------------------------------------------------------------


async def _genera(paraula: str, frase: str) -> tuple[Explicacio, str]:
    """Una crida, un reintent si el JSON no es deixa llegir, i després la plantilla."""
    maxim = max_tokens_paraules(1)

    for reintent in (False, True):
        text = await demana_alia(
            missatges_paraules([paraula], frase, reintent=reintent),
            max_tokens=maxim,
        )
        try:
            crues = llegeix_explicacions(text)
        except ErrorJson:
            continue
        return munta_explicacio(_tria(crues, paraula), paraula, frase), CODI_OK

    return plantilla_per_defecte(paraula), CODI_RESPOSTA_ILLEGIBLE


async def obte_explicacio(id_llico: str, paraula: str, frase: str) -> tuple[Explicacio, str]:
    """L'explicació d'una paraula dins d'una frase. Llença `ErrorModel` si no hi ha servei.

    Dos clics seguits a la mateixa paraula comparteixen la mateixa crida: la segona
    petició espera la que ja està en vol en lloc de fer-ne una altra. Només es desa
    el que ha sortit bé; així el botó «Torna-ho a provar» de la targeta serveix d'alguna cosa.
    """
    if es_paraula_buida(paraula):
        return explicacio_paraula_buida(paraula.strip(_PUNTUACIO_VORA) or paraula), CODI_PARAULA_BUIDA

    clau = clau_cache(id_llico, frase, paraula)
    desada = _memoria.get(clau)
    if desada is not None:
        _memoria.move_to_end(clau)
        return desada, CODI_OK

    tasca = _en_curs.get(clau)
    if tasca is None:
        tasca = asyncio.create_task(_genera(paraula, frase))
        _en_curs[clau] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(clau, None))

    # `shield`: si qui ha demanat primer tanca la pestanya, la crida ja pagada
    # s'acaba igualment i va a la cache.
    explicacio, codi = await asyncio.shield(tasca)
    if codi == CODI_OK:
        _desa(clau, explicacio)
    return explicacio, codi


__all__ = [
    "CODI_OK",
    "CODI_PARAULA_BUIDA",
    "CODI_RESPOSTA_ILLEGIBLE",
    "ErrorModel",
    "buida_cache",
    "clau_cache",
    "es_paraula_buida",
    "explicacio_paraula_buida",
    "filtra_paraules_buides",
    "munta_explicacio",
    "normalitza_paraula",
    "obte_explicacio",
    "plantilla_per_defecte",
    "valida_cita",
]
