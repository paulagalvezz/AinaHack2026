"""Precàlcul d'una lliçó a partir d'un fitxer de vídeo o d'àudio local.

Deixa el mitjà a `media/<id>.<ext>` i la lliçó a `catalog/<id>.json`, sempre validada
contra el contracte abans d'escriure-la.

Exemples (PowerShell, des de l'arrel del repositori):

    # Només el tall: no cal clau d'API
    backend\\.venv\\Scripts\\python.exe backend\\scripts\\precalcula.py `
        bibliotecaVideos\\noticias.mp4 --id noticies --sense-transcripcio

    # Sencer, amb transcripció
    $env:AINA_API_KEY = "..."
    backend\\.venv\\Scripts\\python.exe backend\\scripts\\precalcula.py `
        bibliotecaVideos\\noticias.mp4 --id noticies --titol "Noticies" --tematica Actualitat
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TextIO

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.contracte import Llico, Origen  # noqa: E402
from app.pipeline.ffmpeg_eines import ErrorFfmpeg  # noqa: E402
from app.pipeline.fusio import DURADA_MAXIMA_FUSIO_S  # noqa: E402
from app.pipeline.muntatge import MetadadesLlico, construeix_llico  # noqa: E402
from app.pipeline.talls import (  # noqa: E402
    DURADA_MAXIMA_TROS_S,
    DURADA_MINIMA_SILENCI_S,
    DURADA_MINIMA_TROS_S,
    SOROLL_SILENCI_DB,
)
from app.pipeline.transcripcio import (  # noqa: E402
    PAUSA_ENTRE_PETICIONS_S,
    SIMULTANIES_PER_DEFECTE,
    ErrorTranscripcio,
    obte_clau_api,
)
from app.sources.fitxer_local import ErrorFont, prepara_fitxer_local  # noqa: E402

ARREL_REPO = ARREL_BACKEND.parent
CARPETA_CATALEG = ARREL_REPO / "catalog"
CARPETA_MITJANS = ARREL_REPO / "media"
CARPETA_TREBALL = CARPETA_MITJANS / "_treball"

LLICENCIA_PER_DEFECTE = (
    "Pendent de confirmar. Els vídeos de la demo han de ser Creative Commons o propis."
)


def _arguments() -> argparse.ArgumentParser:
    analitzador = argparse.ArgumentParser(
        prog="precalcula",
        description="Converteix un fitxer local en una lliçó del catàleg.",
    )
    analitzador.add_argument("fitxer", type=Path, help="Ruta del vídeo o de l'àudio.")
    analitzador.add_argument("--id", dest="identificador", help="Identificador de la lliçó.")
    analitzador.add_argument("--titol", help="Títol que es veurà al catàleg.")
    analitzador.add_argument("--tematica", default="General", help="Temàtica de la lliçó.")
    analitzador.add_argument("--nivell", default="B1", help="Nivell indicatiu (A2, B1…).")
    analitzador.add_argument("--llicencia", default=LLICENCIA_PER_DEFECTE)
    analitzador.add_argument("--font-url", dest="font_url", help="URL d'origen, si en té.")
    analitzador.add_argument(
        "--sense-transcripcio",
        action="store_true",
        help="Fa tot el tall i deixa els segments amb els temps reals i el text buit.",
    )
    analitzador.add_argument(
        "--simultanies",
        type=int,
        default=SIMULTANIES_PER_DEFECTE,
        help=f"Crides alhora a l'API (per defecte {SIMULTANIES_PER_DEFECTE}).",
    )
    analitzador.add_argument(
        "--pausa",
        type=float,
        default=PAUSA_ENTRE_PETICIONS_S,
        help="Segons entre l'inici de dues peticions.",
    )
    analitzador.add_argument("--soroll", type=float, default=SOROLL_SILENCI_DB)
    analitzador.add_argument("--silenci-minim", type=float, default=DURADA_MINIMA_SILENCI_S)
    analitzador.add_argument("--tros-minim", type=float, default=DURADA_MINIMA_TROS_S)
    analitzador.add_argument("--tros-maxim", type=float, default=DURADA_MAXIMA_TROS_S)
    analitzador.add_argument(
        "--sense-fusio",
        action="store_true",
        help="No ajuntis els segments que el text diu que son una sola frase.",
    )
    analitzador.add_argument(
        "--fusio-maxima",
        type=float,
        default=DURADA_MAXIMA_FUSIO_S,
        help=f"Durada maxima d'un segment fusionat (per defecte {DURADA_MAXIMA_FUSIO_S:.0f} s).",
    )
    analitzador.add_argument(
        "--reinicia",
        action="store_true",
        help="Ignora el progrés desat i torna a tallar i transcriure des de zero.",
    )
    analitzador.add_argument(
        "--permet-llarg",
        action="store_true",
        help="Accepta mitjans de més de 5 minuts (fora de l'abast previst).",
    )
    analitzador.add_argument(
        "--origen",
        choices=[origen.value for origen in Origen],
        default=Origen.CATALEG.value,
        help="Valor del camp `origen` de la lliçó.",
    )
    return analitzador


def _resum(llico: Llico) -> str:
    if not llico.segments:
        return "  Cap segment generat."
    durades = [segment.fi - segment.inici for segment in llico.segments]
    cobertura = sum(durades)
    return (
        f"  {len(llico.segments)} segments · mitjana {cobertura / len(durades):.2f} s · "
        f"mínim {min(durades):.2f} s · màxim {max(durades):.2f} s\n"
        f"  Cobertura {cobertura:.2f} s de {llico.durada:.2f} s "
        f"({cobertura / llico.durada * 100:.1f} %)"
    )


def _consola_segura(fluxos: tuple[TextIO, ...] | None = None) -> None:
    """Que la consola no pugui tombar la canonada.

    Quan la sortida va a una canonada o a un fitxer, Python l'escriu amb la
    codificació del sistema —cp1252 a Windows— i un sol caràcter de fora, la
    fletxa del resum o un emoji que torni Whisper dins del text transcrit,
    llençava `UnicodeEncodeError` DESPRÉS d'haver pagat totes les crides a l'API.
    Primer provem UTF-8; si el terminal no el vol, que almenys substitueixi el
    caràcter en comptes d'avortar.
    """
    for flux in fluxos if fluxos is not None else (sys.stdout, sys.stderr):
        reconfigura = getattr(flux, "reconfigure", None)
        if reconfigura is None:
            continue
        try:
            reconfigura(encoding="utf-8", errors="replace")
        except (ValueError, OSError, AttributeError):
            try:
                reconfigura(errors="replace")
            except (ValueError, OSError, AttributeError):
                pass


def principal(argv: list[str] | None = None) -> int:
    opcions = _arguments().parse_args(argv)
    _consola_segura()

    try:
        # Primer de tot: sense clau no hi ha res a fer, i val més saber-ho abans de
        # copiar 40 MB de vídeo i de passar-hi ffmpeg.
        if not opcions.sense_transcripcio:
            obte_clau_api()

        print(f"Es prepara el mitjà «{opcions.fitxer}»…")
        mitja = prepara_fitxer_local(
            opcions.fitxer,
            identificador=opcions.identificador,
            titol=opcions.titol,
            durada_maxima_s=None if opcions.permet_llarg else 5 * 60,
            carpeta_mitjans=CARPETA_MITJANS,
        )
        print(
            f"  id={mitja.id} · durada {mitja.durada:.2f} s · "
            f"{'només àudio' if mitja.nomes_audio else 'vídeo'} · {mitja.mitja_url}"
        )

        metadades = MetadadesLlico(
            id=mitja.id,
            titol=mitja.titol,
            origen=Origen(opcions.origen),
            llicencia=opcions.llicencia,
            tematica=opcions.tematica,
            nivell=opcions.nivell,
            mitja_url=mitja.mitja_url,
            nomes_audio=mitja.nomes_audio,
            font_url=opcions.font_url,
        )

        llico = construeix_llico(
            mitja.ruta_mitja,
            metadades,
            CARPETA_TREBALL / mitja.id,
            sense_transcripcio=opcions.sense_transcripcio,
            simultanies=opcions.simultanies,
            pausa=opcions.pausa,
            soroll_db=opcions.soroll,
            silenci_minim=opcions.silenci_minim,
            durada_minima=opcions.tros_minim,
            durada_maxima=opcions.tros_maxim,
            fusiona=not opcions.sense_fusio,
            fusio_maxima=opcions.fusio_maxima,
            reinicia=opcions.reinicia,
        )
    except (ErrorFont, ErrorFfmpeg, ErrorTranscripcio) as error:
        print(f"\nError: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAturat per l'usuari. El progrés fet fins ara queda desat.", file=sys.stderr)
        return 130

    # Validació extra abans d'escriure: el router del catàleg descarta en silenci
    # qualsevol JSON que no validi, i això seria molt pitjor de descobrir al navegador.
    llico = Llico.model_validate(llico.model_dump())

    CARPETA_CATALEG.mkdir(parents=True, exist_ok=True)
    desti = CARPETA_CATALEG / f"{llico.id}.json"
    desti.write_text(
        llico.model_dump_json(indent=2, exclude_none=False), encoding="utf-8"
    )

    print(_resum(llico))
    print(f"Lliçó desada a {desti}")
    if opcions.sense_transcripcio:
        print(
            "Avís: s'ha generat sense transcripció. Els segments tenen els temps reals "
            "i el text buit; torna a executar l'ordre sense --sense-transcripcio amb "
            "AINA_API_KEY definida i només farà les crides que falten."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
