"""Els prompts d'ALIA. Un per tasca; la resta del mòdul no en sap res.

A-7 (clic a la frase) serà una funció més aquí sota, amb els mateixos camps de
sortida: ni el client ni el lector de JSON s'han de tocar per afegir-la.

Dues coses d'aquests prompts estan comprovades contra l'API i **no s'han de
«millorar»** sense tornar-ho a mesurar:

1. **Array arrel, no objecte embolcall.** Demanant `{"explicacions": [...]}` ALIA
   s'oblida la clau de tancament final (3 de 3 proves, amb lots de 4 i de 8, amb
   `finish_reason` «stop»: no és que es talli per tokens). Amb `[{...}]`, 8 de 8.
2. **Cap límit de paraules a `que_vol_dir_aqui`.** Amb «màxim 15 paraules», 7 de 8
   explicacions tornaven amb `que_vol_dir` i `que_vol_dir_aqui` idèntics. Sense
   límit, 2 de 8. El límit fa que el model col·lapsi els dos blocs en un, i això
   buida A-6.
"""

from __future__ import annotations

SISTEMA = (
    "Ets un professor de català que ajuda gent que està aprenent la llengua. "
    "Expliques què volen dir les paraules a partir de la frase concreta on apareixen, "
    "amb paraules planeres. "
    "Respons sempre només amb JSON vàlid, sense cap text ni cap explicació al voltant."
)

_CAMPS = """Per a cada paraula has d'omplir aquests camps:
- "terme": la paraula, tal com te l'he donada.
- "que_vol_dir": què vol dir la paraula en general, fora de cap context, en català planer.
- "que_vol_dir_aqui": de què parla la paraula EN AQUESTA FRASE: a qui o a què es \
refereix i què hi aporta. No pot dir el mateix que "que_vol_dir"; si ho repeteixes, la \
resposta no serveix. Parla del que passa a la frase, no de la paraula en abstracte.
- "sinonim_facil": una paraula o expressió curta, més fàcil, que es podria posar al \
seu lloc en aquesta frase.
- "cita": un fragment curt COPIAT LLETRA PER LLETRA de la frase que sostingui \
l'explicació. No hi posis cometes, no el retallis a mitja paraula i no el reescriguis."""

# Un exemple resolt. Serveix sobretot per ensenyar què vol dir que els dos blocs han
# de ser diferents: dit només amb paraules, el model els col·lapsa sovint.
_EXEMPLE = """Exemple, amb una altra frase:
Frase del vídeo: "Va agafar el tren de bon matí per arribar a temps a la feina."
Paraules a explicar: «agafar»
[{"terme": "agafar", "que_vol_dir": "Posar una cosa a la mà o fer-se-la seva.", \
"que_vol_dir_aqui": "Aquí no parla de les mans: vol dir que va pujar al tren i el va \
fer servir per anar a la feina.", "sinonim_facil": "pujar a", "cita": "Va agafar el tren de bon matí"}]"""

_FORMAT = """Respon NOMÉS amb un array JSON, sense cap objecte que l'embolcalli i sense \
text abans ni després:
[{"terme": "...", "que_vol_dir": "...", "que_vol_dir_aqui": "...", "sinonim_facil": "...", "cita": "..."}]"""

_CORRECCIO = (
    "La resposta anterior no s'ha pogut llegir com a JSON. "
    "Torna-hi i respon només amb l'array JSON, començant per [ i acabant per ], "
    "sense ```, sense comentaris i sense cap text al voltant."
)


def missatges_paraules(
    paraules: list[str],
    frase: str,
    *,
    reintent: bool = False,
) -> list[dict[str, str]]:
    """Explicació d'una o més paraules d'una mateixa frase, en una sola crida.

    La llista existeix perquè agrupar és la norma del projecte (CLAUDE.md §6); el clic
    a la paraula la fa servir amb un sol element.
    """
    llista = ", ".join(f"«{paraula}»" for paraula in paraules)
    usuari = (
        f"{_CAMPS}\n\n"
        f"{_EXEMPLE}\n\n"
        f"{_FORMAT}\n\n"
        "Ara fes el mateix amb això:\n"
        f'Frase del vídeo: "{frase}"\n'
        f"Paraules a explicar: {llista}"
    )
    if reintent:
        usuari = f"{usuari}\n\n{_CORRECCIO}"
    return [
        {"role": "system", "content": SISTEMA},
        {"role": "user", "content": usuari},
    ]


def max_tokens_paraules(quantes: int) -> int:
    """Prou marge per a cada explicació, i molt lluny dels 32 768 del context."""
    return min(8192, 400 + 350 * max(1, quantes))
