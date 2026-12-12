"""Proves d'A-9: tot el que es pot comprovar sense tocar Matxa.

**Cap prova d'aquest fitxer crida l'API**: `sintetitza` se substitueix per un doble que
compta les crides.

    backend\\.venv\\Scripts\\python.exe -m pytest backend/tests -q
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.llm import client_matxa  # noqa: E402
from app.llm.client_aina import ErrorModel  # noqa: E402
from app.services import audio_paraules as ap  # noqa: E402

WAV = b"RIFF\x00\x00\x00\x00WAVEfmt "

def test_clau_determinista_i_normalitzada():
    assert ap.clau_audio("delicte", 1.0) == ap.clau_audio("delicte", 1.0)
    # La puntuació i la caixa no canvien el so.
    assert ap.clau_audio("Delicte,", 1.0) == ap.clau_audio("delicte", 1.0)
    assert ap.clau_audio("  delicte ", 1.0) == ap.clau_audio("delicte", 1.0)

def test_clau_diferent_per_paraula_i_per_velocitat():
    assert ap.clau_audio("delicte", 1.0) != ap.clau_audio("delicte", 0.7)
    assert ap.clau_audio("delicte", 1.0) != ap.clau_audio("penes", 1.0)

def test_nom_de_fitxer_i_url():
    clau = ap.clau_audio("penes", 0.7)
    assert ap.url_audio("penes", 0.7) == f"/media/audio-paraules/{clau}.wav"
    assert ap.ruta_audio("penes", 0.7).name == f"{clau}.wav"

def test_genera_dos_fitxers_i_el_segon_cop_no_crida(tmp_path, monkeypatch):
    crides: list[tuple[str, float]] = []

    async def fals(text: str, *, velocitat: float = 1.0) -> bytes:
        crides.append((text, velocitat))
        return WAV

    monkeypatch.setattr(ap, "sintetitza", fals)
    monkeypatch.setattr(ap, "CARPETA_AUDIO", tmp_path)

    primer = asyncio.run(ap.obte_audios("penes"))
    assert sorted(v for _, v in crides) == [0.7, 1.0]
    assert primer.normal_url and primer.lent_url
    assert primer.normal_url != primer.lent_url
    assert len(list(tmp_path.glob("*.wav"))) == 2
    assert not list(tmp_path.glob("*.tmp"))

    segon = asyncio.run(ap.obte_audios("Penes."))
    assert len(crides) == 2, "el fitxer ja és a disc: no s'ha de tornar a cridar Matxa"
    assert segon == primer

def test_dos_clics_alhora_comparteixen_la_crida(tmp_path, monkeypatch):
    crides: list[float] = []

    async def fals(text: str, *, velocitat: float = 1.0) -> bytes:
        crides.append(velocitat)
        await asyncio.sleep(0.05)
        return WAV

    monkeypatch.setattr(ap, "sintetitza", fals)
    monkeypatch.setattr(ap, "CARPETA_AUDIO", tmp_path)

    async def dos():
        return await asyncio.gather(ap.obte_audios("clic"), ap.obte_audios("clic"))

    asyncio.run(dos())
    assert len(crides) == 2

def test_si_en_falla_una_torna_laltra(tmp_path, monkeypatch):
    async def fals(text: str, *, velocitat: float = 1.0) -> bytes:
        if velocitat != 1.0:
            raise ErrorModel("El servei de veu no ha pogut respondre ara mateix.")
        return WAV

    monkeypatch.setattr(ap, "sintetitza", fals)
    monkeypatch.setattr(ap, "CARPETA_AUDIO", tmp_path)

    audios = asyncio.run(ap.obte_audios("només"))
    assert audios.normal_url is not None
    assert audios.lent_url is None

def test_si_fallen_les_dues_llenca_error_en_catala(tmp_path, monkeypatch):
    async def fals(text: str, *, velocitat: float = 1.0) -> bytes:
        raise ErrorModel("El servei de veu no ha pogut respondre ara mateix.")

    monkeypatch.setattr(ap, "sintetitza", fals)
    monkeypatch.setattr(ap, "CARPETA_AUDIO", tmp_path)

    with pytest.raises(ErrorModel) as e:
        asyncio.run(ap.obte_audios("res"))
    assert "veu" in e.value.missatge
    assert not list(tmp_path.glob("*"))

def test_un_fitxer_buit_no_compta_com_a_cache(tmp_path, monkeypatch):
    crides: list[float] = []

    async def fals(text: str, *, velocitat: float = 1.0) -> bytes:
        crides.append(velocitat)
        return WAV

    monkeypatch.setattr(ap, "sintetitza", fals)
    monkeypatch.setattr(ap, "CARPETA_AUDIO", tmp_path)
    ap.ruta_audio("buit", 1.0, tmp_path).write_bytes(b"")

    asyncio.run(ap.obte_audios("buit"))
    assert 1.0 in crides

def test_limit_per_minut_no_espera_i_diu_que_no():
    client_matxa.reinicia_limit()
    for _ in range(client_matxa.MAXIM_PER_MINUT):
        client_matxa._reserva_lloc()
    with pytest.raises(ErrorModel) as e:
        client_matxa._reserva_lloc()
    assert e.value.codi == "SATURAT"
    client_matxa.reinicia_limit()
