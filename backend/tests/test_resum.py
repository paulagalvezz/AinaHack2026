"""Proves de R-1 (resum de la lliçó): tot el que es pot comprovar sense tocar l'API.

**Cap prova d'aquest fitxer crida ALIA.** On cal una resposta del model, es
substitueix `demana_alia` per una funció que torna text escrit aquí mateix.

    backend\\.venv\\Scripts\\python.exe -m pytest backend/tests -q
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.contracte import Llico, Origen, Segment  # noqa: E402
from app.llm.json_tolerant import ErrorJson  # noqa: E402
from app.llm.prompts import max_tokens_resum, missatges_resum  # noqa: E402
from app.services import resum as servei  # noqa: E402

TRANSCRIPCIO = (
    "Al mercat del barri obrim a les vuit. Hi treballen famílies des de fa anys. "
    "Els veïns venen a comprar peix."
)
RESPOSTA_BONA = json.dumps([{
    "resum": "El vídeo parla del mercat del barri. Les parades obren aviat.",
    "punts": [
        {"cita": "Obrim a les vuit", "idea": "El mercat obre a les vuit."},
        {"cita": "Hi treballen famílies des de fa anys", "idea": "Hi treballen famílies."},
        {"cita": "Els veïns venen a comprar peix.", "idea": "Els veïns hi compren peix."},
    ],
}])


def _llico(textos: list[str], id_llico: str = "proves") -> Llico:
    return Llico(
        id=id_llico,
        titol="Lliçó de proves",
        origen=Origen.CATALEG,
        llicencia="CC BY",
        durada=60.0,
        tematica="proves",
        nivell="A2",
        mitja_url="/media/proves.mp4",
        segments=[Segment(inici=i * 2.0, fi=i * 2.0 + 1.9, text=text) for i, text in enumerate(textos)],
    )


@pytest.fixture(autouse=True)
def _cache_neta():
    servei.buida_cache()
    yield
    servei.buida_cache()


# ---------------------------------------------------------------------------
# Lectura de la resposta del model
# ---------------------------------------------------------------------------


def test_el_muntatge_des_dun_json_valid():
    cru = servei.llegeix_resum(RESPOSTA_BONA)
    muntat = servei.munta_resum(cru, TRANSCRIPCIO)
    assert muntat.resum.startswith("El vídeo parla del mercat")
    assert len(muntat.punts) == 3
    assert muntat.punts[0] == "El mercat obre a les vuit."


def test_les_tanques_de_codi_i_el_text_del_voltant_no_molesten():
    text = f"Aquí tens:\n```json\n{RESPOSTA_BONA}\n```\nJa està."
    assert servei.llegeix_resum(text).punts


def test_un_objecte_sol_tambe_val():
    text = '{"resum": "Va del mercat.", "punts": ["Obre aviat."]}'
    assert servei.llegeix_resum(text).resum == "Va del mercat."


def test_un_embolcall_amb_la_llista_a_dins_tambe_val():
    text = '{"resums": [{"resum": "Va del mercat.", "punts": []}]}'
    assert servei.llegeix_resum(text).resum == "Va del mercat."


def test_filtra_punts_sense_cita_repetits_o_que_no_surten_al_video():
    punt = {"cita": "Obrim a les vuit", "idea": " Obre aviat. "}
    punts = [None, "", 42, {"idea": "Sense cita"}, punt, punt,
             {"cita": "Hi venen fruita tallada", "idea": "Venen fruita."}]
    cru = servei.llegeix_resum(json.dumps({"resum": "Va del mercat.", "punts": punts}))
    assert servei.munta_resum(cru, TRANSCRIPCIO).punts == ["Obre aviat."]


def test_la_cita_pot_contenir_un_fragment_literal_amb_els_extrems_reformulats():
    cru = servei.llegeix_resum(json.dumps({
        "resum": "Va del mercat.",
        "punts": [{"cita": "Al poble, al mercat del barri obrim a les vuit del matí",
                   "idea": "Obre a les vuit."}],
    }))
    assert servei.munta_resum(cru, TRANSCRIPCIO).punts == ["Obre a les vuit."]


@pytest.mark.parametrize("valor", ["  ", None, 42, {}, ["text"]])
def test_un_resum_buit_o_que_no_es_text_no_valida(valor):
    with pytest.raises(ErrorJson):
        servei.llegeix_resum(json.dumps([{"resum": valor, "punts": []}]))


def test_sense_json_llenca_error():
    with pytest.raises(ErrorJson):
        servei.llegeix_resum("No t'ho penso dir.")


def test_els_punts_de_sobres_es_retallen():
    punts = [{"cita": "Obrim a les vuit", "idea": f"punt {i}"} for i in range(12)]
    cru = servei.llegeix_resum(json.dumps({"resum": "Va del mercat.", "punts": punts}))
    assert servei.munta_resum(cru, TRANSCRIPCIO).punts == [f"punt {i}" for i in range(4)]


# ---------------------------------------------------------------------------
# El JSON il·legible acaba en plantilla per defecte
# ---------------------------------------------------------------------------


def _fals_alia(respostes: list[str], crides: list[list[dict[str, str]]]):
    async def fals(missatges, *, max_tokens=900, temperatura=0.1):  # noqa: ANN001, ARG001
        crides.append(missatges)
        return respostes[min(len(crides) - 1, len(respostes) - 1)]

    return fals


def test_el_json_illegible_reintenta_un_cop_i_acaba_en_plantilla(monkeypatch):
    crides: list[list[dict[str, str]]] = []
    monkeypatch.setattr(servei, "demana_alia", _fals_alia(["no penso respondre"], crides))

    resultat, codi = asyncio.run(servei._genera("Una transcripció qualsevol."))

    assert codi == servei.CODI_RESPOSTA_ILLEGIBLE
    assert resultat.resum == servei.TEXT_PLANTILLA
    assert resultat.punts == []
    # Una crida i **un sol** reintent (CLAUDE.md §7), i el segon porta la correcció.
    assert len(crides) == 2
    assert len(crides[1][1]["content"]) > len(crides[0][1]["content"])


def test_el_reintent_salva_la_resposta_quan_la_segona_es_bona(monkeypatch):
    crides: list[list[dict[str, str]]] = []
    monkeypatch.setattr(servei, "demana_alia", _fals_alia(["???", RESPOSTA_BONA], crides))

    resultat, codi = asyncio.run(servei._genera(TRANSCRIPCIO))

    assert codi == servei.CODI_OK
    assert resultat.punts


# ---------------------------------------------------------------------------
# Retall per llargada
# ---------------------------------------------------------------------------


def test_la_transcripcio_curta_no_es_retalla():
    text, retallada = servei.text_transcripcio(_llico(["Hola.", "Com va?"]))
    assert text == "Hola. Com va?"
    assert retallada is False


def test_la_transcripcio_llarga_es_retalla_i_ho_diu():
    paraula = "paraula "
    llargues = [paraula * 500] * 10  # molt per sobre del topall
    text, retallada = servei.text_transcripcio(_llico(llargues))
    assert retallada is True
    assert len(text) <= servei.MAXIM_CARACTERS_TRANSCRIPCIO
    # Es talla per un espai, mai enmig d'una paraula, i no s'hi afegeix res.
    assert text.endswith("paraula")


def test_una_llico_sense_segments_no_te_transcripcio():
    text, retallada = servei.text_transcripcio(_llico([]))
    assert text == ""
    assert retallada is False


def test_la_llico_sense_transcripcio_llenca_lerror_del_domini(monkeypatch):
    monkeypatch.setattr(servei, "obte_llico", lambda _: _llico(["   ", ""]))
    with pytest.raises(servei.ErrorResum) as error:
        asyncio.run(servei.obte_resum("buida"))
    assert error.value.codi == "SENSE_TRANSCRIPCIO"
    assert error.value.missatge


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


def test_la_clau_es_determinista_i_separa_llicons_i_transcripcions():
    assert servei.clau_cache("a", "text") == servei.clau_cache("a", "text")
    assert servei.clau_cache("a", "text") != servei.clau_cache("b", "text")
    assert servei.clau_cache("a", "text") != servei.clau_cache("a", "un altre text")


def test_la_cache_desa_el_que_ha_sortit_be():
    comptador = {"n": 0}

    async def fabrica():
        comptador["n"] += 1
        return servei.Resum(resum="Va del mercat.", punts=[]), servei.CODI_OK

    async def prova():
        await servei._amb_cache("clau", fabrica)
        return await servei._amb_cache("clau", fabrica)

    resultat, codi = asyncio.run(prova())
    assert codi == servei.CODI_OK
    assert resultat.resum == "Va del mercat."
    assert comptador["n"] == 1


def test_la_cache_no_desa_les_fallades():
    """Si no es desa la fallada, «Torna-ho a provar» torna a demanar-ho de veritat."""
    comptador = {"n": 0}

    async def fabrica():
        comptador["n"] += 1
        return servei.plantilla_per_defecte(), servei.CODI_RESPOSTA_ILLEGIBLE

    async def prova():
        await servei._amb_cache("clau", fabrica)
        await servei._amb_cache("clau", fabrica)

    asyncio.run(prova())
    assert comptador["n"] == 2


def test_dues_peticions_alhora_comparteixen_la_crida():
    comptador = {"n": 0}

    async def fabrica():
        comptador["n"] += 1
        await asyncio.sleep(0)
        return servei.Resum(resum="Va del mercat.", punts=[]), servei.CODI_OK

    async def prova():
        return await asyncio.gather(
            servei._amb_cache("clau", fabrica),
            servei._amb_cache("clau", fabrica),
        )

    resultats = asyncio.run(prova())
    assert comptador["n"] == 1
    assert all(codi == servei.CODI_OK for _, codi in resultats)


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------


def test_el_prompt_demana_array_arrel_i_porta_la_transcripcio():
    usuari = missatges_resum("Una transcripció qualsevol.")[1]["content"]
    assert "array JSON" in usuari
    assert "embolcalli" in usuari
    assert "Una transcripció qualsevol." in usuari
    for camp in ("resum", "punts", "cita", "idea"):
        assert f'"{camp}"' in usuari


def test_el_prompt_exigeix_que_tot_surti_de_la_transcripcio():
    usuari = missatges_resum("Una transcripció qualsevol.")[1]["content"]
    assert "EN LA TRANSCRIPCIÓ" in usuari
    assert "tallada" in usuari


def test_el_reintent_afegeix_la_correccio():
    normal = missatges_resum("Text.")[1]["content"]
    reintent = missatges_resum("Text.", reintent=True)[1]["content"]
    assert len(reintent) > len(normal)
    assert "JSON" in reintent


def test_el_sostre_de_tokens_es_raonable():
    assert 600 <= max_tokens_resum() <= 8192
