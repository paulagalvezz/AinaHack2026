"""Llegir el JSON que torna ALIA encara que vingui una mica trencat.

Dues coses passen de veritat i estan mesurades contra l'API: el model embolcalla el
JSON amb ``` i, quan se li demana un objecte, s'oblida la clau de tancament final.
Demanem array arrel justament per això (vegeu `prompts.py`), però el lector repara
igualment els tancaments que faltin: costa deu línies i estalvia una crida.

Reparar **no vol dir inventar**: només s'afegeixen tancaments i es llença l'element
que hagi quedat a mitges. Si el que queda no valida contra l'esquema, qui crida fa un
reintent i després passa a la plantilla per defecte (CLAUDE.md §7).
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

_TANCA = {"[": "]", "{": "}"}


class ErrorJson(Exception):
    """La resposta del model no s'ha pogut llegir com a JSON."""


class ExplicacioCrua(BaseModel):
    """L'esquema que ha de complir cada element de l'array que torna ALIA.

    No és el contracte `Explicacio`: això és el que diu el model, encara sense validar
    la cita ni comparar els dos blocs. La conversió la fa `services/explicacions.py`.
    """

    model_config = ConfigDict(extra="ignore")

    terme: str = ""
    que_vol_dir: str
    que_vol_dir_aqui: str
    sinonim_facil: str | None = None
    cita: str | None = None

    @field_validator("terme", "que_vol_dir", "que_vol_dir_aqui", mode="before")
    @classmethod
    def _text(cls, valor: Any) -> str:
        return str(valor).strip() if valor is not None else ""

    @field_validator("sinonim_facil", "cita", mode="before")
    @classmethod
    def _text_opcional(cls, valor: Any) -> str | None:
        if valor is None:
            return None
        net = str(valor).strip()
        return net or None

    @field_validator("que_vol_dir", "que_vol_dir_aqui")
    @classmethod
    def _no_buit(cls, valor: str) -> str:
        if not valor:
            raise ValueError("camp buit")
        return valor


def _escaneja(fragment: str) -> tuple[list[str], bool]:
    """Torna els tancaments pendents (de dins cap enfora) i si ha quedat obert un text."""
    pila: list[str] = []
    en_cadena = False
    escapa = False

    for caracter in fragment:
        if en_cadena:
            if escapa:
                escapa = False
            elif caracter == "\\":
                escapa = True
            elif caracter == '"':
                en_cadena = False
            continue
        if caracter == '"':
            en_cadena = True
        elif caracter in _TANCA:
            pila.append(_TANCA[caracter])
        elif caracter in ("]", "}") and pila:
            pila.pop()

    return pila, en_cadena


def _tanca(fragment: str) -> str:
    pila, en_cadena = _escaneja(fragment)
    if en_cadena:
        # La coma de la cua és contingut del text, no un separador: no es toca.
        return fragment + '"' + "".join(reversed(pila))
    net = fragment.rstrip().rstrip(",")
    return net + "".join(reversed(pila))


def _candidats(fragment: str):
    yield fragment
    yield _tanca(fragment)

    # L'element de la cua pot haver quedat a mitges: es llença sencer i es tanca el
    # que queda. Val més una explicació menys que un objecte a mig escriure.
    ultim = max(fragment.rfind("}"), fragment.rfind("]"))
    if ultim > 0:
        yield _tanca(fragment[: ultim + 1])


def extreu_json(text: str) -> Any:
    """Treu els ``` i el text del voltant i torna l'estructura, reparant tancaments."""
    net = re.sub(r"```+\s*(?:json)?", "", text).strip()

    inicis = [posicio for posicio in (net.find("["), net.find("{")) if posicio != -1]
    if not inicis:
        raise ErrorJson("La resposta del model no conté cap JSON.")

    fragment = net[min(inicis) :]
    for candidat in _candidats(fragment):
        try:
            return json.loads(candidat)
        except (json.JSONDecodeError, ValueError):
            continue

    raise ErrorJson("La resposta del model no s'ha pogut llegir com a JSON.")


def llegeix_explicacions(text: str) -> list[ExplicacioCrua]:
    """Text cru d'ALIA → llista validada contra l'esquema. Llença `ErrorJson` si no.

    S'accepta també un objecte embolcall amb una llista a dins, o un sol objecte, per
    si el model s'aparta del format demanat.
    """
    dades = extreu_json(text)

    if isinstance(dades, dict):
        llistes = [valor for valor in dades.values() if isinstance(valor, list)]
        dades = llistes[0] if llistes else [dades]

    if not isinstance(dades, list):
        raise ErrorJson("La resposta del model no és una llista d'explicacions.")

    explicacions: list[ExplicacioCrua] = []
    for element in dades:
        if not isinstance(element, dict):
            continue
        try:
            explicacions.append(ExplicacioCrua.model_validate(element))
        except ValueError:
            continue

    if not explicacions:
        raise ErrorJson("Cap de les explicacions del model compleix l'esquema.")
    return explicacions
