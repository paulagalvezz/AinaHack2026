"""Fusió de segments: de trossos d'àudio a frases que es puguin llegir soles.

El tall per silencis no sap de gramàtica. En un informatiu llegit, la pausa de
respiració del mig d'una frase dura tant com la del final, i cap llindar de
`silencedetect` les distingeix perquè la diferència no és acústica. A sobre, Whisper
dissimula el destrossa: com que cada tros li arriba aïllat, li posa majúscula inicial
i punt final, de manera que un fragment com «La pena prevista de base.» *sembla* una
frase i no ho és.

Això importa per a A-5: l'explicació d'una paraula s'ha de sustentar en la frase del
vídeo i citar-la. Si la «frase» que li passem al model és un tros mutilat, la cita que
en tornarà també ho serà.

Aquest pas treballa **només sobre el text ja transcrit**: no fa cap crida a l'API, i
per això es pot tornar a executar tantes vegades com calgui canviant els llindars.

⚠️ Vocabulari tancat a propòsit (CLAUDE.md §11): les llistes són explícites i
revisables, no expressions regulars vagues. Si un dia cal afinar-les, s'hi afegeixen
paraules a mà i es torna a muntar el JSON.

Per què hi ha **dues** llistes de connectors i no una
------------------------------------------------------
Amb una llista plana —fusionar sempre que el segment següent comenci per connector—
el resultat sobre `noticias.mp4` van ser 11 segments de 12,8 s de mitjana, perquè
«a», «el», «i» o «des» obren frases noves perfectament legítimes: *«A Israel, l'encara
primer ministre…»* s'enganxava a la frase anterior. Un segment de 18 s torna a trencar
el clic a la frase (A-4), que ja està validat. Per això els connectors van en dos
grups segons si poden obrir una frase o no.
"""

from __future__ import annotations

import re
import unicodedata

from app.contracte import Segment

# Una frase llarga és acceptable; un paràgraf torna a trencar el clic a la frase.
DURADA_MAXIMA_FUSIO_S = 20.0

FINALS_DE_FRASE = (".", "?", "!")
# Els punts suspensius són el contrari d'un final: el locutor deixa la frase a mitges
# i la continua al tros següent («va suprimir per decret…» + «Una unitat especial»).
SUSPENSIUS = ("...", "…")

# Grup 1 — NO poden obrir una frase en català. Si un segment hi comença, és
# continuació de l'anterior encara que l'anterior acabi en punt.
CONNECTORS_FORTS: frozenset[str] = frozenset(
    {
        # Preposicions que demanen un nucli abans
        "amb", "contra", "d'", "de", "del", "dels", "entre", "fins", "per", "pel",
        "pels", "sense", "sobre", "sota", "tret", "vers",
        # Apòstrofs de clític i d'article
        "l'", "n'", "s'",
        # Conjuncions i subordinants
        "però", "sinó", "perquè", "ni", "o", "si", "com", "quan", "mentre",
        # Relatius i interrogatius
        "que", "què", "qui", "on", "qual", "quals",
        # Adverbis que precisen el que s'acaba de dir
        "concretament", "especialment", "sobretot", "justament", "igualment",
        "alhora", "tampoc",
    }
)

# Grup 2 — poden obrir una frase, però sovint són continuació. Només fusionen si
# l'anterior ha quedat sense tancar.
CONNECTORS_FEBLES: frozenset[str] = frozenset(
    {
        "a", "al", "als", "cap", "des", "durant", "en", "malgrat", "segons",
        "el", "la", "els", "les", "lo", "un", "una", "uns", "unes",
        "i", "doncs", "car", "també", "així", "aleshores", "llavors", "encara",
        "sigui", "quin", "quina", "quins", "quines",
    }
)

CONNECTORS_INICIALS: frozenset[str] = CONNECTORS_FORTS | CONNECTORS_FEBLES

# Paraules que no poden ser l'última d'una frase: si el segment hi acaba, el punt que
# hi ha posat Whisper és un artefacte del tall, no un final de debò.
PARAULES_QUE_NO_TANQUEN: frozenset[str] = frozenset(
    {
        "concretament", "especialment", "sobretot", "justament", "igualment",
        "com", "de", "del", "dels", "amb", "per", "entre", "fins", "sense",
        "i", "o", "que", "des", "cap",
    }
)

_PRIMERA_PARAULA = re.compile(r"^\s*([^\W\d_]+'?)", re.UNICODE)
_SEGONA_PARAULA = re.compile(r"^\s*[^\W\d_]+'?[\s,;:]*([^\W\d_]+)", re.UNICODE)
_ULTIMA_PARAULA = re.compile(r"([^\W\d_]+)[\s.?!…]*$", re.UNICODE)


def _sense_accents(paraula: str) -> str:
    """Perquè «pero» i «però» siguin la mateixa entrada de la llista."""
    return "".join(
        lletra
        for lletra in unicodedata.normalize("NFKD", paraula)
        if not unicodedata.combining(lletra)
    )


_FORTS_SENSE_ACCENTS = frozenset(_sense_accents(p) for p in CONNECTORS_FORTS)
_FEBLES_SENSE_ACCENTS = frozenset(_sense_accents(p) for p in CONNECTORS_FEBLES)
_NO_TANQUEN_SENSE_ACCENTS = frozenset(_sense_accents(p) for p in PARAULES_QUE_NO_TANQUEN)


def _primera_paraula(text: str) -> str:
    coincidencia = _PRIMERA_PARAULA.match(text)
    return coincidencia.group(1).lower() if coincidencia else ""


def obre_tema_nou(text: str) -> bool:
    """Cert si el text sembla un gir de tema, no una continuació.

    Un connector fort seguit d'un nom propi acostuma a obrir una frase nova: en aquest
    informatiu, cada país comença amb un «D'Itàlia anem a Eslovàquia». Si no ho
    miréssim, la fusió produiria «…si s'actua en grup d'Itàlia anem a Eslovàquia», que
    és una lectura que ningú no ha dit — i fabricar text és pitjor que deixar una
    frase partida (CLAUDE.md §11).

    En canvi «D'emigrants amb les batudes» o «De les polítiques» continuen la frase
    anterior, i la segona paraula en minúscula ho delata.
    """
    coincidencia = _SEGONA_PARAULA.match(text.strip())
    if coincidencia is None:
        return False
    segona = coincidencia.group(1)
    return segona[:1].isupper() and not es_connector(segona.lower())


def _ultima_paraula(text: str) -> str:
    coincidencia = _ULTIMA_PARAULA.search(text.strip())
    return coincidencia.group(1).lower() if coincidencia else ""


def es_connector_fort(paraula: str) -> bool:
    return paraula in CONNECTORS_FORTS or _sense_accents(paraula) in _FORTS_SENSE_ACCENTS


def es_connector_feble(paraula: str) -> bool:
    return paraula in CONNECTORS_FEBLES or _sense_accents(paraula) in _FEBLES_SENSE_ACCENTS


def es_connector(paraula: str) -> bool:
    """A qualsevol dels dos grups. És el que mira el cosit per decidir la minúscula."""
    return es_connector_fort(paraula) or es_connector_feble(paraula)


def _acaba_frase(text: str) -> bool:
    net = text.rstrip()
    if net.endswith(SUSPENSIUS):
        return False
    if not net.endswith(FINALS_DE_FRASE):
        return False
    ultima = _ultima_paraula(net)
    return not (
        ultima in PARAULES_QUE_NO_TANQUEN
        or _sense_accents(ultima) in _NO_TANQUEN_SENSE_ACCENTS
    )


def cal_fusionar(anterior: str, seguent: str) -> bool:
    """Cert si el segon text és la continuació del primer.

    Dues senyals, les dues del text ja transcrit:
      1. el primer no ha quedat tancat (ni punt, ni interrogant, ni exclamació; o bé
         acaba en suspensius o en una paraula que no pot tancar una frase), o
      2. el segon comença per un connector **fort**, que no pot obrir frase.
    Un connector **feble** només compta dins del cas 1.
    """
    if not anterior.strip() or not seguent.strip():
        return False
    if not _acaba_frase(anterior):
        return True
    # L'anterior ha quedat tancat: només un connector fort el pot reobrir, i encara
    # no si el que ve darrere és un gir de tema.
    return es_connector_fort(_primera_paraula(seguent)) and not obre_tema_nou(seguent)


def _cus(anterior: str, seguent: str) -> str:
    """Enganxa els dos textos com si sempre haguessin estat una frase.

    La minúscula només s'aplica si la primera paraula del segon és a les llistes
    tancades. És la restricció que impedeix que el cosit destrossi els noms propis:
    `Milei`, `Cisjordània` o `Itàlia` conserven la majúscula encara que s'hi fusionin.
    """
    esquerra = anterior.rstrip()
    # Els punts finals se'n van, suspensius inclosos («va confirmar...» + «Que havia
    # rebaixat» ha de donar «va confirmar que havia rebaixat»).
    sense_punts = re.sub(r"[.…]+$", "", esquerra).rstrip()
    esquerra = sense_punts or esquerra
    dreta = seguent.lstrip()
    if dreta and es_connector(_primera_paraula(dreta)):
        dreta = dreta[0].lower() + dreta[1:]
    return f"{esquerra} {dreta}".strip()


def fusiona_segments(
    segments: list[Segment], durada_maxima: float = DURADA_MAXIMA_FUSIO_S
) -> tuple[list[Segment], int, int]:
    """Segments → segments fusionats, nombre de fusions i nombre de fusions blocades.

    Els temps surten dels extrems del grup: `inici` del primer i `fi` de l'últim. Com
    que només s'ajunten segments veïns, la cobertura del mitjà no canvia gens.
    """
    if not segments:
        return [], 0, 0

    resultat: list[Segment] = [segments[0].model_copy(deep=True)]
    fusions = 0
    blocades = 0

    for seguent in segments[1:]:
        actual = resultat[-1]
        if cal_fusionar(actual.text, seguent.text):
            if seguent.fi - actual.inici <= durada_maxima:
                resultat[-1] = Segment(
                    inici=actual.inici,
                    fi=seguent.fi,
                    text=_cus(actual.text, seguent.text),
                )
                fusions += 1
                continue
            blocades += 1
        resultat.append(seguent.model_copy(deep=True))

    return resultat, fusions, blocades
