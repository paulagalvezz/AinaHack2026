import re

from cliente import alia_json
from translate import NOMS_IDIOMA

PUNTUACIO = " ,.;:!?¿¡«»\"()…"

SYSTEM_DEFINICIO = (
    "Ets un professor de català per a persones estrangeres. "
    "Expliques el significat de paraules catalanes segons el context exacte on apareixen. "
    "Respons sempre i només amb un objecte JSON vàlid, sense cap text abans ni després."
)


def defineix(frase: str, paraula: str, idioma: str = "es") -> dict:
    paraula = paraula.strip(PUNTUACIO)
    # La frase viene de la transcripción completa y puede no contener la palabra exacta de la ventana
    frase_marcada, n = re.subn(rf"(?<!\w){re.escape(paraula)}(?!\w)", lambda m: f"«{m.group(0)}»", frase, count=1,
                               flags=re.IGNORECASE)
    nom_idioma = NOMS_IDIOMA[idioma]

    prompt = f'''Frase: "{frase_marcada if n else frase}"
Paraula: «{paraula}»

Explica què vol dir «{paraula}» EN AQUESTA FRASE concreta. Escriu els camps "significat", "traduccio" i "nota" en {nom_idioma}.
Respon amb aquest JSON:
{{
  "paraula": "{paraula}",
  "lema": "forma de diccionari en català (infinitiu si és un verb, singular masculí si és nom o adjectiu)",
  "categoria": "nom | verb | adjectiu | adverbi | preposició | conjuncio | determinant | altres",
  "significat": "explicació del significat en aquest context, en {nom_idioma}, màxim 25 paraules",
  "traduccio": "només la traducció de la paraula, 1 a 3 paraules en {nom_idioma}",
  "exemple": "una altra frase curta en català amb el mateix significat",
  "nota": "si és un verb conjugat: temps i persona; si no, una pista útil o cadena buida. En {nom_idioma}"
}}'''

    return alia_json(
        [{"role": "system", "content": SYSTEM_DEFINICIO}, {"role": "user", "content": prompt}],
        max_tokens=600,
    )
