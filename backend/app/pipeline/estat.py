"""Progrés de la canonada desat a disc.

Si peta al tros 30 de 42, en tornar-hi no ha de recomençar pel 1: ni els talls ni les
crides a Whisper que ja s'han pagat. Això val sobretot per al precàlcul dels 20 vídeos,
on recomençar de zero costa la quota de tot l'equip.

El fitxer viu a `media/_treball/<id>/estat.json`, que no es versiona.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

VERSIO_ESTAT = 1
NOM_FITXER_ESTAT = "estat.json"


@dataclass(slots=True)
class TrosDesat:
    index: int
    inici: float
    fi: float
    fitxer: str
    text: str | None = None  # None = encara no transcrit; "" = transcrit i buit


@dataclass(slots=True)
class EstatCanonada:
    signatura: str
    durada: float
    trossos: list[TrosDesat] = field(default_factory=list)
    versio: int = VERSIO_ESTAT

    def pendents(self) -> list[TrosDesat]:
        return [tros for tros in self.trossos if tros.text is None]


def calcula_signatura(ruta_mitja: Path, parametres: dict[str, object]) -> str:
    """Identifica la feina: mateix fitxer i mateixos llindars, mateix tall.

    Si canvia qualsevol dels dos, l'estat anterior ja no serveix i es torna a tallar.
    """
    dades = ruta_mitja.stat()
    cru = json.dumps(
        {
            "fitxer": ruta_mitja.name,
            "mida": dades.st_size,
            "modificat": int(dades.st_mtime),
            **{clau: parametres[clau] for clau in sorted(parametres)},
        },
        sort_keys=True,
    )
    return hashlib.sha1(cru.encode("utf-8")).hexdigest()[:16]


def ruta_estat(carpeta_treball: Path) -> Path:
    return carpeta_treball / NOM_FITXER_ESTAT


def llegeix_estat(carpeta_treball: Path, signatura: str) -> EstatCanonada | None:
    """L'estat anterior, només si correspon a aquesta mateixa feina."""
    fitxer = ruta_estat(carpeta_treball)
    if not fitxer.is_file():
        return None
    try:
        cru = json.loads(fitxer.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if cru.get("versio") != VERSIO_ESTAT or cru.get("signatura") != signatura:
        return None
    try:
        return EstatCanonada(
            signatura=cru["signatura"],
            durada=float(cru["durada"]),
            trossos=[TrosDesat(**tros) for tros in cru["trossos"]],
            versio=VERSIO_ESTAT,
        )
    except (KeyError, TypeError, ValueError):
        return None


def desa_estat(carpeta_treball: Path, estat: EstatCanonada) -> None:
    """Escriu primer a un fitxer temporal: un Ctrl+C al mig no ha de deixar-lo trencat."""
    carpeta_treball.mkdir(parents=True, exist_ok=True)
    fitxer = ruta_estat(carpeta_treball)
    provisional = fitxer.with_suffix(".json.tmp")
    provisional.write_text(
        json.dumps(asdict(estat), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    provisional.replace(fitxer)
