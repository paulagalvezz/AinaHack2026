from __future__ import annotations

import hashlib

from app.llm.client_aina import demana_traduccio
from app.services import usuaris
from app.services.idiomes import NOMS_SALAMANDRA

ORIGEN = "ca"


def prompt_salamandra(text: str, idioma: str) -> str:
    o, d = NOMS_SALAMANDRA[ORIGEN], NOMS_SALAMANDRA[idioma]
    # Format exacte que exigeix SalamandraTA, espais inclosos.
    return f"Translate the following text from {o} into {d}.\n{o}: {text} \n{d}: "


async def tradueix(text: str, idioma: str) -> str:
    clau = hashlib.sha256(text.encode("utf-8")).hexdigest()
    desada = usuaris.traduccio_desada(clau, idioma)
    if desada is not None:
        return desada
    traduccio = (await demana_traduccio(prompt_salamandra(text, idioma))).strip()
    usuaris.desa_traduccio(clau, idioma, traduccio)
    return traduccio
