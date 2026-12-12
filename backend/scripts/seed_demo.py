from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services import auth, estadistiques, llicons, punts, usuaris  # noqa: E402

EMAIL_PER_DEFECTE = "demo@aprencatala.cat"
NOM = "Demo"
MAXIM_PARAULES = 47
BENVINGUDA = 150

# Escrites a mà, sense ALIA: traducció a l'espanyol, definició i, en alguns casos, sinònim.
DICCIONARI: list[tuple[str, str, str, str, str | None]] = [
    ("temperatura", "nom", "temperatura", "Grau de calor o de fred que fa.", None),
    ("ruixat", "nom", "chubasco", "Pluja forta i curta.", "xàfec"),
    ("plovent", "verb", "lloviendo", "Mentre cau pluja.", None),
    ("indrets", "nom", "lugares", "Llocs concrets.", "llocs"),
    ("impostos", "nom", "impuestos", "Diners que es paguen a l'Administració.", None),
    ("gregal", "nom", "viento del nordeste", "Vent que bufa del nord-est.", None),
    ("variable", "adjectiu", "variable", "Que canvia sovint.", "canviant"),
    ("recaptació", "nom", "recaudación", "Diners que es recullen, sobretot d'impostos.", None),
    ("boirina", "nom", "neblina", "Boira lleugera i poc espessa.", None),
    ("xifres", "nom", "cifras", "Nombres que expressen una quantitat.", "nombres"),
    ("contraban", "nom", "contrabando", "Comerç de mercaderies d'amagat, sense pagar impostos.", None),
    ("comarques", "nom", "comarcas", "Divisions del territori més grans que un municipi.", None),
    ("ennuvolat", "adjectiu", "nublado", "Cobert de núvols.", "tapat"),
    ("apujar", "verb", "subir", "Fer que una cosa sigui més alta o més cara.", "augmentar"),
    ("núvols", "nom", "nubes", "Masses de gotes d'aigua suspeses a l'aire.", None),
    ("preocupen", "verb", "preocupan", "Fan patir o inquieten.", None),
    ("mínimes", "adjectiu", "mínimas", "Les més petites d'un conjunt.", None),
    ("increment", "nom", "incremento", "Augment d'una quantitat.", "augment"),
    ("desembocadura", "nom", "desembocadura", "Lloc on un riu arriba al mar.", None),
    ("renunciant", "verb", "renunciando", "Deixant de voler o de fer servir una cosa.", None),
    ("aïllada", "adjectiu", "aislada", "Separada de les altres.", None),
    ("il·legals", "adjectiu", "ilegales", "Que la llei no permet.", None),
    ("puntuals", "adjectiu", "puntuales", "Que passen només en llocs o moments concrets.", None),
    ("fiscalitat", "nom", "fiscalidad", "Conjunt d'impostos i de normes per cobrar-los.", None),
    ("aiguat", "nom", "aguacero", "Pluja molt intensa.", None),
    ("progressius", "adjectiu", "progresivos", "Que es fan a poc a poc.", "graduals"),
    ("previsió", "nom", "previsión", "El que s'espera que passarà.", None),
    ("cèntims", "nom", "céntimos", "Parts d'un euro.", None),
    ("similar", "adjectiu", "similar", "Que s'assembla a una altra cosa.", None),
    ("influeix", "verb", "influye", "Té efecte sobre una altra cosa.", None),
    ("alterat", "adjectiu", "agitado", "Mogut, agitat; es diu del mar.", None),
    ("picadura", "nom", "picadura", "Tabac tallat per fer cigarretes a mà.", None),
    ("jornada", "nom", "jornada", "Dia, pensat com a temps d'activitat.", None),
    ("nicotina", "nom", "nicotina", "Substància addictiva del tabac.", None),
    ("contacte", "nom", "contacto", "Relació o comunicació entre persones o coses.", None),
    ("permetria", "verb", "permitiría", "Deixaria fer una cosa.", None),
    ("màximes", "adjectiu", "máximas", "Les més altes d'un conjunt.", None),
    ("reforma", "nom", "reforma", "Canvi per millorar una cosa.", None),
    ("parlem", "verb", "hablamos", "Diem coses amb paraules.", None),
    ("llibres", "nom", "libros", "Obres escrites i impreses.", None),
    ("habitació", "nom", "habitación", "Cambra d'una casa.", None),
    ("cadira", "nom", "silla", "Seient amb respatller per a una persona.", None),
    ("resposta", "nom", "respuesta", "El que es diu per contestar una pregunta.", None),
    ("passejar", "verb", "pasear", "Caminar per distreure's.", None),
    ("especialment", "adverbi", "especialmente", "Sobretot, d'una manera especial.", None),
    ("absolutament", "adverbi", "absolutamente", "Del tot.", None),
    ("deliciosa", "adjectiu", "deliciosa", "Que té molt bon gust.", None),
    ("infinitament", "adverbi", "infinitamente", "Sense límit, moltíssim.", None),
    ("comprat", "verb", "comprado", "Adquirit pagant.", None),
]

_MOT = re.compile(r"[^\W\d_]+(?:[·'’-][^\W\d_]+)*")
_ELISIO = re.compile(r"^(?:l|d|s|m|t|n)['’]")


def _mots(text: str) -> set[str]:
    return {_ELISIO.sub("", mot.lower()) for mot in _MOT.findall(text)}


def _moment(dies_enrere: int, hora: int = 18) -> str:
    return datetime.combine(date.today() - timedelta(days=dies_enrere), time(hora)).isoformat()


def _usuari(email: str, contrasenya: str) -> int:
    fila = usuaris.per_email(email)
    if fila is not None:
        return fila["id"]
    sal = auth.nova_sal()
    return usuaris.crea_usuari(NOM, email, auth.hash_contrasenya(contrasenya, sal), sal)["id"]


def sembra(email: str, contrasenya: str) -> dict[str, int]:
    usuari_id = _usuari(email, contrasenya)
    triades = [llicons.obte_llico(resum.id) for resum in llicons.llista_resums()[:4]]
    triades = [llico for llico in triades if llico is not None]
    completades, comencades = triades[:2], triades[2:]

    with usuaris.obre() as con:
        for i, llico in enumerate(triades):
            completada = llico in completades
            con.execute(
                "INSERT OR IGNORE INTO progres_video (usuari_id, id_llico, segon, completat, actualitzat)"
                " VALUES (?, ?, ?, ?, ?)",
                (usuari_id, llico.id, llico.durada if completada else round(llico.durada * 0.4, 1),
                 int(completada), _moment(6 - 2 * i)),
            )
            if completada:
                for moneda, quantitat in punts.VIDEO_COMPLETAT.items():
                    punts.afegeix_moviment(con, usuari_id, moneda, quantitat, "video_completat",
                                           f"demo:video:{llico.id}", _moment(6 - 2 * i))
                if not con.execute(
                    "SELECT 1 FROM quiz_resultats WHERE usuari_id = ? AND id_llico = ?",
                    (usuari_id, llico.id),
                ).fetchone():
                    con.execute(
                        "INSERT INTO quiz_resultats (usuari_id, id_llico, encerts, total, puntuat, data)"
                        " VALUES (?, ?, ?, ?, 1, ?)",
                        (usuari_id, llico.id, 4 - i, 5, _moment(6 - 2 * i, 19)),
                    )

        punts.afegeix_moviment(con, usuari_id, "espurnes", BENVINGUDA, "benvinguda", "demo:benvinguda", _moment(6, 9))

        on_surt = [(llico, index, _mots(segment.text)) for llico in triades for index, segment in enumerate(llico.segments)]
        afegides = 0
        for paraula, tipus, traduccio, definicio, sinonim in DICCIONARI:
            lloc = next(((llico, index) for llico, index, mots in on_surt if paraula in mots), None)
            if lloc is None or afegides >= MAXIM_PARAULES:
                continue
            llico, index = lloc
            moment = _moment(afegides % 7, 10 + afegides % 8)
            usuaris.desa_paraula(con, usuari_id, {
                "id_llico": llico.id, "segment": index, "paraula": paraula, "tipus": tipus,
                "traduccio": traduccio, "definicio": definicio, "sinonim": sinonim, "data": moment,
            })
            punts.afegeix_moviment(con, usuari_id, "xp", punts.PARAULA_NOVA["xp"], "paraula_nova",
                                   f"demo:paraula:{llico.id}:{paraula}", moment)
            afegides += 1

    saldos = punts.saldos(usuari_id)
    return {
        "xp": saldos["xp"],
        "nivell": punts.nivell(saldos["xp"]),
        "espurnes": saldos["espurnes"],
        "ratxa": punts.ratxa(usuari_id),
        "paraules": usuaris.compta_paraules(usuari_id),
        "minuts": estadistiques.estadistiques(usuari_id)["minuts"],
    }


def main(argv: list[str] | None = None) -> int:
    analitzador = argparse.ArgumentParser(description="Carrega el perfil de demostració.")
    analitzador.add_argument("--email", default=EMAIL_PER_DEFECTE)
    analitzador.add_argument("--contrasenya", default=os.environ.get("AINAHACK_DEMO_CONTRASENYA"))
    arguments = analitzador.parse_args(argv)
    if not arguments.contrasenya or len(arguments.contrasenya) < 8:
        analitzador.error("cal --contrasenya o AINAHACK_DEMO_CONTRASENYA, d'almenys 8 caràcters")
    resum = sembra(arguments.email.strip().lower(), arguments.contrasenya)
    print(f"Perfil de demostració: {arguments.email}")
    for clau, valor in resum.items():
        print(f"  {clau:<9}{valor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
