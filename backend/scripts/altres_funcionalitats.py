from cliente import alia_json
from translate import IDIOMES, NOMS_IDIOMA

PUNTUACIO = " ,.;:!?¿¡«»\"()…"

SYSTEM = (
    "Ets un professor de català per a persones estrangeres i un expert en gramàtica catalana. "
    "Respons només amb un objecte JSON vàlid, sense cap text abans ni després."
)

CATEGORIES = ["nom", "verb", "adjectiu", "adverbi", "preposició", "conjunció", "determinant", "pronom", "altres"]
FUNCIONS = [
    "subjecte", "nucli del predicat", "complement directe", "complement indirecte", "atribut",
    "complement circumstancial de lloc", "complement circumstancial de temps", "complement circumstancial de manera",
    "complement circumstancial", "complement de règim", "complement predicatiu", "complement del nom",
    "complement de l'adjectiu", "determinant", "nexe", "altres",
]


def _demana(prompt: str, max_tokens: int = 1000) -> dict:
    return alia_json([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                     max_tokens=max_tokens)


def simplifica_frase(frase: str) -> str:
    prompt = f'''Frase: "{frase}"

Reescriu la frase en un català més senzill d'estructura, sense canviar-ne el significat:
- Substitueix els pronoms febles (el, la, els, les, li, ho, en, hi...) pel que representen, si apareix a la frase.
  Si no se sap a què es refereixen, deixa'ls.
- Ordre directe: subjecte, verb i complements.
- Divideix les frases molt llargues en frases curtes.
- No afegeixis ni treguis informació, i mantén el vocabulari.

Exemples:
- "La carta, la vaig enviar ahir." → "Vaig enviar la carta ahir."
- "Vaig comprar pomes i en vaig menjar dues." → "Vaig comprar pomes i vaig menjar dues pomes."

Respon només amb aquest JSON:
{{"frase_simplificada": "..."}}'''
    return _demana(prompt, max_tokens=400).get("frase_simplificada", frase).strip()


def _tokens(frase: str) -> list[str]:
    return [t.strip(PUNTUACIO).lower() for t in frase.split()]


def paraules_dificils(frase: str, idioma: str = "es") -> list[dict]:
    nom_idioma = f"{NOMS_IDIOMA[idioma]} ({IDIOMES[idioma]})"
    prompt = f'''Frase: "{frase}"

Troba les paraules d'aquesta frase que són vocabulari de nivell B2 o superior per a algú que aprèn català.
No incloguis paraules de nivell bàsic (A1-B1), ni noms propis, ni articles, preposicions o conjuncions.
Per a cada paraula:
- paraula: tal com apareix a la frase
- sinonim: un sinònim més senzill en català, que encaixi en aquesta frase
- traduccio: la traducció de la paraula en {nom_idioma}, segons el context

Si no n'hi ha cap, retorna una llista buida.
Respon només amb aquest JSON:
{{"paraules": [{{"paraula": "...", "sinonim": "...", "traduccio": "..."}}]}}'''

    tokens = _tokens(frase)
    usades: set[int] = set()
    resultat = []
    for p in _demana(prompt).get("paraules", []):
        paraula = str(p.get("paraula", "")).strip(PUNTUACIO)
        # La posición la calculamos nosotros: el LLM no cuenta bien
        objectiu = paraula.lower()
        posicio = next((i for i, t in enumerate(tokens)
                        if i not in usades and objectiu in (t, t.split("'")[-1])), None)
        if posicio is None:
            continue
        usades.add(posicio)
        resultat.append({"paraula": paraula, "posicio": posicio,
                         "sinonim": str(p.get("sinonim", "")).strip(), "traduccio": str(p.get("traduccio", "")).strip()})
    return sorted(resultat, key=lambda r: r["posicio"])


def analisi_morfosintactica(frase: str) -> list[tuple[str, str, str]]:
    prompt = f'''Frase: "{frase}"

Fes l'anàlisi morfosintàctica de la frase, paraula per paraula i en ordre, sense saltar-ne cap ni incloure la puntuació.
Per a cada paraula:
- categoria: una d'aquestes: {", ".join(CATEGORIES)}
- funcio: la funció sintàctica de la paraula o del sintagma al qual pertany, una d'aquestes: {", ".join(FUNCIONS)}

Exemple per a "La Maria menja pomes al parc.":
{{"analisi": [
  {{"paraula": "La", "categoria": "determinant", "funcio": "subjecte"}},
  {{"paraula": "Maria", "categoria": "nom", "funcio": "subjecte"}},
  {{"paraula": "menja", "categoria": "verb", "funcio": "nucli del predicat"}},
  {{"paraula": "pomes", "categoria": "nom", "funcio": "complement directe"}},
  {{"paraula": "al", "categoria": "preposició", "funcio": "complement circumstancial de lloc"}},
  {{"paraula": "parc", "categoria": "nom", "funcio": "complement circumstancial de lloc"}}
]}}

Respon només amb el JSON.'''

    resultat = []
    for a in _demana(prompt, max_tokens=2500).get("analisi", []):
        paraula = str(a.get("paraula", "")).strip(PUNTUACIO)
        if not paraula:
            continue
        categoria = str(a.get("categoria", "")).strip().lower()
        funcio = str(a.get("funcio", "")).strip().lower()
        resultat.append((paraula, categoria if categoria in CATEGORIES else "altres",
                         funcio if funcio in FUNCIONS else "altres"))
    return resultat
