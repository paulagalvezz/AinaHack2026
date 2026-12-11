from cliente import alia_json
from translate import NOMS_IDIOMA

PUNTS_PER_ENCERT = 10

SYSTEM_QUIZ = (
    "Ets un professor de català per a persones estrangeres de nivell A2-B1. "
    "Crees preguntes de comprensió sobre un vídeo. Respons sempre i només amb un objecte JSON vàlid."
)


def valida_preguntes(preguntes: list[dict], n_opcions: int = 3) -> None:
    for p in preguntes:
        if not p.get("pregunta"):
            raise ValueError(f"Pregunta vacía: {p}")
        if len(p.get("opcions", [])) != n_opcions:
            raise ValueError(f"Se esperaban {n_opcions} opciones: {p}")
        if p.get("correcta") not in range(n_opcions):
            raise ValueError(f"Índice de respuesta correcta inválido: {p}")


def genera_preguntes(transcripcio: dict, idioma: str = "es", n: int = 3) -> dict:
    text = " ".join(s["text"] for s in transcripcio["segments"])
    prompt = f'''Aquesta és la transcripció d'un vídeo titulat "{transcripcio.get('titol', '')}":

---
{text}
---

Crea {n} preguntes de comprensió tipus test sobre el contingut del vídeo.
Regles:
- Preguntes i opcions en català senzill.
- Cada pregunta té exactament 3 opcions i només una és correcta.
- La resposta correcta s'ha de poder deduir de la transcripció. Les incorrectes han de ser plausibles.
- Varia la posició de la resposta correcta.
- El camp "explicacio" en {NOMS_IDIOMA[idioma]}, màxim 20 paraules.

Respon amb aquest JSON:
{{"preguntes": [{{"pregunta": "...", "opcions": ["...", "...", "..."], "correcta": 0, "explicacio": "..."}}]}}'''

    quiz = alia_json(
        [{"role": "system", "content": SYSTEM_QUIZ}, {"role": "user", "content": prompt}],
        max_tokens=1500,
        temperature=0.3,
    )
    preguntes = quiz["preguntes"][:n]
    valida_preguntes(preguntes)
    return {"video_id": transcripcio.get("video_id"), "preguntes": preguntes}


def corregeix(quiz: dict, respostes: list[int]) -> dict:
    resultat = []
    for p, r in zip(quiz["preguntes"], respostes):
        resultat.append({
            "pregunta": p["pregunta"],
            "encert": r == p["correcta"],
            "correcta": p["opcions"][p["correcta"]],
            "explicacio": p["explicacio"],
        })
    encerts = sum(x["encert"] for x in resultat)
    return {"encerts": encerts, "total": len(resultat), "punts": encerts * PUNTS_PER_ENCERT, "detall": resultat}
