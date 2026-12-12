"""Importa JSON ja transcrits sense cridar models ni calcular temps nous.

Per defecte només informa. --desa importa en una transacció a una BD existent.
Els registres existents es conserven sencers, encara que la font tingui més dades.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path


BD = Path(__file__).resolve().parents[2] / "data" / "transcripcions.db"
TAULES = ("finestres", "segments", "frases", "paraules")
COLUMNES = {
    "videos": {"id", "titol", "url", "categoria", "durada", "text_sencer"},
    "finestres": {"video_id", "id", "start", "end", "text"},
    "segments": {"video_id", "id", "start", "end", "text", "finestra_id", "paraula_inici", "paraula_fi"},
    "frases": {"video_id", "id", "text"},
    "paraules": {"video_id", "idx", "w", "start", "end", "finestra_id", "segment_id", "frase_id"},
}


def _temps(valor: object) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError("Els temps han de ser nombres.")
    if not math.isfinite(valor) or valor < 0:
        raise ValueError("Els temps han de ser finits i positius o zero.")
    return float(valor)


def _text(valor: object) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError("La font conté text buit o absent.")
    if "[bastida]" in valor.casefold() or "no és transcripció real" in valor.casefold():
        raise ValueError("No es poden importar transcripcions de bastida.")
    return valor


def prepara(ruta: Path) -> dict:
    dades = json.loads(ruta.read_text(encoding="utf-8-sig"))
    if not isinstance(dades, dict):
        raise ValueError("Cal un JSON de lliçó o de transcripció, no un índex de vídeos.")
    ident = _text(dades.get("video_id") or dades.get("id"))
    titol = _text(dades.get("titol"))
    durada = _temps(dades.get("durada"))
    originals = dades.get("segments")
    if not isinstance(originals, list) or not originals:
        raise ValueError("La font no conté segments transcrits.")
    segments = []
    anterior = 0.0
    for original in originals:
        inici = _temps(original.get("inici", original.get("start")))
        fi = _temps(original.get("fi", original.get("end")))
        if not anterior <= inici < fi <= durada:
            raise ValueError("Segments desordenats, solapats o fora de la durada.")
        text = _text(original.get("text"))
        paraules = original.get("words", [])
        if not isinstance(paraules, list):
            raise ValueError("El camp words ha de ser una llista.")
        comprovades = []
        ultima = inici
        for paraula in paraules:
            a, b = _temps(paraula.get("start")), _temps(paraula.get("end"))
            if not ultima <= a < b <= fi:
                raise ValueError("Temps de paraula desordenats o fora del segment.")
            comprovades.append((_text(paraula.get("w")), a, b))
            ultima = b
        segments.append((inici, fi, text, comprovades))
        anterior = fi
    return {"id": ident, "titol": titol, "durada": durada,
            "url": dades.get("font_url") or dades.get("url"),
            "categoria": dades.get("categoria") or dades.get("tematica"),
            "segments": segments}


def importa(rutes: list[Path], bd: Path = BD, desa: bool = False) -> list[dict]:
    # Es valida tot abans d'obrir una transacció; mai no es crea una BD per error.
    fonts = [prepara(ruta) for ruta in rutes]
    mode = "rw" if desa else "ro"
    with closing(sqlite3.connect(f"{bd.resolve().as_uri()}?mode={mode}", uri=True)) as con:
        for taula, esperades in COLUMNES.items():
            presents = {fila[1] for fila in con.execute(f"PRAGMA table_info({taula})")}
            if not esperades <= presents:
                raise ValueError(f"Esquema incompatible a {taula}; no s'ha modificat.")
        if desa:
            con.execute("BEGIN IMMEDIATE")
        try:
            resultats, vistos, urls_vistes = [], set(), set()
            for ruta, font in zip(rutes, fonts):
                ident, url = font["id"], font["url"]
                existent = con.execute(
                    "SELECT id FROM videos WHERE id = ? OR (? IS NOT NULL AND url = ?)",
                    (ident, url, url),
                ).fetchone()
                if existent or ident in vistos or (url and url in urls_vistes):
                    resultats.append({"font": str(ruta), "id": existent[0] if existent else ident,
                                      "estat": "conservat"})
                    continue
                if any(con.execute(f"SELECT 1 FROM {t} WHERE video_id = ? LIMIT 1", (ident,)).fetchone()
                       for t in TAULES):
                    raise ValueError(f"Hi ha dades orfes de {ident}; cal revisar-les abans d'importar.")
                vistos.add(ident)
                if url:
                    urls_vistes.add(url)
                n_paraules = sum(len(s[3]) for s in font["segments"])
                resultats.append({"font": str(ruta), "id": ident,
                                  "estat": "importat" if desa else "pendent",
                                  "segments": len(font["segments"]), "paraules_amb_temps": n_paraules})
                if not desa:
                    continue
                con.execute("INSERT INTO videos (id,titol,url,categoria,durada,text_sencer) VALUES (?,?,?,?,?,?)",
                            (ident, font["titol"], url, font["categoria"], font["durada"],
                             " ".join(s[2] for s in font["segments"])))
                idx = 0
                for i, (inici, fi, text, paraules) in enumerate(font["segments"]):
                    con.execute("INSERT INTO finestres (video_id,id,start,end,text) VALUES (?,?,?,?,?)",
                                (ident, i, inici, fi, text))
                    con.execute("INSERT INTO segments (video_id,id,start,end,text,finestra_id,paraula_inici,paraula_fi) VALUES (?,?,?,?,?,?,?,?)",
                                (ident, i, inici, fi, text, i, idx if paraules else None,
                                 idx + len(paraules) - 1 if paraules else None))
                    con.execute("INSERT INTO frases (video_id,id,text) VALUES (?,?,?)", (ident, i, text))
                    for w, a, b in paraules:
                        con.execute("INSERT INTO paraules (video_id,idx,w,start,end,finestra_id,segment_id,frase_id) VALUES (?,?,?,?,?,?,?,?)",
                                    (ident, idx, w, a, b, i, i, i))
                        idx += 1
            if desa:
                con.commit()
            return resultats
        except BaseException:
            con.rollback()
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fonts", type=Path, nargs="+", help="JSON reals seleccionats explícitament")
    parser.add_argument("--bd", type=Path, default=BD)
    parser.add_argument("--desa", action="store_true", help="Desa; per defecte només informa")
    args = parser.parse_args()
    try:
        print(json.dumps(importa(args.fonts, args.bd, args.desa), ensure_ascii=True, indent=2))
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"No s'ha importat: {error}\n")


if __name__ == "__main__":
    main()
