import re

from cliente import alia_json
from translate import IDIOMES, NOMS_IDIOMA, tradueix

PUNTUACIO = " ,.;:!?¿¡«»\"()…"

SYSTEM_DEFINICIO = (
    "Ets un professor de català per a persones estrangeres. "
    "Expliques el significat de paraules catalanes segons el context exacte on apareixen. "
    "Respons només amb un objecte JSON vàlid, sense cap text abans ni després."
)


def defineix(frase: str, paraula: str, idioma: str = "es") -> dict:
    paraula = paraula.strip(PUNTUACIO)
    # La frase viene de la transcripción completa y puede no contener la palabra exacta de la ventana
    frase_marcada, n = re.subn(rf"(?<!\w){re.escape(paraula)}(?!\w)", lambda m: f"«{m.group(0)}»", frase, count=1,
                               flags=re.IGNORECASE)
    nom_idioma = f"{NOMS_IDIOMA[idioma]} ({IDIOMES[idioma]})"

    # Las descripciones van fuera del JSON: dentro, ALIA a veces las copia como valor
    prompt = f'''Frase: "{frase_marcada if n else frase}"
Paraula: «{paraula}»

Camps que has d'omplir:
- nom_original: la paraula tal com apareix a la frase
- tipus: la categoria gramatical, només una paraula: nom, verb, adjectiu, adverbi, preposició, conjunció, determinant, pronom o altres
- nom_traduit: la traducció de la paraula en {nom_idioma}, tenint en compte el context de la frase, 1 a 3 paraules
- definicio: què vol dir la paraula en aquesta frase, en català, màxim 25 paraules

Respon només amb aquest JSON:
{{"nom_original": "...", "tipus": "...", "nom_traduit": "...", "definicio": "..."}}'''

    d = alia_json(
        [{"role": "system", "content": SYSTEM_DEFINICIO}, {"role": "user", "content": prompt}],
        max_tokens=300,
    )
    definicio = d.get("definicio", "")
    return {
        "nom_original": d.get("nom_original", paraula),
        "tipus": d.get("tipus", ""),
        "nom_traduit": d.get("nom_traduit", ""),
        "definicio": definicio,
        "definicio_traduida": tradueix(definicio, idioma) if definicio and idioma != "ca" else definicio,
    }
