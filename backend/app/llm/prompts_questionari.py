"""Prompt de tres preguntes tancades, basades en cites de la transcripció."""

from __future__ import annotations

SISTEMA = (
    "Ets un professor de català que prepara exercicis de comprensió a partir de vídeos. "
    "Les preguntes surten només del que es diu al vídeo, mai del teu coneixement previ. "
    "Respons sempre només amb JSON vàlid, sense cap text al voltant."
)

_CAMPS = """Et dono la transcripció d'un vídeo en català, amb el segon d'inici de cada línia.
Fes EXACTAMENT 3 preguntes d'opció múltiple: totes amb 3 opcions diferents i una sola correcta.
No facis cap pregunta de resposta lliure ni cap llista d'opcions buida.

Per a cada pregunta omple aquests camps EN AQUEST ORDRE:
1. "cita": copia LLETRA PER LLETRA una línia amb un fet clar de la transcripció.
Tria tres fets diferents, repartits entre el principi, el mig i el final.
2. "segon_resposta": el número entre claudàtors davant de la línia citada.
3. "mena": sempre "opcions".
4. "enunciat": pregunta curta en català planer, començant per «Segons el vídeo,».
La pregunta s'ha de poder respondre llegint només la cita. No demanis coneixement previ.
5. "opcions": una llista de tres textos curts, creïbles i diferents. Les alternatives
incorrectes no poden ser certes segons el vídeo ni aparèixer en la transcripció.
No reutilitzis els distractors entre preguntes.
6. "resposta_bona": copia el text EXACTE de l'opció correcta.
7. "correcta": la posició d'aquesta opció: 0, 1 o 2. Comprova que coincideix amb el text.
No repeteixis cap enunciat ni cap cita. Pregunta pel contingut que s'explica al vídeo."""

_EXEMPLE = """Exemple amb un altre vídeo:
[0.0] Avui obre el mercat de Nadal de la plaça Major.
[6.5] Hi haurà seixanta parades.
[14.2] L'any passat hi van passar més de vint mil persones.

[{"cita":"Avui obre el mercat de Nadal de la plaça Major.","segon_resposta":0.0,
"mena":"opcions","enunciat":"Segons el vídeo, on és el mercat?",
"opcions":["A la plaça Major","Al passeig del Riu","Davant de l'estació"],
"resposta_bona":"A la plaça Major","correcta":0},
{"cita":"Hi haurà seixanta parades.","segon_resposta":6.5,
"mena":"opcions","enunciat":"Segons el vídeo, quantes parades hi haurà?",
"opcions":["Setze","Seixanta","Dues-centes"],"resposta_bona":"Seixanta","correcta":1},
{"cita":"L'any passat hi van passar més de vint mil persones.","segon_resposta":14.2,
"mena":"opcions","enunciat":"Segons el vídeo, quants visitants hi va haver l'any passat?",
"opcions":["Més de cinc mil","Més de cinquanta mil","Més de vint mil"],
"resposta_bona":"Més de vint mil","correcta":2}]"""

_FORMAT = "Respon NOMÉS amb un array JSON de 3 elements, sense objecte embolcall ni text al voltant."
_CORRECCIONS = {
    "json": "La resposta anterior no era JSON llegible. Respon només amb un array JSON vàlid, sense ```.",
    "forma": "La resposta anterior no tenia la forma demanada. Fes exactament tres preguntes "
             "amb mena opcions, tres opcions diferents i una sola correcta cadascuna. "
             "No repeteixis enunciats ni cites. Els distractors no han de sortir a la transcripció. "
             "resposta_bona ha de copiar exactament una opció i correcta ha de ser el seu índex.",
}


def missatges_questionari(
    titol: str,
    transcripcio: str,
    *,
    motiu: str | None = None,
) -> list[dict[str, str]]:
    """Les 3 preguntes d'una lliçó, en una sola crida.

    `transcripcio` ja ve numerada per segons (ho munta `services/questionari.py`).
    `motiu` és per què es reintenta: `None` la primera vegada, «json» si la resposta
    no es va poder llegir i «forma» si no eren tres preguntes tancades.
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
