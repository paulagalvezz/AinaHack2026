"""Lògica de domini de l'explicació d'una paraula (A-5b i A-6).

Aquí es decideix què arriba a la targeta: es filtren les paraules buides, es valida
que la cita sigui literal, s'evita que els dos blocs diguin el mateix i es guarda el
resultat perquè el segon clic a la mateixa paraula no pagui cap crida.

El mòdul no sap res de FastAPI ni d'HTTP: el router hi posa els codis d'estat.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import unicodedata
from collections import OrderedDict
from collections.abc import Callable, Coroutine
from difflib import SequenceMatcher

from app.contracte import Explicacio
from app.llm.client_aina import ErrorModel, demana_alia
from app.llm.json_tolerant import ErrorJson, ExplicacioCrua, llegeix_explicacions
from app.llm.prompts import (
    max_tokens_frase,
    max_tokens_paraules,
    missatges_frase,
    missatges_paraules,
)

registre = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Codis de resultat. Els errors (sense servei) els llença `ErrorModel`.
# ---------------------------------------------------------------------------

CODI_OK = "ok"
CODI_PARAULA_BUIDA = "paraula_buida"
CODI_RESPOSTA_ILLEGIBLE = "resposta_illegible"
CODI_FRASE_COPIADA = "frase_copiada"

# Que el model copiï la frase és un resultat estable, no una fallada passatgera: si no
# es desés, cada clic en aquella frase tornaria a pagar dues crides.
CODIS_DESABLES = frozenset({CODI_OK, CODI_FRASE_COPIADA})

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


def clau_cache(id_llico: str, frase: str, paraula: str = "", *, mena: str = "paraula") -> str:
    """Lliçó + segment + (paraula o frase), determinista.

    El segment s'identifica per la seva frase: és el que arriba del navegador i és el
    que identifica el segment dins de la lliçó, vingui del catàleg o d'un enllaç que
    encara no és enlloc. La frase es resumeix per no arrossegar-la sencera, i els
    espais i les majúscules no compten perquè «Delicte» i «delicte» són el mateix clic.

    `mena` separa A-5 d'A-7: la paraula i la frase sencera del mateix segment són dues
    explicacions diferents i no poden compartir entrada.
    """
    resum = hashlib.sha1(" ".join(frase.split()).encode("utf-8")).hexdigest()[:16]
    return f"{id_llico}#{resum}#{mena}:{normalitza_paraula(paraula)}"


_MIDA_CACHE = 2000
# El codi es desa amb l'explicació: una frase que el model ha copiat ha de seguir
# dient-ho al segon clic, no convertir-se en un «ok» per haver passat per la cache.
_memoria: OrderedDict[str, tuple[Explicacio, str]] = OrderedDict()
_en_curs: dict[str, asyncio.Task[tuple[Explicacio, str]]] = {}


def _desa(clau: str, explicacio: Explicacio, codi: str) -> None:
    _memoria[clau] = (explicacio, codi)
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
# Explicant una frase, «què vol dir» no pot ser la frase mateixa
# ---------------------------------------------------------------------------

# ALIA copia la frase sencera al primer bloc quan la frase és llarga, i la reescriu
# quan és curta. Mesurat amb frases que no s'havien demanat mai: 0:08 (190 car.) i
# 0:18 (97 car.) van tornar caràcter per caràcter igual; 0:45 (27 car.) reescrita. Hi
# van quatre voltes de prompt i segueix passant, així que la comprovació es fa aquí i
# no es confia en la redacció.
#
# La mesura és el `ratio` de `difflib.SequenceMatcher` **sobre la llista de paraules**,
# no sobre els caràcters: compara seqüències de mots, de manera que canviar l'ordre o
# substituir paraules baixa de pressa, mentre que la puntuació i les majúscules no hi
# compten. Mesurat sobre respostes reals del model:
#
#     còpia literal ................ 1,00
#     còpia amb un canvi mínim ..... 0,95
#     reformulació de debò ......... 0,39 – 0,52
#
# Amb el llindar a 0,85 hi ha un marge ample per les dues bandes.
LLINDAR_COPIA = 0.85

# Per sota d'això la mesura no vol dir res: en una frase de quatre mots, canviar-ne un
# ja dona 0,75 encara que la reformulació sigui bona. Les frases curtes només es
# cacen quan la còpia és exacta.
MINIM_MOTS_PER_MESURAR = 8

_MOTS = re.compile(r"[^\W_]+(?:['’·-][^\W_]+)*", re.UNICODE)


def _llista_mots(text: str) -> list[str]:
    return _MOTS.findall(unicodedata.normalize("NFC", text).casefold())


def solapament(text: str, frase: str) -> float:
    """Com s'assembla `text` a `frase`, de 0 a 1, comparant seqüències de paraules."""
    mots_text, mots_frase = _llista_mots(text), _llista_mots(frase)
    if not mots_text or not mots_frase:
        return 0.0
    return SequenceMatcher(None, mots_text, mots_frase, autojunk=False).ratio()


def es_copia(text: str, frase: str) -> bool:
    """Cert si el model ha tornat la frase en comptes de simplificar-la."""
    mots_text, mots_frase = _llista_mots(text), _llista_mots(frase)
    if not mots_frase:
        return False
    # Igual mot a mot: és còpia encara que la frase sigui molt curta.
    if mots_text == mots_frase:
        return True
    if len(mots_frase) < MINIM_MOTS_PER_MESURAR:
        return False
    return solapament(text, frase) >= LLINDAR_COPIA


TEXT_NO_SIMPLIFICADA = "No s'ha pogut simplificar aquesta frase: el model l'ha tornada igual."


def sense_simplificar(explicacio: Explicacio) -> Explicacio:
    """Treu la còpia del primer bloc i hi deixa la veritat.

    La resta de l'explicació es manté: «què la fa difícil» i la paraula clau solen ser
    bones encara que el resum hagi fallat, i llençar-les no faria la targeta més
    honesta, només més pobra. El que no pot passar és que la frase copiada es faci
    passar per una explicació.
    """
    return explicacio.model_copy(update={"que_vol_dir": TEXT_NO_SIMPLIFICADA})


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


# Explicant la frase sencera, una cita que és pràcticament tota la frase no sosté res:
# la frase ja és a la capçalera de la targeta i al primer bloc. Se li demana un tros
# curt i, si no el dona, val més cap cita que una que repeteix la frase.
PROPORCIO_CITA_MAXIMA = 0.8


def munta_explicacio(
    crua: ExplicacioCrua,
    terme: str,
    frase: str,
    *,
    mena: str = "paraula",
) -> Explicacio:
    """Resposta validada del model → contracte `Explicacio`.

    `terme` és la paraula clicada (A-5b) o la frase sencera (A-7).
    """
    aqui = crua.que_vol_dir_aqui
    if _mateix_text(crua.que_vol_dir, aqui):
        aqui = TEXT_SENSE_MATIS

    sinonim = (crua.sinonim_facil or "").strip(_COMETES) or None
    if sinonim and normalitza_paraula(sinonim) == normalitza_paraula(terme):
        sinonim = None

    # La «paraula clau» d'una frase ha de ser una paraula d'aquella frase: és on
    # l'usuari clicarà després. Amb frases curtes o tallades, ALIA se n'inventa una
    # que no hi surt (mesurat), i això sí que es pot comprovar sense preguntar a ningú.
    if sinonim and mena == "frase" and normalitza_paraula(sinonim) not in frase.casefold():
        sinonim = None

    cita = valida_cita(crua.cita, frase)
    if cita and mena == "frase" and len(cita) > PROPORCIO_CITA_MAXIMA * len(frase.strip()):
        cita = None

    return Explicacio(
        # El terme el posem nosaltres: és el que ha clicat l'usuari, no el que el
        # model hagi decidit escriure.
        terme=terme,
        que_vol_dir=crua.que_vol_dir,
        que_vol_dir_aqui=aqui,
        sinonim_facil=sinonim,
        cita=cita,
    )


# ---------------------------------------------------------------------------
# Orquestració
# ---------------------------------------------------------------------------


#: Per què es reintenta: `None` la primera vegada, «json» o «copia» la segona.
ConstructorMissatges = Callable[[str | None], list[dict[str, str]]]


async def _genera(
    missatges_de: ConstructorMissatges,
    terme: str,
    frase: str,
    maxim: int,
    mena: str = "paraula",
) -> tuple[Explicacio, str]:
    """Una crida, **un sol** reintent, i després la resposta honesta.

    Les dues coses que poden anar malament comparteixen el mateix reintent, que és el
    que diu el projecte (CLAUDE.md §7) i el que manté el cost acotat: el JSON que no
    es deixa llegir, i —només explicant una frase— que el model copiï la frase en
    comptes de simplificar-la.

    No sap si el terme és una paraula o una frase: només canvia el prompt que li
    passen, i per això A-7 no ha hagut de duplicar res d'aquí.
    """
    motiu: str | None = None

    for intent in (0, 1):
        ultim = intent == 1
        text = await demana_alia(missatges_de(motiu), max_tokens=maxim)

        try:
            crues = llegeix_explicacions(text)
        except ErrorJson:
            if ultim:
                return plantilla_per_defecte(terme), CODI_RESPOSTA_ILLEGIBLE
            motiu = "json"
            continue

        explicacio = munta_explicacio(_tria(crues, terme), terme, frase, mena=mena)

        if mena == "frase":
            # Deixa el número al log: és l'única manera de veure si el llindar queda
            # curt o llarg sense tornar a gastar crides contra l'API.
            registre.info(
                "Solapament de la frase amb la seva explicació: %.2f (intent %d)",
                solapament(explicacio.que_vol_dir, frase),
                intent + 1,
            )

        if mena == "frase" and es_copia(explicacio.que_vol_dir, frase):
            if ultim:
                return sense_simplificar(explicacio), CODI_FRASE_COPIADA
            motiu = "copia"
            continue

        return explicacio, CODI_OK

    raise AssertionError("inabastable: el bucle sempre surt per un dels dos intents")


async def _amb_cache(
    clau: str,
    fabrica: Callable[[], Coroutine[None, None, tuple[Explicacio, str]]],
) -> tuple[Explicacio, str]:
    """Cache i deduplicació de crides en vol, compartides per A-5b i A-7.

    Dos clics seguits al mateix lloc comparteixen la mateixa crida: la segona petició
    espera la que ja està en vol en lloc de fer-ne una altra. Només es desa el que ha
    sortit bé; així el botó «Torna-ho a provar» de la targeta serveix d'alguna cosa.
    """
    desada = _memoria.get(clau)
    if desada is not None:
        _memoria.move_to_end(clau)
        return desada

    tasca = _en_curs.get(clau)
    if tasca is None:
        tasca = asyncio.create_task(fabrica())
        _en_curs[clau] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(clau, None))

    # `shield`: si qui ha demanat primer tanca la pestanya, la crida ja pagada
    # s'acaba igualment i va a la cache.
    explicacio, codi = await asyncio.shield(tasca)
    if codi in CODIS_DESABLES:
        _desa(clau, explicacio, codi)
    return explicacio, codi


async def obte_explicacio(id_llico: str, paraula: str, frase: str) -> tuple[Explicacio, str]:
    """L'explicació d'una paraula dins d'una frase (A-5b). Llença `ErrorModel` si no hi ha servei."""
    if es_paraula_buida(paraula):
        return explicacio_paraula_buida(paraula.strip(_PUNTUACIO_VORA) or paraula), CODI_PARAULA_BUIDA

    return await _amb_cache(
        clau_cache(id_llico, frase, paraula),
        lambda: _genera(
            lambda motiu: missatges_paraules([paraula], frase, reintent=motiu is not None),
            paraula,
            frase,
            max_tokens_paraules(1),
        ),
    )


async def obte_explicacio_frase(id_llico: str, frase: str) -> tuple[Explicacio, str]:
    """L'explicació de la frase sencera (A-7). Mateix mecanisme, diferent prompt."""
    return await _amb_cache(
        clau_cache(id_llico, frase, mena="frase"),
        lambda: _genera(
            lambda motiu: missatges_frase(frase, motiu=motiu),
            frase,
            frase,
            max_tokens_frase(),
            "frase",
        ),
    )


__all__ = [
    "CODI_FRASE_COPIADA",
    "CODI_OK",
    "CODI_PARAULA_BUIDA",
    "CODI_RESPOSTA_ILLEGIBLE",
    "LLINDAR_COPIA",
    "TEXT_NO_SIMPLIFICADA",
    "es_copia",
    "sense_simplificar",
    "solapament",
    "ErrorModel",
    "buida_cache",
    "clau_cache",
    "es_paraula_buida",
    "explicacio_paraula_buida",
    "filtra_paraules_buides",
    "munta_explicacio",
    "normalitza_paraula",
    "obte_explicacio",
    "obte_explicacio_frase",
    "plantilla_per_defecte",
    "valida_cita",
]
