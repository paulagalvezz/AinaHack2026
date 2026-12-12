"""El prompt d'ALIA per al qüestionari final (C-17).

Va a part de `prompts.py` a propòsit: aquell fitxer és d'A-6 i A-7, ja està mesurat
contra l'API i no s'ha de tocar per afegir-hi una tasca nova.

Dues decisions venen de `prompts.py` i no es tornen a discutir aquí, perquè ja estan
mesurades contra l'API amb les explicacions:

1. **Array arrel, no objecte embolcall.** Demanant `{"preguntes": [...]}` ALIA
   s'oblida la clau de tancament final; amb `[{...}]` no.
2. **Mateixa forma a tots els elements.** Les dues preguntes d'opció múltiple i la
   de resposta oberta porten els mateixos camps; el que canvia és `mena` i què hi va
   a dins. Barrejar objectes de formes diferents dins d'un array és el que fa que el
   model se n'inventi la meitat.

I dues més són d'aquí, i surten de mesurar el primer prompt contra l'API (11/12/2026):

3. **L'ordre dels camps és l'ordre de la feina.** Amb `enunciat` primer i `cita`
   l'últim, ALIA escrivia la pregunta i després hi enganxava una línia qualsevol de
   la transcripció: 2 cites de 3 no tenien res a veure amb la pregunta (la pregunta
   era d'Eslovàquia i la cita, d'Itàlia). Per això ara **`cita` i `segon_resposta`
   van primer**: primer es tria la línia, i la pregunta es fa d'aquella línia.
4. **`resposta_bona` va abans que `correcta`.** El model va tornar `correcta: 2`
   («La cadena perpètua») amb `resposta_bona: "Dos anys de presó"`, que era l'opció
   1. Escrivint primer el text i després l'índex s'equivoca menys —i, passi el que
   passi, `services/questionari.py` no es creu l'índex: el recalcula a partir del
   text, i si no quadra, la pregunta no s'aprofita.

La `cita` es demana pel mateix motiu que a A-6 (CLAUDE.md §7). Aquí no és només
contra les invencions: la cita és el que permet localitzar el segment de la resposta
i, amb ell, desar un `segon_resposta` que es pot comprovar.
"""

from __future__ import annotations

SISTEMA = (
    "Ets un professor de català que prepara exercicis de comprensió a partir de vídeos. "
    "Les preguntes surten només del que es diu al vídeo, mai del teu coneixement previ. "
    "Respons sempre només amb JSON vàlid, sense cap text ni cap explicació al voltant."
)

_CAMPS = """Et dono la transcripció d'un vídeo en català. Cada línia porta davant, \
entre claudàtors, el segon on comença.

Has de fer EXACTAMENT 3 preguntes de comprensió, en aquest ordre:
1a i 2a: d'opció múltiple, amb 3 opcions cadascuna i una sola de correcta.
3a: de resposta oberta, que es pugui contestar amb una o dues frases.

Per a cada pregunta treballa SEMPRE en aquest ordre, i omple els camps en aquest ordre:
1. "cita": tria UNA línia de la transcripció que digui un fet clar i copia-la LLETRA \
PER LLETRA. No la reescriguis, no la retallis a mitja paraula i no hi posis cometes. \
Cada pregunta ha de sortir d'una línia DIFERENT. Evita enumeracions tallades entre \
dues línies. Tria tres fets independents, un del principi, un del mig i un del final.
2. "segon_resposta": el número que surt entre claudàtors davant d'aquella línia.
3. "mena": "opcions" a les dues primeres preguntes, "oberta" a la tercera.
4. "enunciat": una pregunta que es respongui AMB AQUELLA LÍNIA, en català planer i \
curta. A les dues primeres, comença per «Segons el vídeo,» i pregunta quin fet concret \
s'hi esmenta. Si la pregunta no es pot respondre llegint només la "cita", no serveix: canvia \
la pregunta o canvia de línia. No preguntis res que la línia no digui.
5. "opcions": a les de "mena" "opcions", una llista de 3 textos curts. Les tres han \
de ser creïbles i prou diferents entre elles, i les dues dolentes no poden ser certes \
segons el vídeo. Evita alternatives que també responguin bé la pregunta per coneixement \
general. Inventa les opcions incorrectes: els noms, llocs o xifres que hi posis NO \
han de sortir enlloc de la transcripció. No repeteixis les opcions incorrectes de la primera pregunta a la \
segona. A la pregunta oberta, una llista buida [].
6. "resposta_bona": a les d'opció múltiple, copia aquí el text EXACTE de l'opció bona, \
igual que l'has escrit a "opcions". A la pregunta oberta, què ha de dir una resposta \
correcta, en una o dues frases.
7. "correcta": a les d'opció múltiple, la posició de l'opció que acabes de copiar a \
"resposta_bona": 0 si és la primera, 1 si és la segona, 2 si és la tercera. Compta-les \
abans d'escriure el número. A la pregunta oberta, null.

No preguntis res sobre com està fet el vídeo, qui el narra ni sobre la transcripció: \
pregunta pel que s'hi explica."""

# Un exemple resolt i petit. Ensenya tres coses que el text sol no aguanta: que la
# feina comença per la cita, que `segon_resposta` surt dels claudàtors d'aquella
# línia i que `correcta` és la posició del text que hi ha a `resposta_bona`.
_EXEMPLE = """Exemple, amb un altre vídeo:
Transcripció:
[0.0] Avui obre el mercat de Nadal de la plaça Major.
[6.5] Hi haurà seixanta parades i estarà obert fins al vint-i-tres de desembre.
[14.2] L'any passat hi van passar més de vint mil persones.

[{"cita": "Hi haurà seixanta parades", "segon_resposta": 6.5, "mena": "opcions", \
"enunciat": "Segons el vídeo, quantes parades té el mercat?", \
"opcions": ["Setze", "Seixanta", "Dues-centes"], "resposta_bona": "Seixanta", \
"correcta": 1}, \
{"cita": "Avui obre el mercat de Nadal de la plaça Major.", "segon_resposta": 0.0, \
"mena": "opcions", "enunciat": "Segons el vídeo, on es fa el mercat de Nadal?", \
"opcions": ["A la plaça Major", "Al passeig del Riu", "Davant de l'estació"], \
"resposta_bona": "A la plaça Major", "correcta": 0}, \
{"cita": "L'any passat hi van passar més de vint mil persones.", "segon_resposta": 14.2, \
"mena": "oberta", "enunciat": "Com va anar el mercat l'any passat?", "opcions": [], \
"resposta_bona": "Hi van passar més de vint mil persones.", "correcta": null}]"""

_FORMAT = """Respon NOMÉS amb un array JSON de 3 elements, amb els camps en aquest \
ordre, sense cap objecte que l'embolcalli i sense text abans ni després:
[{"cita": "...", "segon_resposta": 0, "mena": "...", "enunciat": "...", \
"opcions": ["...", "...", "..."], "resposta_bona": "...", "correcta": 0}]"""

_CORRECCIO_JSON = (
    "La resposta anterior no s'ha pogut llegir com a JSON. "
    "Torna-hi i respon només amb l'array JSON, començant per [ i acabant per ], "
    "sense ```, sense comentaris i sense cap text al voltant."
)

_CORRECCIO_FORMA = (
    "La resposta anterior no tenia la forma demanada. Han de ser exactament 3 "
    "preguntes sobre tres fets diferents, sense repetir cap enunciat ni cap cita. "
    "Tria opcions incorrectes que NO surtin en cap línia de la transcripció. Fes "
    "les dues primeres amb \"mena\": \"opcions\", 3 opcions diferents i "
    "\"resposta_bona\" copiant el text EXACTE d'una de les 3 opcions; la tercera amb "
    "\"mena\": \"oberta\", \"opcions\": [] i \"resposta_bona\" explicant què ha de dir "
    "una resposta correcta. Totes han de portar \"cita\" copiada lletra per lletra "
    "d'una línia de la transcripció i \"segon_resposta\" amb el número d'aquella línia."
)

_CORRECCIONS = {"json": _CORRECCIO_JSON, "forma": _CORRECCIO_FORMA}


def missatges_questionari(
    titol: str,
    transcripcio: str,
    *,
    motiu: str | None = None,
) -> list[dict[str, str]]:
    """Les 3 preguntes d'una lliçó, en una sola crida.

    `transcripcio` ja ve numerada per segons (ho munta `services/questionari.py`).
    `motiu` és per què es reintenta: `None` la primera vegada, «json» si la resposta
    no es va poder llegir i «forma» si no eren 2 d'opcions + 1 d'oberta.
    """
    usuari = (
        f"{_CAMPS}\n\n"
        f"{_EXEMPLE}\n\n"
        f"{_FORMAT}\n\n"
        "Ara fes el mateix amb aquest vídeo:\n"
        f"Títol: {titol}\n"
        "Transcripció:\n"
        f"{transcripcio}"
    )
    correccio = _CORRECCIONS.get(motiu or "")
    if correccio:
        usuari = f"{usuari}\n\n{correccio}"
    return [
        {"role": "system", "content": SISTEMA},
        {"role": "user", "content": usuari},
    ]


def max_tokens_questionari() -> int:
    """Tres preguntes amb opcions i cites. Lluny dels 32 768 del context d'ALIA."""
    return 2200
