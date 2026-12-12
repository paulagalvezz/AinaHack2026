"""Proves d'A-5b i A-6: tot el que es pot comprovar sense tocar l'API.

**Cap prova d'aquest fitxer crida ALIA.** El que es prova és la part que decideix
què arriba a la targeta: llegir el JSON que torna el model (inclòs el trencat),
validar que la cita sigui literal, evitar que els dos blocs diguin el mateix, la
clau de cache i el filtre de paraules buides.

    backend\\.venv\\Scripts\\python.exe -m pytest backend/tests -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from app.llm.json_tolerant import (  # noqa: E402
    ErrorJson,
    ExplicacioCrua,
    extreu_json,
    llegeix_explicacions,
)
from app.llm.prompts import max_tokens_paraules, missatges_paraules  # noqa: E402
from app.services.explicacions import (  # noqa: E402
    TEXT_SENSE_MATIS,
    clau_cache,
    es_paraula_buida,
    explicacio_paraula_buida,
    filtra_paraules_buides,
    munta_explicacio,
    plantilla_per_defecte,
    valida_cita,
)

FRASE = (
    "Des de l'abril del dos mil cinc, allà es considera delicte bloquejar una "
    "carretera o una via de tren amb el propi cos, amb penes que poden arribar "
    "fins als dos anys de presó si s'actua en grup."
)


# ---------------------------------------------------------------------------
# Lectura i reparació del JSON
# ---------------------------------------------------------------------------


def _crua(**camps) -> ExplicacioCrua:
    base = {
        "terme": "delicte",
        "que_vol_dir": "Acció que la llei castiga.",
        "que_vol_dir_aqui": "Aquí vol dir que tallar una carretera passa a ser punible.",
        "sinonim_facil": "falta greu",
        "cita": "es considera delicte bloquejar una carretera",
    }
    base.update(camps)
    return ExplicacioCrua.model_validate(base)


def test_array_arrel_net():
    text = '[{"terme": "delicte", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}]'
    assert llegeix_explicacions(text)[0].terme == "delicte"


def test_treu_les_tanques_de_codi_i_el_text_del_voltant():
    text = 'Aquí tens:\n```json\n[{"terme": "x", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}]\n```\nJa està.'
    assert len(llegeix_explicacions(text)) == 1


def test_repara_la_clau_de_tancament_que_alia_oblida():
    """El cas mesurat: amb objecte embolcall el model no escriu l'últim `}`."""
    text = '{"explicacions": [{"terme": "x", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}]'
    explicacions = llegeix_explicacions(text)
    assert [e.terme for e in explicacions] == ["x"]


def test_repara_un_array_sense_tancar():
    text = '[{"terme": "x", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}'
    assert len(llegeix_explicacions(text)) == 1


def test_llenca_lelement_que_ha_quedat_a_mitges():
    text = (
        '[{"terme": "u", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}, '
        '{"terme": "dos", "que_vol_dir": "a'
    )
    explicacions = llegeix_explicacions(text)
    assert [e.terme for e in explicacions] == ["u"]


def test_la_coma_de_dins_dun_text_a_mitges_no_es_perd():
    text = '[{"terme": "u", "que_vol_dir": "primer, segon'
    dades = extreu_json(text)
    assert dades[0]["que_vol_dir"] == "primer, segon"


def test_un_objecte_sol_tambe_val():
    text = '{"terme": "x", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}'
    assert llegeix_explicacions(text)[0].terme == "x"


def test_sense_json_llenca_error():
    with pytest.raises(ErrorJson):
        llegeix_explicacions("No t'ho penso dir.")


def test_un_element_sense_els_camps_obligatoris_es_descarta():
    text = '[{"terme": "x"}, {"terme": "y", "que_vol_dir": "a", "que_vol_dir_aqui": "b"}]'
    assert [e.terme for e in llegeix_explicacions(text)] == ["y"]


def test_si_cap_element_valida_llenca_error():
    with pytest.raises(ErrorJson):
        llegeix_explicacions('[{"terme": "x", "que_vol_dir": "   "}]')


def test_els_camps_buits_opcionals_queden_a_none():
    crua = llegeix_explicacions(
        '[{"terme": "x", "que_vol_dir": "a", "que_vol_dir_aqui": "b", "sinonim_facil": "  ", "cita": ""}]'
    )[0]
    assert crua.sinonim_facil is None
    assert crua.cita is None


# ---------------------------------------------------------------------------
# La cita ha de ser literal
# ---------------------------------------------------------------------------


def test_cita_literal_es_manté():
    assert valida_cita("es considera delicte", FRASE) == "es considera delicte"


def test_cita_amb_cometes_del_model_es_neteja():
    """Mesurat: el model hi afegeix cometes baixes pel seu compte."""
    assert valida_cita("«es considera delicte»", FRASE) == "es considera delicte"
    assert valida_cita('  "es considera delicte"  ', FRASE) == "es considera delicte"


def test_cita_amb_una_altra_caixa_torna_el_text_de_la_frase():
    assert valida_cita("ES CONSIDERA DELICTE", FRASE) == "es considera delicte"


def test_cita_amb_els_espais_dun_altre_color_torna_el_text_de_la_frase():
    assert valida_cita("es   considera\n delicte", FRASE) == "es considera delicte"


def test_cita_reescrita_es_descarta():
    assert valida_cita("es considera un delicte bloquejar carreteres", FRASE) is None


def test_cita_inventada_es_descarta():
    assert valida_cita("A Itàlia hi ha penes de presó.", FRASE) is None


def test_cita_buida_o_absent():
    assert valida_cita(None, FRASE) is None
    assert valida_cita("   ", FRASE) is None
    assert valida_cita("«»", FRASE) is None


def test_la_cita_no_literal_no_tomba_lexplicacio():
    explicacio = munta_explicacio(_crua(cita="m'ho acabo d'inventar"), "delicte", FRASE)
    assert explicacio.cita is None
    assert explicacio.que_vol_dir


# ---------------------------------------------------------------------------
# Els dos blocs no poden dir el mateix (A-6)
# ---------------------------------------------------------------------------


def test_blocs_identics_no_es_pinten_dues_vegades():
    crua = _crua(que_vol_dir="Via pública.", que_vol_dir_aqui="Via pública.")
    explicacio = munta_explicacio(crua, "carretera", FRASE)
    assert explicacio.que_vol_dir == "Via pública."
    assert explicacio.que_vol_dir_aqui == TEXT_SENSE_MATIS


def test_blocs_iguals_llevat_de_majuscules_i_punt_final():
    crua = _crua(que_vol_dir="via pública", que_vol_dir_aqui="Via pública.")
    assert munta_explicacio(crua, "carretera", FRASE).que_vol_dir_aqui == TEXT_SENSE_MATIS


def test_blocs_diferents_es_respecten():
    explicacio = munta_explicacio(_crua(), "delicte", FRASE)
    assert explicacio.que_vol_dir != explicacio.que_vol_dir_aqui
    assert explicacio.que_vol_dir_aqui.startswith("Aquí vol dir")


def test_el_terme_es_el_que_ha_clicat_lusuari():
    explicacio = munta_explicacio(_crua(terme="DELICTES"), "delicte", FRASE)
    assert explicacio.terme == "delicte"


def test_el_sinonim_igual_al_terme_no_serveix():
    assert munta_explicacio(_crua(sinonim_facil="Delicte"), "delicte", FRASE).sinonim_facil is None


# ---------------------------------------------------------------------------
# Clau de cache
# ---------------------------------------------------------------------------


def test_la_clau_es_determinista():
    assert clau_cache("noticies", FRASE, "delicte") == clau_cache("noticies", FRASE, "delicte")


def test_la_clau_ignora_majuscules_i_puntuacio_de_la_paraula():
    assert clau_cache("noticies", FRASE, "Delicte") == clau_cache("noticies", FRASE, "delicte,")


def test_la_clau_ignora_els_espais_repetits_de_la_frase():
    assert clau_cache("noticies", "una   frase", "x") == clau_cache("noticies", "una frase", "x")


def test_la_clau_separa_paraules_lliçons_i_frases():
    claus = {
        clau_cache("noticies", FRASE, "delicte"),
        clau_cache("noticies", FRASE, "presó"),
        clau_cache("altra", FRASE, "delicte"),
        clau_cache("noticies", "una altra frase", "delicte"),
    }
    assert len(claus) == 4


# ---------------------------------------------------------------------------
# Paraules buides
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("paraula", ["el", "La", "dels", "amb", "per", "que", "hi", "ho", "n"])
def test_son_buides(paraula):
    assert es_paraula_buida(paraula)


@pytest.mark.parametrize(
    "paraula",
    ["delicte", "bloquejar", "penes", "presó", "és", "ha", "però", "perquè", "sota", "entre"],
)
def test_no_son_buides(paraula):
    """«és» no pot caure amb «es», i les preposicions amb contingut tampoc."""
    assert not es_paraula_buida(paraula)


def test_el_filtre_treu_les_buides_i_els_repetits_i_manté_lordre():
    paraules = ["El", "delicte", "de", "bloquejar", "el", "delicte"]
    assert filtra_paraules_buides(paraules) == ["delicte", "bloquejar"]


def test_lexplicacio_duna_paraula_buida_no_inventa_cap_definicio():
    explicacio = explicacio_paraula_buida("de")
    assert "«de»" in explicacio.que_vol_dir
    assert explicacio.cita is None
    assert explicacio.que_vol_dir != explicacio.que_vol_dir_aqui


# ---------------------------------------------------------------------------
# Plantilla per defecte i prompts
# ---------------------------------------------------------------------------


def test_la_plantilla_per_defecte_es_honesta():
    plantilla = plantilla_per_defecte("delicte")
    assert plantilla.terme == "delicte"
    assert "no s'ha pogut generar" in plantilla.que_vol_dir.lower()
    assert plantilla.cita is None
    assert plantilla.sinonim_facil is None


def test_el_prompt_demana_array_arrel_i_no_posa_limit_de_paraules():
    usuari = missatges_paraules(["delicte"], FRASE)[1]["content"]
    assert "array JSON" in usuari
    assert FRASE in usuari
    assert "«delicte»" in usuari
    # Les dues coses mesurades contra l'API que no s'han de tornar a trencar.
    assert "embolcalli" in usuari
    assert "màxim" not in usuari.lower()


def test_el_reintent_afegeix_la_correccio():
    normal = missatges_paraules(["delicte"], FRASE)[1]["content"]
    reintent = missatges_paraules(["delicte"], FRASE, reintent=True)[1]["content"]
    assert len(reintent) > len(normal)
    assert "JSON" in reintent


def test_el_sostre_de_tokens_creix_amb_les_paraules_i_no_es_dispara():
    assert max_tokens_paraules(1) < max_tokens_paraules(8) <= 8192
    assert max_tokens_paraules(100) == 8192
