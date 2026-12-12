"""El qüestionari final de la lliçó (C-17).

Tres preguntes en acabar el vídeo: **dues d'opció múltiple**, que es corregeixen al
navegador sense tocar cap model, i **una de resposta oberta**, que és l'únic punt de
tota l'aplicació on una màquina jutja text lliure de qui aprèn.

Les lliçons de `catalog/` tenen `preguntes: []`: les preguntes es generen **sota
demanda i es desen**, de manera que la segona vegada que algú acaba el mateix vídeo no
es paga cap crida.

Dues regles manen aquí sobre qualsevol altra:

- **Les preguntes surten del vídeo.** A ALIA se li demana una `cita` copiada de la
  transcripció, i el `segon_resposta` que es desa és el del segment on hi ha la cita,
  no el número que el model hagi escrit. Si la cita no és a la transcripció, el número
  del model només s'accepta si cau dins de la durada de la lliçó.
- **El dubte de la màquina no va en contra de l'usuari.** Si CatDecide diu que no està
  decidit, la resposta oberta es dona per bona (CLAUDE.md §7).

El mòdul no sap res de FastAPI ni d'HTTP: el router hi posa els codis d'estat.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import re
from collections import OrderedDict
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.contracte import Llico, Opcio, Pregunta, Segment
from app.llm.client_aina import ErrorModel, demana_alia
from app.llm.client_catdecide import ErrorDecisio, PreguntaDecisio, decideix
from app.llm.json_tolerant import ErrorJson, extreu_json
from app.llm.prompts_questionari import max_tokens_questionari, missatges_questionari
from app.routers.cataleg import carrega_catalog
from app.services import cache_questionaris

registre = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Codis de resultat
# ---------------------------------------------------------------------------

CODI_OK = "ok"
#: ALIA ha fallat dues vegades i el qüestionari surt de la plantilla per defecte.
CODI_PLANTILLA = "plantilla"

CodiQuestionari = Literal["ok", "plantilla"]


# ---------------------------------------------------------------------------
# Comparar textos: els espais i les majúscules no compten, les lletres sí
# ---------------------------------------------------------------------------

_PUNTUACIO_VORA = " .,;:!?¿¡«»\"'’“”()[]…·-"


def _neteja(text: str) -> str:
    return " ".join(text.split())


def _compacta(text: str) -> str:
    return _neteja(text).casefold()


def _clau(text: str) -> str:
    """Forma canònica per comparar una opció amb el text de la resposta bona."""
    return _compacta(text).strip(_PUNTUACIO_VORA)


class ErrorLlico(Exception):
    """La lliçó no existeix o no té transcripció. El missatge ja és en català."""

    def __init__(self, missatge: str, codi: str = "SENSE_LLICO") -> None:
        super().__init__(missatge)
        self.missatge = missatge
        self.codi = codi


# ---------------------------------------------------------------------------
# El que surt cap a fora
# ---------------------------------------------------------------------------


class Questionari(BaseModel):
    """Les preguntes que viatgen al navegador.

    Hi va `correcta` de cada opció: la correcció de les dues d'opció múltiple és
    **al client i instantània**, sense cap crida (C-17). El que **no** hi va mai és
    el que es necessita per avaluar la pregunta oberta: això es queda al servidor.
    """

    preguntes: list[Pregunta]
    codi: CodiQuestionari = CODI_OK


class Avaluacio(BaseModel):
    """El veredicte de CatDecide sobre la resposta oberta.

    `segur` és el `decided` del model. Quan és fals, `bona` ja val cert: el camp hi
    és perquè la pantalla pugui dir-ho amb honestedat, no per castigar ningú.
    """

    bona: bool
    segur: bool
    missatge: str
    segon_resposta: float | None = None


class _ContextOberta(BaseModel):
    """El que es queda al servidor per poder avaluar la resposta oberta."""

    enunciat: str
    resposta_bona: str | None = None
    context: str = ""
    segon_resposta: float | None = None


# ---------------------------------------------------------------------------
# L'esquema del que ha de tornar ALIA
# ---------------------------------------------------------------------------

MENA_OPCIONS = "opcions"
MENA_OBERTA = "oberta"

NOMBRE_OPCIONS = 3


class PreguntaCrua(BaseModel):
    """El que diu el model, encara sense comprovar contra la lliçó.

    No és el contracte `Pregunta`: aquí hi ha camps que no hi arribaran mai, com
    `resposta_bona`, i el `segon_resposta` encara és el que ha dit el model.
    """

    model_config = ConfigDict(extra="ignore")

    mena: str = ""
    enunciat: str = Field(max_length=500)
    opcions: list[str] = Field(default_factory=list)
    correcta: int | None = None
    resposta_bona: str | None = None
    cita: str | None = None
    segon_resposta: float | None = None

    @field_validator("mena", "enunciat", mode="before")
    @classmethod
    def _text(cls, valor: Any) -> str:
        return str(valor).strip() if valor is not None else ""

    @field_validator("resposta_bona", "cita", mode="before")
    @classmethod
    def _text_opcional(cls, valor: Any) -> str | None:
        if valor is None:
            return None
        net = str(valor).strip()
        return net or None

    @field_validator("opcions", mode="before")
    @classmethod
    def _llista(cls, valor: Any) -> list[str]:
        if not isinstance(valor, list):
            return []
        return [str(element).strip() for element in valor if str(element).strip()]

    @field_validator("correcta", "segon_resposta", mode="before")
    @classmethod
    def _numero(cls, valor: Any) -> Any:
        # El model escriu «1» tan sovint com 1, i de tant en tant «1.0».
        if isinstance(valor, str):
            net = valor.strip()
            if not net:
                return None
            try:
                return float(net)
            except ValueError:
                return None
        return valor

    @field_validator("enunciat")
    @classmethod
    def _no_buit(cls, valor: str) -> str:
        if not valor:
            raise ValueError("enunciat buit")
        return valor

    def es_oberta(self) -> bool:
        """Oberta si ho diu `mena` o si, digui el que digui, no porta opcions."""
        if self.mena.casefold().startswith(MENA_OBERTA):
            return True
        return not self.mena and len(self.opcions) < 2

    def index_correcte(self) -> int | None:
        """Quina opció és la bona, **comprovada contra `resposta_bona`**.

        No ens creiem l'índex. Mesurat contra l'API: ALIA va tornar `correcta: 2`
        («La cadena perpètua») amb `resposta_bona: "Dos anys de presó"`, que era
        l'opció 1. Una opció bona equivocada al qüestionari és pitjor que no tenir
        qüestionari, així que mana el text: si diu quina és, és aquella; si el text
        no és entre les opcions, la pregunta no s'aprofita.
        """
        if len(self.opcions) != NOMBRE_OPCIONS:
            return None
        if len({_clau(opcio) for opcio in self.opcions}) != NOMBRE_OPCIONS:
            return None

        bona = _clau(self.resposta_bona or "")
        if bona:
            for posicio, opcio in enumerate(self.opcions):
                if _clau(opcio) == bona:
                    return posicio
            # El model de tant en tant escriu «L'opció bona és: Seixanta» o només
            # «Seixanta parades». Una sola opció continguda a l'altra encara és dir
            # quina és; dues, ja no.
            parcials = [
                posicio
                for posicio, opcio in enumerate(self.opcions)
                if _clau(opcio) in bona or bona in _clau(opcio)
            ]
            if len(parcials) == 1:
                return parcials[0]
            return None

        # Sense `resposta_bona` no hi ha res a comprovar: queda l'índex del model.
        if self.correcta is not None and 0 <= int(self.correcta) < NOMBRE_OPCIONS:
            return int(self.correcta)
        return None

    def es_valida_amb_opcions(self) -> bool:
        return self.index_correcte() is not None


def llegeix_preguntes(text: str) -> list[PreguntaCrua]:
    """Text cru d'ALIA → llista validada contra l'esquema. Llença `ErrorJson` si no.

    S'accepta també un objecte embolcall amb una llista a dins, com a `prompts.py`:
    el format demanat és un array arrel, però no val la pena perdre una crida si el
    model s'hi aparta.
    """
    dades = extreu_json(text)

    if isinstance(dades, dict):
        llistes = [valor for valor in dades.values() if isinstance(valor, list)]
        dades = llistes[0] if llistes else [dades]

    if not isinstance(dades, list):
        raise ErrorJson("La resposta del model no és una llista de preguntes.")

    preguntes: list[PreguntaCrua] = []
    for element in dades:
        if not isinstance(element, dict):
            continue
        try:
            preguntes.append(PreguntaCrua.model_validate(element))
        except ValueError:
            continue

    if not preguntes:
        raise ErrorJson("Cap de les preguntes del model compleix l'esquema.")
    return preguntes


class ErrorForma(Exception):
    """El model ha respost JSON llegible, però no són 2 d'opcions + 1 d'oberta."""


def tria_preguntes(crues: list[PreguntaCrua]) -> tuple[list[PreguntaCrua], PreguntaCrua]:
    """Les dues d'opció múltiple i la d'oberta. Llença `ErrorForma` si no hi són."""
    amb_opcions = [crua for crua in crues if not crua.es_oberta() and crua.es_valida_amb_opcions()]
    obertes = [crua for crua in crues if crua.es_oberta()]

    if len(amb_opcions) < 2 or not obertes:
        raise ErrorForma(
            f"calien 2 preguntes d'opció múltiple i 1 d'oberta; "
            f"n'han arribat {len(amb_opcions)} i {len(obertes)}"
        )
    triades = [*amb_opcions[:2], obertes[0]]
    if len({_clau(p.enunciat) for p in triades}) != 3:
        raise ErrorForma("hi ha enunciats repetits")
    cites = [_clau(p.cita) for p in triades if p.cita]
    if len(set(cites)) != len(cites):
        raise ErrorForma("hi ha cites repetides")
    return amb_opcions[:2], obertes[0]


def comprova_distractors(preguntes: list[PreguntaCrua], transcripcio: str) -> None:
    """Evita marcar com a falsa una alternativa que també es diu al vídeo."""
    text = _compacta(transcripcio)
    for pregunta in preguntes:
        correcta = pregunta.index_correcte()
        for i, opcio in enumerate(pregunta.opcions):
            if i == correcta:
                continue
            alternativa = _clau(opcio)
            if re.search(rf"(?<!\w){re.escape(alternativa)}(?!\w)", text):
                raise ErrorForma("una opció incorrecta també surt a la transcripció")


# ---------------------------------------------------------------------------
# La transcripció: cap a ALIA i cap a CatDecide
# ---------------------------------------------------------------------------

# Un vídeo de 5 minuts (el màxim de l'abast) fa unes 4 000 lletres de transcripció i
# el context d'ALIA és de 32 768 tokens: aquest sostre no s'arriba a tocar mai amb el
# catàleg. Hi és perquè una transcripció que no hagi trobat cap silenci no pugui
# arribar a fer petar la petició amb un 400.
MAXIM_TRANSCRIPCIO = 14000

# El que se li dona a CatDecide és la transcripció sencera, no només el tros de la
# cita. Mesurat contra l'API (11/12/2026) amb la transcripció de `noticies`, 2 740
# lletres: els dos contextos donen pràcticament el mateix (`decided` idèntic a les 4
# respostes provades i la confiança a menys d'un 0,01 de diferència), i la finestra
# estreta hi afegeix una manera de fallar —si la cita assenyala el segment equivocat,
# la decisió es pren amb el tros que no toca. Un vídeo de 5 minuts, que és el sostre
# de l'abast, fa unes 5 900 lletres.
MAXIM_CONTEXT = 6000


def transcripcio_numerada(segments: list[Segment], maxim: int = MAXIM_TRANSCRIPCIO) -> str:
    """Una línia per segment, amb el segon d'inici davant entre claudàtors.

    El número és el que ALIA ha de copiar a `segon_resposta`; que hi sigui a cada
    línia és el que fa que la resposta es pugui comprovar contra la lliçó.
    """
    linies: list[str] = []
    total = 0
    for segment in segments:
        text = _neteja(segment.text)
        if not text:
            continue
        linia = f"[{segment.inici:.1f}] {text}"
        if total + len(linia) > maxim:
            break
        linies.append(linia)
        total += len(linia) + 1
    return "\n".join(linies)


def index_de_la_cita(cita: str | None, segments: list[Segment]) -> int | None:
    """Quin segment conté la cita, o `None` si no hi és literalment a cap.

    Mateixa idea que `valida_cita` d'A-6 (CLAUDE.md §7): no es creu la cita, es busca.
    Els espais i les majúscules no compten; el text, sí.
    """
    if not cita:
        return None
    buscada = _compacta(cita)
    if len(buscada) < 8:
        # Una cita de tres lletres surt a qualsevol banda i no localitza res.
        return None
    for posicio, segment in enumerate(segments):
        if buscada in _compacta(segment.text):
            return posicio
    return None


def resol_segon(crua: PreguntaCrua, llico: Llico) -> float | None:
    """El segon del vídeo on hi ha la resposta, comprovat contra la lliçó.

    Per ordre: el segment que conté la cita, el número del model si cau dins de la
    durada, i si no, res. Mai un número inventat ni un que surti del vídeo: C-18 hi
    saltarà, i saltar a un lloc que no és la resposta seria pitjor que no saltar.
    """
    posicio = index_de_la_cita(crua.cita, llico.segments)
    if posicio is not None:
        return round(llico.segments[posicio].inici, 3)

    proposat = crua.segon_resposta
    if proposat is None:
        return None
    if 0 <= proposat <= max(llico.durada, 0):
        return round(float(proposat), 3)
    return None


def context_per_avaluar(llico: Llico) -> str:
    """El que es passa a CatDecide com a vídeo: la transcripció, amb un sostre."""
    return transcripcio_numerada(llico.segments, MAXIM_CONTEXT)


# ---------------------------------------------------------------------------
# Muntatge cap al contracte `Pregunta`
# ---------------------------------------------------------------------------


def munta_questionari(
    amb_opcions: list[PreguntaCrua],
    oberta: PreguntaCrua,
    llico: Llico,
) -> tuple[Questionari, _ContextOberta]:
    """Resposta validada del model → contracte `Pregunta` + el context de l'oberta."""
    preguntes: list[Pregunta] = []

    for crua in amb_opcions:
        # `index_correcte` surt del text de `resposta_bona`, no de l'índex del model.
        # `tria_preguntes` ja ha descartat les que no en tenen.
        correcta = crua.index_correcte() or 0
        preguntes.append(
            Pregunta(
                enunciat=crua.enunciat,
                opcions=[
                    Opcio(text=text, correcta=(posicio == correcta))
                    for posicio, text in enumerate(crua.opcions)
                ],
                segon_resposta=resol_segon(crua, llico),
            )
        )

    segon_oberta = resol_segon(oberta, llico)
    # La pregunta oberta es reconeix per no portar cap opció: així el contracte
    # `Pregunta` no ha de créixer per distingir-les (és COMPARTIT I CONGELAT).
    preguntes.append(Pregunta(enunciat=oberta.enunciat, opcions=[], segon_resposta=segon_oberta))

    context = _ContextOberta(
        enunciat=oberta.enunciat,
        resposta_bona=oberta.resposta_bona,
        context=context_per_avaluar(llico),
        segon_resposta=segon_oberta,
    )
    return Questionari(preguntes=preguntes, codi=CODI_OK), context


# ---------------------------------------------------------------------------
# Plantilla per defecte
# ---------------------------------------------------------------------------

ENUNCIAT_PLANTILLA = "Explica amb les teves paraules de què parla aquest vídeo."
_PARAULA = re.compile(r"[^\W\d_]+(?:[’'·-][^\W\d_]+)*")


def _completa_fragments(llico: Llico) -> list[Pregunta]:
    """Dos buits en fragments literals. Les tres opcions provenen del mateix vídeo."""
    fragments = []
    vocabulari: dict[str, str] = {}
    for segment in llico.segments:
        for frase in re.split(r"(?<=[.!?])\s+", _neteja(segment.text)):
            mots = list(_PARAULA.finditer(frase))
            if len(mots) < 2:
                continue
            fragments.append((segment.inici, frase, mots))
            for mot in mots:
                vocabulari.setdefault(mot[0].casefold(), mot[0])

    if len(vocabulari) < 3:
        return []

    # Prioritza paraules amb contingut i reparteix els exercicis al llarg del vídeo.
    # La llavor fixa manté l'ordre quan es torna a obrir el qüestionari.
    atzar = random.Random(llico.id)
    preferides = {clau for clau in vocabulari if len(clau) >= 5}
    candidates = preferides if len(preferides) >= 3 else set(vocabulari)
    preguntes: list[Pregunta] = []
    usades: set[str] = set()
    for part in range(2):
        centre = len(fragments) * (1 + 2 * part) // 4
        anterior = preguntes[0].segon_resposta if preguntes else None
        ordre = sorted(
            range(len(fragments)),
            key=lambda n: (fragments[n][0] == anterior, len(fragments[n][2]) < 5, abs(n - centre)),
        )
        for i in ordre:
            inici, frase, mots = fragments[i]
            claus = [mot[0].casefold() for mot in mots]
            possibles = [
                j for j, clau in enumerate(claus)
                if clau in candidates and clau not in usades
            ]
            if not possibles:
                continue
            j = max(possibles, key=lambda n: (len(mots[n][0]), -abs(n - len(mots) // 2)))
            mot = mots[j]
            bona = mot[0].casefold()
            usades.add(bona)
            esquerra = frase[:mot.start()] if j <= 7 else "…" + frase[mots[j - 7].start():mot.start()]
            dreta = frase[mot.end():] if j + 8 >= len(mots) else frase[mot.end():mots[j + 7].end()] + "…"
            altres = sorted(candidates.difference(claus))
            if len(altres) < 2:
                altres = sorted(candidates - {bona})
            opcions = [Opcio(text=vocabulari[c]) for c in atzar.sample(altres, 2)]
            opcions.append(Opcio(text=mot[0], correcta=True))
            atzar.shuffle(opcions)
            preguntes.append(
                Pregunta(
                    enunciat=f"Quina paraula falta en aquest fragment del vídeo? «{esquerra}___{dreta}»",
                    opcions=opcions,
                    segon_resposta=inici,
                )
            )
            break
    return preguntes


def _context_plantilla(llico: Llico) -> _ContextOberta:
    return _ContextOberta(
        enunciat=ENUNCIAT_PLANTILLA,
        context=context_per_avaluar(llico),
    )


def plantilla_per_defecte(llico: Llico) -> tuple[Questionari, _ContextOberta]:
    """Si ALIA falla dos cops, completa fragments i resumeix el vídeo amb paraules pròpies."""
    preguntes = _completa_fragments(llico)
    preguntes.append(Pregunta(enunciat=ENUNCIAT_PLANTILLA, opcions=[]))
    return Questionari(preguntes=preguntes, codi=CODI_PLANTILLA), _context_plantilla(llico)


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

# Un qüestionari per lliçó. Vint lliçons al catàleg i les que porti la gent: el sostre
# hi és per no créixer sense límit en una demo llarga, no perquè faci falta.
_MIDA_CACHE = 200
_memoria: "OrderedDict[str, tuple[Questionari, _ContextOberta]]" = OrderedDict()
_en_curs: dict[str, asyncio.Task[tuple[Questionari, _ContextOberta]]] = {}
_servits: dict[str, int] = {}
VERSIO_FORMAT_QUESTIONARI = "2-opcions-1-oberta-v1"


def clau_cache(llico: Llico) -> str:
    """Lliçó **i** transcripció: si la canonada regenera la lliçó, les preguntes velles
    ja no valen i no s'han de servir."""
    contingut = {
        "format": VERSIO_FORMAT_QUESTIONARI,
        "titol": llico.titol,
        "durada": llico.durada,
        "segments": [s.model_dump() for s in llico.segments],
    }
    resum = hashlib.sha256(json.dumps(
        contingut, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    return f"{llico.id}#{resum}"


def _desa(clau: str, valor: tuple[Questionari, _ContextOberta]) -> None:
    _memoria[clau] = valor
    _memoria.move_to_end(clau)
    while len(_memoria) > _MIDA_CACHE:
        _memoria.popitem(last=False)


def buida_cache() -> None:
    """Només per a les proves."""
    _memoria.clear()
    _en_curs.clear()
    _servits.clear()


def hi_ha_a_la_cache(llico: Llico) -> bool:
    """Només per a les proves i per a qui vulgui saber si la segona vegada és gratis."""
    return clau_cache(llico) in _memoria


# ---------------------------------------------------------------------------
# Generació
# ---------------------------------------------------------------------------


def cerca_llico(id_llico: str) -> Llico:
    for llico in carrega_catalog():
        if llico.id == id_llico:
            return llico
    raise ErrorLlico(f"No existeix cap lliçó amb l'identificador «{id_llico}».")


async def _genera(llico: Llico) -> tuple[Questionari, _ContextOberta]:
    """Una crida, **un sol** reintent, i després la plantilla per defecte.

    Les dues coses que poden anar malament comparteixen el mateix reintent, com a
    A-6: el JSON que no es deixa llegir i la resposta que no té la forma demanada.
    """
    transcripcio = transcripcio_numerada(llico.segments)
    motiu: str | None = None

    for intent in (0, 1):
        ultim = intent == 1
        text = await demana_alia(
            missatges_questionari(llico.titol, transcripcio, motiu=motiu),
            max_tokens=max_tokens_questionari(),
        )

        try:
            crues = llegeix_preguntes(text)
        except ErrorJson:
            if ultim:
                registre.warning("El qüestionari de «%s» no s'ha pogut llegir", llico.id)
                return plantilla_per_defecte(llico)
            motiu = "json"
            continue

        try:
            amb_opcions, oberta = tria_preguntes(crues)
            comprova_distractors(amb_opcions, " ".join(s.text for s in llico.segments))
        except ErrorForma as error:
            if ultim:
                registre.warning("El qüestionari de «%s» no té la forma: %s", llico.id, error)
                return plantilla_per_defecte(llico)
            motiu = "forma"
            continue

        return munta_questionari(amb_opcions, oberta, llico)

    raise AssertionError("inabastable: el bucle sempre surt per un dels dos intents")


async def _amb_cache(llico: Llico) -> tuple[Questionari, _ContextOberta]:
    """Cache i deduplicació de crides en vol, com a A-6.

    Dues pestanyes que acabin el mateix vídeo alhora comparteixen la crida. Només es
    desa el que ha sortit bé: amb la plantilla desada, el botó «Torna-ho a provar» no
    serviria de res.
    """
    clau = clau_cache(llico)
    desat = _memoria.get(clau)
    if desat is not None:
        _memoria.move_to_end(clau)
        return desat

    async def genera_i_desa() -> tuple[Questionari, _ContextOberta]:
        persistent = cache_questionaris.recupera(clau)
        if persistent is not None:
            try:
                questionari = Questionari.model_validate_json(persistent[0])
                context = _ContextOberta.model_validate_json(persistent[1])
                if (
                    questionari.codi != CODI_OK
                    or [len(p.opcions) for p in questionari.preguntes] != [3, 3, 0]
                    or any(sum(o.correcta for o in p.opcions) != 1 for p in questionari.preguntes[:2])
                    or not context.context.strip()
                    or context.enunciat != questionari.preguntes[-1].enunciat
                ):
                    raise ValueError("format persistent incompatible")
            except ValueError:
                registre.warning("Es descarta una cache de qüestionari invàlida per a «%s»", llico.id)
            else:
                resultat = (questionari, context)
                _desa(clau, resultat)
                return resultat
        resultat = await _genera(llico)
        if resultat[0].codi == CODI_OK:
            cache_questionaris.desa(clau, resultat[0].model_dump_json(), resultat[1].model_dump_json())
            _desa(clau, resultat)
        return resultat

    tasca = _en_curs.get(clau)
    if tasca is None:
        tasca = asyncio.create_task(genera_i_desa())
        _en_curs[clau] = tasca
        tasca.add_done_callback(lambda _: _en_curs.pop(clau, None))

    # `shield`: si qui ha demanat primer tanca la pestanya, la crida ja pagada acaba
    # igualment i va a la cache.
    return await asyncio.shield(tasca)


async def obte_questionari(id_llico: str) -> Questionari:
    """Les preguntes d'una lliçó. Llença `ErrorLlico` o `ErrorModel`."""
    llico = cerca_llico(id_llico)
    if not any(s.text.strip() for s in llico.segments):
        raise ErrorLlico(
            "Aquesta lliçó encara no té transcripció, i sense transcripció no es poden "
            "fer preguntes.",
            "SENSE_TRANSCRIPCIO",
        )

    questionari, _ = await _amb_cache(llico)
    _servits[id_llico] = len(questionari.preguntes)
    return questionari


def total_servit(id_llico: str) -> int | None:
    return _servits.get(id_llico)


# ---------------------------------------------------------------------------
# Avaluació de la resposta oberta
# ---------------------------------------------------------------------------

# Els nivells van de menys a més, com demana la guia per a `score`. Qui decideix si
# la resposta és bona o no és sempre la pregunta `noul`; l'escala només tria el text
# que llegirà l'usuari i si es pot dir que la màquina n'estava segura.
#
# Per què calen les dues, mesurat contra l'API (11/12/2026, `noticies`): el llindar
# calibrat de `noul` és molt alt (~0,96), i les respostes **bones** es queden entre
# 0,80 i 0,91, és a dir `decided: false`. Només amb `noul`, tothom qui encerta rebria
# el missatge del dubte. L'escala sí que decideix en aquests casos (nivell 2 amb 0,90
# i `decided: true`), i les respostes clarament dolentes les caça `noul` amb 0,96-0,98.
NIVELLS = [
    "No respon la pregunta",
    "Parla del tema, però no diu el que es demana",
    "Respon el que es demana",
    "Respon el que es demana i hi afegeix detalls del vídeo",
]

_INSTRUCCIO_CORRECTA = (
    "La «resposta_de_l_alumne» respon la «pregunta» i concorda amb el que diu el "
    "«tros_del_video»? Mira només el contingut: no comptis les faltes d'ortografia, "
    "ni que estigui mal escrita, ni que sigui molt curta. Si diu el mateix amb altres "
    "paraules, és correcta."
)

_INSTRUCCIO_DETALL = "Fins a quin punt la «resposta_de_l_alumne» respon la «pregunta»?"

MISSATGE_BO = "Molt bé. La teva resposta diu el que diu el vídeo."
MISSATGE_BO_AMB_DETALL = "Molt bé. Has respost i a sobre hi has afegit detalls del vídeo."
MISSATGE_DUBTE = (
    "Te la donem per bona. El model no n'està segur del tot, i el dubte és seu, no teu."
)
MISSATGE_FLUIX = "Gairebé. Parles del tema, però falta el que demanava la pregunta."
MISSATGE_DOLENT = "Aquesta no hi és. Torna a escoltar el tros del vídeo on es diu."


def _preguntes_decisio() -> dict[str, PreguntaDecisio]:
    return {
        "correcta": PreguntaDecisio(type="noul", instructions=_INSTRUCCIO_CORRECTA),
        "detall": PreguntaDecisio(type="score", instructions=_INSTRUCCIO_DETALL, criteria=NIVELLS),
    }


def _nivell(detall: Any) -> int | None:
    """El nivell de l'escala, **només si CatDecide l'ha decidit**."""
    if detall is None or not detall.decided:
        return None
    try:
        return int(str(detall.choice).strip())
    except ValueError:
        return None


def interpreta(
    respostes: dict[str, Any],
    segon_resposta: float | None,
) -> Avaluacio:
    """Les respostes de CatDecide → el veredicte que veu l'usuari.

    La regla del projecte, aquí: **un «no» que el model no ha decidit val com un sí**
    (CLAUDE.md §7). Si la màquina no n'està segura, el dubte no el paga qui aprèn.

    `segur` no és `decided` a seques: una resposta bona rarament passa el llindar de
    `noul`, i acusar-la de dubtosa seria enganyar l'usuari al revés. Es dona per
    segura quan ho decideix `noul` **o** quan l'escala decideix que respon.
    """
    correcta = respostes.get("correcta")
    if correcta is None:
        # Sense la pregunta que decideix no es pot suspendre ningú.
        return Avaluacio(bona=True, segur=False, missatge=MISSATGE_DUBTE, segon_resposta=None)

    diu_que_si = str(correcta.choice).strip().casefold() in ("true", "sí", "si", "1")
    nivell = _nivell(respostes.get("detall"))

    if diu_que_si:
        segur = correcta.decided or (nivell is not None and nivell >= 2)
        if nivell == 3:
            missatge = MISSATGE_BO_AMB_DETALL
        else:
            missatge = MISSATGE_BO if segur else MISSATGE_DUBTE
        return Avaluacio(bona=True, segur=segur, missatge=missatge, segon_resposta=None)

    if not correcta.decided:
        return Avaluacio(bona=True, segur=False, missatge=MISSATGE_DUBTE, segon_resposta=None)

    return Avaluacio(
        bona=False,
        segur=True,
        missatge=MISSATGE_FLUIX if nivell == 1 else MISSATGE_DOLENT,
        # El segon només es dona quan la resposta falla: és el que necessita C-18.
        segon_resposta=segon_resposta,
    )


async def _context_oberta(llico: Llico, enunciat: str) -> _ContextOberta:
    """El context de la pregunta oberta que l'usuari té a la pantalla.

    Si el servidor s'ha reiniciat, la cache és buida i es torna a generar. Quan la
    pregunta que en surt no és la mateixa que l'usuari té davant —passa, perquè la
    genera un model—, s'avalua igualment contra el vídeo, amb el seu enunciat: el que
    no pot passar és que la resposta de l'usuari es jutgi amb una altra pregunta.
    """
    # La plantilla no es desa. Avaluar-la no ha de tornar a demanar preguntes a ALIA.
    if enunciat == ENUNCIAT_PLANTILLA:
        return _context_plantilla(llico)
    _, context = await _amb_cache(llico)
    if _compacta(context.enunciat) == _compacta(enunciat):
        return context

    return _ContextOberta(
        enunciat=enunciat,
        resposta_bona=None,
        context=context_per_avaluar(llico),
        segon_resposta=None,
    )


# Una o dues frases: és el que demana l'enunciat. El sostre evita que una pàgina
# sencera enganxada acabi dins del `state` de CatDecide.
MAXIM_RESPOSTA = 600


async def avalua_resposta(id_llico: str, enunciat: str, resposta: str) -> Avaluacio:
    """La resposta oberta, jutjada per CatDecide. Llença `ErrorLlico` o `ErrorModel`."""
    llico = cerca_llico(id_llico)
    escrita = _neteja(resposta)[:MAXIM_RESPOSTA]
    if not escrita:
        return Avaluacio(
            bona=False,
            segur=True,
            missatge="Escriu la teva resposta abans de comprovar-la.",
            segon_resposta=None,
        )

    context = await _context_oberta(llico, enunciat)
    # El `state` va com a JSON amb cada cosa al seu camp, que és el que fa la guia.
    # La guia avisa que el text del `state` pot influir en la resposta i això no es
    # pot evitar del tot: per això la resposta de l'usuari va en un camp seu i mai
    # barrejada amb les instruccions.
    estat: dict[str, Any] = {
        "pregunta": context.enunciat,
        "tros_del_video": context.context,
        "resposta_de_l_alumne": escrita,
    }
    if context.resposta_bona:
        estat["que_hauria_de_dir"] = context.resposta_bona

    try:
        respostes = await decideix(estat, _preguntes_decisio())
    except ErrorDecisio as error:
        # El servei ha respost una cosa que no es deixa llegir. Davant del dubte,
        # bona: el principi val també quan qui dubta som nosaltres.
        registre.warning("CatDecide no s'ha pogut llegir: %s", error)
        return Avaluacio(bona=True, segur=False, missatge=MISSATGE_DUBTE, segon_resposta=None)

    return interpreta(respostes, context.segon_resposta)


__all__ = [
    "Avaluacio",
    "CODI_OK",
    "CODI_PLANTILLA",
    "ENUNCIAT_PLANTILLA",
    "ErrorForma",
    "ErrorLlico",
    "ErrorModel",
    "MISSATGE_BO",
    "MISSATGE_DOLENT",
    "MISSATGE_DUBTE",
    "MISSATGE_FLUIX",
    "NIVELLS",
    "PreguntaCrua",
    "Questionari",
    "avalua_resposta",
    "buida_cache",
    "cerca_llico",
    "clau_cache",
    "context_per_avaluar",
    "hi_ha_a_la_cache",
    "index_de_la_cita",
    "interpreta",
    "llegeix_preguntes",
    "munta_questionari",
    "obte_questionari",
    "plantilla_per_defecte",
    "resol_segon",
    "transcripcio_numerada",
    "tria_preguntes",
]
