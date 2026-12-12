from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.services import llicons, usuaris

RARESES = ("comuna", "poc-comuna", "rara")
_TIPUS_POC_COMUNS = ("verb", "adj", "adv")
MAXIM_PENDENTS = 6


def raresa(sinonim: str | None, tipus: str | None) -> str:
    if sinonim and sinonim.strip():
        return "rara"
    if (tipus or "").strip().lower().startswith(_TIPUS_POC_COMUNS):
        return "poc-comuna"
    return "comuna"


def _durades() -> dict[str, float]:
    return {resum.id: resum.durada for resum in llicons.llista_resums()}


def _primers_quiz(con, usuari_id: int) -> dict[str, dict[str, int]]:
    files = con.execute(
        "SELECT id_llico, encerts, total FROM quiz_resultats WHERE id IN"
        " (SELECT MIN(id) FROM quiz_resultats WHERE usuari_id = ? GROUP BY id_llico)",
        (usuari_id,),
    ).fetchall()
    return {f["id_llico"]: {"encerts": f["encerts"], "total": f["total"]} for f in files}


def estadistiques(usuari_id: int, avui: date | None = None) -> dict[str, Any]:
    dia_final = avui or date.today()
    dies = [(dia_final - timedelta(days=d)).isoformat() for d in range(6, -1, -1)]
    durades = _durades()
    with usuaris.obre() as con:
        progres = con.execute(
            "SELECT id_llico, segon, completat FROM progres_video WHERE usuari_id = ?", (usuari_id,)
        ).fetchall()
        quiz = _primers_quiz(con, usuari_id)
        xp_per_dia = dict(
            con.execute(
                "SELECT substr(data, 1, 10), SUM(quantitat) FROM moviments"
                " WHERE usuari_id = ? AND moneda = 'xp' AND substr(data, 1, 10) >= ?"
                " GROUP BY substr(data, 1, 10)",
                (usuari_id, dies[0]),
            ).fetchall()
        )
    segons = sum(min(f["segon"], durades.get(f["id_llico"], f["segon"])) for f in progres)
    return {
        "paraules_noves": usuaris.compta_paraules(usuari_id),
        "minuts": round(segons / 60),
        "videos_completats": sum(1 for f in progres if f["completat"]),
        "videos_comencats": sum(1 for f in progres if not f["completat"]),
        "quiz": {
            "fets": len(quiz),
            "encerts": sum(q["encerts"] for q in quiz.values()),
            "total": sum(q["total"] for q in quiz.values()),
        },
        "activitat_7_dies": [{"data": dia, "xp": xp_per_dia.get(dia, 0)} for dia in dies],
    }


def paraules(usuari_id: int, filtre_raresa: str | None = None, id_llico: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM paraules_usuari WHERE usuari_id = ?"
    params: list[Any] = [usuari_id]
    if id_llico:
        sql += " AND id_llico = ?"
        params.append(id_llico)
    with usuaris.obre() as con:
        files = con.execute(sql + " ORDER BY data DESC, rowid DESC", params).fetchall()

    per_llico: dict[str, Any] = {}
    resultat = []
    for fila in files:
        r = raresa(fila["sinonim"], fila["tipus"])
        if filtre_raresa and r != filtre_raresa:
            continue
        if fila["id_llico"] not in per_llico:
            per_llico[fila["id_llico"]] = llicons.obte_llico(fila["id_llico"])
        llico = per_llico[fila["id_llico"]]
        segment = fila["segment"]
        segon = (
            llico.segments[segment].inici
            if llico and segment is not None and 0 <= segment < len(llico.segments)
            else None
        )
        resultat.append(
            {
                **{k: fila[k] for k in ("paraula", "id_llico", "segment", "tipus", "traduccio", "definicio", "sinonim", "data")},
                "titol_llico": llico.titol if llico else None,
                "segon": segon,
                "raresa": r,
            }
        )
    return resultat


def llicons_usuari(usuari_id: int) -> dict[str, Any]:
    resums = {resum.id: resum for resum in llicons.llista_resums()}
    with usuaris.obre() as con:
        progres = con.execute(
            "SELECT id_llico, segon, completat, actualitzat FROM progres_video"
            " WHERE usuari_id = ? ORDER BY actualitzat DESC",
            (usuari_id,),
        ).fetchall()
        quiz = _primers_quiz(con, usuari_id)
    meves = [
        {
            "id": f["id_llico"],
            "titol": resums[f["id_llico"]].titol,
            "tematica": resums[f["id_llico"]].tematica,
            "durada": resums[f["id_llico"]].durada,
            "estat": "completat" if f["completat"] else "començat",
            "segon": f["segon"],
            "actualitzat": f["actualitzat"],
            "quiz": quiz.get(f["id_llico"]),
        }
        for f in progres
        if f["id_llico"] in resums
    ]
    vistes = {f["id_llico"] for f in progres}
    pendents = [resum for id_llico, resum in resums.items() if id_llico not in vistes][:MAXIM_PENDENTS]
    return {"meves": meves, "pendents": pendents}
