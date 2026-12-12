"""Proves de C-17: tot el que es pot comprovar sense tocar l'API.

**Cap prova d'aquest fitxer crida ALIA ni CatDecide.** El que es prova és el que
decideix què veu l'usuari: llegir el JSON que torna el model (inclòs el trencat),
recalcular quina opció és la bona a partir del text, comprovar `segon_resposta`
contra la lliçó, el reintent i la plantilla per defecte, la memòria cau i —el que
importa més— que un dubte de CatDecide no li costi la resposta a ningú.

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

from app.contracte import Llico, Origen, Segment  # noqa: E402
from app.llm.client_aina import ErrorModel  # noqa: E402
from app.llm.client_catdecide import (  # noqa: E402
    ErrorDecisio,
    PreguntaDecisio,
    RespostaDecisio,
    llegeix_respostes,
)
from app.llm.json_tolerant import ErrorJson  # noqa: E402
from app.llm.prompts_questionari import max_tokens_questionari, missatges_questionari  # noqa: E402
from app.services import questionari as Q  # noqa: E402

# ---------------------------------------------------------------------------
# Una lliçó de mentida, amb temps que es poden comprovar
# ---------------------------------------------------------------------------

SEGMENTS = [
    Segment(inici=0.0, fi=6.0, text="Avui obre el mercat de Nadal de la plaça Major."),
    Segment(inici=6.0, fi=14.0, text="Hi haurà seixanta parades i estarà obert fins al vint-i-tres de desembre."),
    Segment(inici=14.0, fi=22.0, text="L'any passat hi van passar més de vint mil persones."),
]


def llico_de_prova(segments: list[Segment] | None = None) -> Llico:
    return Llico(
        id="prova",
        titol="El mercat de Nadal",
        origen=Origen.CATALEG,
        llicencia="CC BY",
        durada=22.0,
        tematica="Societat",
        nivell="A2",
        mitja_url="/media/prova.mp4",
        segments=SEGMENTS if segments is None else segments,
    )


RESPOSTA_BONA = """[
 {"cita": "Hi haurà seixanta parades", "segon_resposta": 6.0, "mena": "opcions",
  "enunciat": "Quantes parades té el mercat?",
  "opcions": ["Setze", "Seixanta", "Dues-centes"],
  "resposta_bona": "Seixanta", "correcta": 1},
 {"cita": "Avui obre el mercat de Nadal de la plaça Major.", "segon_resposta": 0.0,
  "mena": "opcions", "enunciat": "On es fa el mercat?",
  "opcions": ["A la plaça Major", "Al passeig del Riu", "Davant de l'estació"],
  "resposta_bona": "A la plaça Major", "correcta": 0},
 {"cita": "L'any passat hi van passar més de vint mil persones.", "segon_resposta": 14.0,
  "mena": "oberta", "enunciat": "Com va anar el mercat l'any passat?", "opcions": [],
  "resposta_bona": "Hi van passar més de vint mil persones.", "correcta": null}
]"""


@pytest.fixture(autouse=True)
def _cache_neta():
    Q.buida_cache()
    yield
    Q.buida_cache()


# ---------------------------------------------------------------------------
# Lectura del JSON d'ALIA
# ---------------------------------------------------------------------------


def test_llegeix_les_tres_preguntes():
    crues = Q.llegeix_preguntes(RESPOSTA_BONA)
    assert len(crues) == 3
    assert crues[0].enunciat == "Quantes parades té el mercat?"
    assert crues[2].es_oberta()


def test_llegeix_amb_tanques_de_codi_i_text_al_voltant():
    crues = Q.llegeix_preguntes(f"Aquí tens les preguntes:\n```json\n{RESPOSTA_BONA}\n```\nGràcies!")
    assert len(crues) == 3


def test_llegeix_un_objecte_embolcall():
    cru = '{"preguntes": ' + RESPOSTA_BONA + "}"
    assert len(Q.llegeix_preguntes(cru)) == 3


def test_llegeix_salta_els_elements_que_no_validen():
    cru = '[{"enunciat": ""}, {"mena": "oberta", "enunciat": "Va bé?"}]'
    crues = Q.llegeix_preguntes(cru)
    assert len(crues) == 1
    assert crues[0].enunciat == "Va bé?"


def test_sense_json_llegible_llenca_errorjson():
    with pytest.raises(ErrorJson):
        Q.llegeix_preguntes("No puc respondre a això.")


def test_cap_pregunta_valida_llenca_errorjson():
    with pytest.raises(ErrorJson):
        Q.llegeix_preguntes('[{"enunciat": ""}, {"enunciat": "   "}]')


# ---------------------------------------------------------------------------
# Quina opció és la bona: mana el text, no l'índex del model
# ---------------------------------------------------------------------------


def crua_opcions(**canvis) -> Q.PreguntaCrua:
    base = {
        "mena": "opcions",
        "enunciat": "Quantes parades té el mercat?",
        "opcions": ["Setze", "Seixanta", "Dues-centes"],
        "resposta_bona": "Seixanta",
        "correcta": 1,
    }
    base.update(canvis)
    return Q.PreguntaCrua(**base)


def test_el_text_de_la_resposta_bona_mana_sobre_lindex():
    # El cas mesurat contra l'API: `correcta` deia 2 i el text deia l'opció 1.
    assert crua_opcions(correcta=2).index_correcte() == 1


def test_resposta_bona_amb_un_altre_format_encara_localitza_lopcio():
    assert crua_opcions(resposta_bona="«seixanta».").index_correcte() == 1


def test_resposta_bona_continguda_en_una_sola_opcio():
    assert crua_opcions(resposta_bona="Seixanta parades").index_correcte() == 1


def test_resposta_bona_que_no_es_cap_opcio_invalida_la_pregunta():
    assert crua_opcions(resposta_bona="Quaranta-dues").index_correcte() is None
    assert not crua_opcions(resposta_bona="Quaranta-dues").es_valida_amb_opcions()


def test_sense_resposta_bona_val_lindex_del_model():
    assert crua_opcions(resposta_bona=None, correcta=2).index_correcte() == 2


def test_lindex_fora_de_rang_no_val():
    assert crua_opcions(resposta_bona=None, correcta=7).index_correcte() is None


def test_opcions_repetides_invaliden_la_pregunta():
    repetides = crua_opcions(opcions=["Seixanta", "seixanta", "Setze"])
    assert repetides.index_correcte() is None


def test_calen_tres_opcions():
    assert crua_opcions(opcions=["Setze", "Seixanta"]).index_correcte() is None


def test_el_model_escriu_els_numeros_com_a_text():
    assert crua_opcions(resposta_bona=None, correcta="2").index_correcte() == 2


# ---------------------------------------------------------------------------
# Triar 2 d'opcions + 1 d'oberta
# ---------------------------------------------------------------------------


def test_tria_les_dues_i_loberta():
    amb_opcions, oberta = Q.tria_preguntes(Q.llegeix_preguntes(RESPOSTA_BONA))
    assert len(amb_opcions) == 2
    assert oberta.es_oberta()


def test_sense_pregunta_oberta_llenca_errorforma():
    crues = Q.llegeix_preguntes(RESPOSTA_BONA)[:2]
    with pytest.raises(Q.ErrorForma):
        Q.tria_preguntes(crues)


def test_amb_una_sola_pregunta_dopcions_llenca_errorforma():
    crues = Q.llegeix_preguntes(RESPOSTA_BONA)
    with pytest.raises(Q.ErrorForma):
        Q.tria_preguntes([crues[0], crues[2]])


def test_una_pregunta_sense_opcions_i_sense_mena_compta_com_a_oberta():
    crua = Q.PreguntaCrua(enunciat="De què parla el vídeo?")
    assert crua.es_oberta()


# ---------------------------------------------------------------------------
# `segon_resposta`: comprovat contra la lliçó, mai cregut
# ---------------------------------------------------------------------------


def test_la_cita_mana_sobre_el_numero_del_model():
    llico = llico_de_prova()
    crua = crua_opcions(cita="hi haurà SEIXANTA   parades", segon_resposta=99.0)
    assert Q.resol_segon(crua, llico) == 6.0


def test_sense_cita_val_el_numero_del_model_si_cau_dins_del_video():
    llico = llico_de_prova()
    assert Q.resol_segon(crua_opcions(cita=None, segon_resposta=14.0), llico) == 14.0


def test_un_numero_fora_de_la_durada_no_val():
    llico = llico_de_prova()
    assert Q.resol_segon(crua_opcions(cita=None, segon_resposta=900.0), llico) is None
    assert Q.resol_segon(crua_opcions(cita=None, segon_resposta=-3.0), llico) is None


def test_sense_cita_i_sense_numero_no_hi_ha_segon():
    llico = llico_de_prova()
    assert Q.resol_segon(crua_opcions(cita=None, segon_resposta=None), llico) is None


def test_una_cita_massa_curta_no_localitza_res():
    assert Q.index_de_la_cita("de", SEGMENTS) is None


def test_una_cita_reescrita_no_localitza_res():
    assert Q.index_de_la_cita("Hi haurà seixanta paradetes al mercat", SEGMENTS) is None


# ---------------------------------------------------------------------------
# La transcripció que se li dona al model
# ---------------------------------------------------------------------------


def test_la_transcripcio_porta_el_segon_davant_de_cada_linia():
    linies = Q.transcripcio_numerada(SEGMENTS).splitlines()
    assert linies[0].startswith("[0.0] Avui obre")
    assert linies[1].startswith("[6.0] Hi haurà")
    assert len(linies) == 3


def test_la_transcripcio_te_un_sostre():
    tallada = Q.transcripcio_numerada(SEGMENTS, maxim=60)
    assert len(tallada) <= 60
    assert tallada.startswith("[0.0]")


def test_els_segments_buits_no_hi_surten():
    amb_buit = [*SEGMENTS, Segment(inici=22.0, fi=23.0, text="   ")]
    assert len(Q.transcripcio_numerada(amb_buit).splitlines()) == 3


# ---------------------------------------------------------------------------
# Muntatge cap al contracte `Pregunta`
# ---------------------------------------------------------------------------


def test_munta_tres_preguntes_amb_loberta_al_final():
    llico = llico_de_prova()
    amb_opcions, oberta = Q.tria_preguntes(Q.llegeix_preguntes(RESPOSTA_BONA))
    questionari, context = Q.munta_questionari(amb_opcions, oberta, llico)

    assert questionari.codi == Q.CODI_OK
    assert len(questionari.preguntes) == 3
    assert [len(p.opcions) for p in questionari.preguntes] == [3, 3, 0]

    bones = [o.text for o in questionari.preguntes[0].opcions if o.correcta]
    assert bones == ["Seixanta"]
    assert questionari.preguntes[0].segon_resposta == 6.0
    assert context.resposta_bona == "Hi van passar més de vint mil persones."


def test_el_que_serveix_per_avaluar_no_viatja_amb_les_preguntes():
    llico = llico_de_prova()
    amb_opcions, oberta = Q.tria_preguntes(Q.llegeix_preguntes(RESPOSTA_BONA))
    questionari, _ = Q.munta_questionari(amb_opcions, oberta, llico)
    cru = questionari.model_dump_json()
    assert "resposta_bona" not in cru
    assert "Hi van passar més de vint mil persones" not in cru


def test_la_pregunta_oberta_es_la_que_no_porta_opcions():
    llico = llico_de_prova()
    amb_opcions, oberta = Q.tria_preguntes(Q.llegeix_preguntes(RESPOSTA_BONA))
    questionari, _ = Q.munta_questionari(amb_opcions, oberta, llico)
    assert questionari.preguntes[-1].opcions == []


# ---------------------------------------------------------------------------
# Plantilla per defecte
# ---------------------------------------------------------------------------


def test_la_plantilla_no_inventa_cap_opcio():
    llico = llico_de_prova()
    questionari, context = Q.plantilla_per_defecte(llico)
    assert questionari.codi == Q.CODI_PLANTILLA
    assert questionari == Q.plantilla_per_defecte(llico)[0]
    assert [len(p.opcions) for p in questionari.preguntes] == [3, 3, 0]
    assert questionari.preguntes[0].segon_resposta != questionari.preguntes[1].segon_resposta
    for pregunta in questionari.preguntes[:2]:
        assert len({o.text.casefold() for o in pregunta.opcions}) == 3
        assert all(o.text in context.context for o in pregunta.opcions)
        bona, = [o.text for o in pregunta.opcions if o.correcta]
        segment = next(s for s in llico.segments if s.inici == pregunta.segon_resposta)
        fragment = pregunta.enunciat.split("«")[1].removesuffix("»").strip("…")
        assert fragment.replace("___", bona) in segment.text
    assert questionari.preguntes[-1].enunciat == Q.ENUNCIAT_PLANTILLA
    assert questionari.preguntes[-1].segon_resposta is None
    # El context de l'avaluació surt de la transcripció de debò, no d'enlloc més.
    assert "seixanta parades" in context.context


def test_una_sola_frase_pot_donar_dos_buits_diferents():
    questionari, _ = Q.plantilla_per_defecte(llico_de_prova([SEGMENTS[0]]))
    assert len(questionari.preguntes) == 3
    assert len({p.enunciat for p in questionari.preguntes}) == 3


def test_si_falten_paraules_diferents_no_inventa_alternatives():
    llico = llico_de_prova([Segment(inici=0, fi=2, text="Hola, hola!")])
    questionari, _ = Q.plantilla_per_defecte(llico)
    assert [p.enunciat for p in questionari.preguntes] == [Q.ENUNCIAT_PLANTILLA]


# ---------------------------------------------------------------------------
# Generació: una crida, un reintent, i després la plantilla
# ---------------------------------------------------------------------------


def munta_alia(monkeypatch, respostes: list[str]) -> list[list[dict[str, str]]]:
    """Substitueix ALIA per una llista de respostes i desa els missatges enviats."""
    enviats: list[list[dict[str, str]]] = []
    cua = list(respostes)

    async def fals(missatges, *, max_tokens=0, **_):
        enviats.append(missatges)
        return cua.pop(0)

    monkeypatch.setattr(Q, "demana_alia", fals)
    return enviats


def munta_cataleg(monkeypatch, llico: Llico) -> None:
    monkeypatch.setattr(Q, "carrega_catalog", lambda: [llico])


def test_a_la_primera_no_hi_ha_reintent(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    enviats = munta_alia(monkeypatch, [RESPOSTA_BONA])
    questionari = asyncio.run(Q.obte_questionari("prova"))
    assert questionari.codi == Q.CODI_OK
    assert len(enviats) == 1


def test_un_json_trencat_es_reintenta_i_la_segona_val(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    enviats = munta_alia(monkeypatch, ["no sé respondre", RESPOSTA_BONA])
    questionari = asyncio.run(Q.obte_questionari("prova"))
    assert questionari.codi == Q.CODI_OK
    assert len(enviats) == 2
    # El segon missatge porta la correcció, el primer no.
    assert "no s'ha pogut llegir com a JSON" in enviats[1][-1]["content"]
    assert "no s'ha pogut llegir com a JSON" not in enviats[0][-1]["content"]


def test_dos_jsons_trencats_donen_la_plantilla(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    enviats = munta_alia(monkeypatch, ["res", "tampoc"])
    questionari = asyncio.run(Q.obte_questionari("prova"))
    assert questionari.codi == Q.CODI_PLANTILLA
    assert [len(p.opcions) for p in questionari.preguntes] == [3, 3, 0]
    assert len(enviats) == 2


def test_una_forma_que_no_toca_es_reintenta(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    nomes_obertes = '[{"mena": "oberta", "enunciat": "De què va?", "opcions": []}]'
    enviats = munta_alia(monkeypatch, [nomes_obertes, RESPOSTA_BONA])
    questionari = asyncio.run(Q.obte_questionari("prova"))
    assert questionari.codi == Q.CODI_OK
    assert "no tenia la forma demanada" in enviats[1][-1]["content"]


@pytest.mark.parametrize("camp", ["enunciat", "cita"])
def test_loberta_no_pot_repetir_la_segona_pregunta(monkeypatch, camp):
    munta_cataleg(monkeypatch, llico_de_prova())
    crues = Q.llegeix_preguntes(RESPOSTA_BONA)
    repetida = RESPOSTA_BONA.replace(getattr(crues[2], camp), getattr(crues[1], camp).upper())
    crides = munta_alia(monkeypatch, [repetida, RESPOSTA_BONA])
    resultat = asyncio.run(Q.obte_questionari("prova"))
    assert resultat.codi == Q.CODI_OK
    assert len(crides) == 2
    assert resultat.preguntes[2].enunciat == crues[2].enunciat


def test_reintenta_si_una_alternativa_tambe_surt_al_video(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    ambigua = RESPOSTA_BONA.replace("Setze", "Vint mil")
    crides = munta_alia(monkeypatch, [ambigua, RESPOSTA_BONA])
    resultat = asyncio.run(Q.obte_questionari("prova"))
    assert len(crides) == 2
    assert resultat.preguntes[0].opcions[0].text == "Setze"


def test_dues_formes_dolentes_donen_la_plantilla(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    nomes_obertes = '[{"mena": "oberta", "enunciat": "De què va?", "opcions": []}]'
    munta_alia(monkeypatch, [nomes_obertes, nomes_obertes])
    questionari = asyncio.run(Q.obte_questionari("prova"))
    assert questionari.codi == Q.CODI_PLANTILLA
    assert len(questionari.preguntes) == 3


def test_una_opcio_bona_que_no_quadra_tomba_la_pregunta(monkeypatch):
    """Si el text de la resposta bona no és cap de les opcions, la pregunta no val."""
    munta_cataleg(monkeypatch, llico_de_prova())
    dolent = RESPOSTA_BONA.replace('"resposta_bona": "Seixanta"', '"resposta_bona": "Mil"')
    munta_alia(monkeypatch, [dolent, dolent])
    questionari = asyncio.run(Q.obte_questionari("prova"))
    # Només en queda una de bona: no arriba a 2 + 1 i acaba a la plantilla.
    assert questionari.codi == Q.CODI_PLANTILLA


# ---------------------------------------------------------------------------
# Memòria cau
# ---------------------------------------------------------------------------


def test_la_segona_vegada_no_paga_cap_crida(monkeypatch):
    llico = llico_de_prova()
    munta_cataleg(monkeypatch, llico)
    enviats = munta_alia(monkeypatch, [RESPOSTA_BONA])

    primer = asyncio.run(Q.obte_questionari("prova"))
    assert Q.hi_ha_a_la_cache(llico)
    segon = asyncio.run(Q.obte_questionari("prova"))

    assert len(enviats) == 1
    assert primer.model_dump() == segon.model_dump()


def test_la_plantilla_no_es_desa(monkeypatch):
    """Amb la plantilla desada, «Torna-ho a provar» no serviria de res."""
    munta_cataleg(monkeypatch, llico_de_prova())
    enviats = munta_alia(monkeypatch, ["res", "tampoc", RESPOSTA_BONA])

    assert asyncio.run(Q.obte_questionari("prova")).codi == Q.CODI_PLANTILLA
    assert asyncio.run(Q.obte_questionari("prova")).codi == Q.CODI_OK
    assert len(enviats) == 3


def test_si_canvia_la_transcripcio_canvia_la_clau():
    altres = [Segment(inici=0.0, fi=5.0, text="Una altra cosa.")]
    assert Q.clau_cache(llico_de_prova()) != Q.clau_cache(llico_de_prova(altres))


def test_tancar_la_pestanya_no_perd_la_generacio(monkeypatch):
    llico = llico_de_prova()
    munta_cataleg(monkeypatch, llico)

    async def prova():
        iniciada = asyncio.Event()
        continua = asyncio.Event()

        async def genera(*args, **kwargs):
            iniciada.set()
            await continua.wait()
            return RESPOSTA_BONA

        monkeypatch.setattr(Q, "demana_alia", genera)
        peticio = asyncio.create_task(Q.obte_questionari("prova"))
        await asyncio.wait_for(iniciada.wait(), timeout=1)
        peticio.cancel()
        with pytest.raises(asyncio.CancelledError):
            await peticio
        continua.set()
        await asyncio.sleep(0)
        assert Q.hi_ha_a_la_cache(llico)

    asyncio.run(prova())


def test_dues_peticions_alhora_comparteixen_la_crida(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    crides = {"n": 0}

    async def fals(missatges, *, max_tokens=0, **_):
        crides["n"] += 1
        await asyncio.sleep(0.05)
        return RESPOSTA_BONA

    monkeypatch.setattr(Q, "demana_alia", fals)

    async def dues():
        return await asyncio.gather(Q.obte_questionari("prova"), Q.obte_questionari("prova"))

    primer, segon = asyncio.run(dues())
    assert crides["n"] == 1
    assert primer.model_dump() == segon.model_dump()


# ---------------------------------------------------------------------------
# Errors de lliçó
# ---------------------------------------------------------------------------


def test_una_llico_que_no_existeix_es_un_errorllico(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    with pytest.raises(Q.ErrorLlico):
        asyncio.run(Q.obte_questionari("no-hi-es"))


@pytest.mark.parametrize("segments", [[], [Segment(inici=0, fi=2, text="   ")]])
def test_sense_transcripcio_no_hi_ha_preguntes(monkeypatch, segments):
    munta_cataleg(monkeypatch, llico_de_prova(segments))
    with pytest.raises(Q.ErrorLlico) as error:
        asyncio.run(Q.obte_questionari("prova"))
    assert error.value.codi == "SENSE_TRANSCRIPCIO"


def test_si_no_hi_ha_servei_lerror_puja(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())

    async def peta(*_, **__):
        raise ErrorModel("El servei de models no ha pogut respondre ara mateix.")

    monkeypatch.setattr(Q, "demana_alia", peta)
    with pytest.raises(ErrorModel):
        asyncio.run(Q.obte_questionari("prova"))


# ---------------------------------------------------------------------------
# El veredicte de CatDecide
# ---------------------------------------------------------------------------


def decisio(choice: str, decided: bool, confidence: float = 0.9) -> RespostaDecisio:
    return RespostaDecisio(choice=choice, confidence=confidence, decided=decided)


def test_un_no_que_el_model_no_ha_decidit_val_com_un_si():
    """La regla de CLAUDE.md §7: el dubte de la màquina no el paga qui aprèn."""
    veredicte = Q.interpreta({"correcta": decisio("false", decided=False)}, 12.0)
    assert veredicte.bona is True
    assert veredicte.segur is False
    assert veredicte.missatge == Q.MISSATGE_DUBTE
    # I no se li ensenya on era la resposta: no l'ha fallada.
    assert veredicte.segon_resposta is None


def test_un_no_decidit_si_que_falla():
    veredicte = Q.interpreta({"correcta": decisio("false", decided=True)}, 12.0)
    assert veredicte.bona is False
    assert veredicte.segur is True
    assert veredicte.segon_resposta == 12.0


def test_un_si_decidit_es_una_resposta_bona_i_segura():
    veredicte = Q.interpreta({"correcta": decisio("true", decided=True)}, 12.0)
    assert (veredicte.bona, veredicte.segur) == (True, True)
    assert veredicte.missatge == Q.MISSATGE_BO


def test_un_si_sense_decidir_el_confirma_lescala():
    """Mesurat: les respostes bones es queden sota el llindar de `noul` (0,80-0,91)."""
    veredicte = Q.interpreta(
        {"correcta": decisio("true", decided=False), "detall": decisio("2", decided=True)},
        12.0,
    )
    assert (veredicte.bona, veredicte.segur) == (True, True)
    assert veredicte.missatge == Q.MISSATGE_BO


def test_un_si_que_no_confirma_ningu_segueix_sent_bo_pero_amb_dubte():
    veredicte = Q.interpreta(
        {"correcta": decisio("true", decided=False), "detall": decisio("2", decided=False)},
        12.0,
    )
    assert veredicte.bona is True
    assert veredicte.segur is False
    assert veredicte.missatge == Q.MISSATGE_DUBTE


def test_el_nivell_mes_alt_te_el_seu_missatge():
    veredicte = Q.interpreta(
        {"correcta": decisio("true", decided=True), "detall": decisio("3", decided=True)},
        12.0,
    )
    assert veredicte.missatge == Q.MISSATGE_BO_AMB_DETALL


def test_una_resposta_que_toca_el_tema_te_un_missatge_mes_amable():
    veredicte = Q.interpreta(
        {"correcta": decisio("false", decided=True), "detall": decisio("1", decided=True)},
        12.0,
    )
    assert veredicte.bona is False
    assert veredicte.missatge == Q.MISSATGE_FLUIX


def test_sense_la_pregunta_que_decideix_ningu_suspen():
    veredicte = Q.interpreta({"detall": decisio("0", decided=True)}, 12.0)
    assert veredicte.bona is True


def test_un_nivell_que_no_es_un_numero_no_tomba_res():
    veredicte = Q.interpreta(
        {"correcta": decisio("true", decided=True), "detall": decisio("molt", decided=True)},
        12.0,
    )
    assert veredicte.bona is True


# ---------------------------------------------------------------------------
# Avaluació sencera, amb CatDecide substituït
# ---------------------------------------------------------------------------


def munta_decisio(monkeypatch, respostes):
    """Substitueix CatDecide i desa el `state` que se li ha enviat."""
    enviats: list[dict] = []

    async def fals(estat, preguntes):
        enviats.append(estat)
        if isinstance(respostes, Exception):
            raise respostes
        return respostes

    monkeypatch.setattr(Q, "decideix", fals)
    return enviats


def prepara(monkeypatch, respostes):
    munta_cataleg(monkeypatch, llico_de_prova())
    munta_alia(monkeypatch, [RESPOSTA_BONA])
    return munta_decisio(monkeypatch, respostes)


ENUNCIAT_OBERT = "Com va anar el mercat l'any passat?"


def test_una_resposta_bona_passa(monkeypatch):
    prepara(monkeypatch, {"correcta": decisio("true", decided=True)})
    veredicte = asyncio.run(
        Q.avalua_resposta("prova", ENUNCIAT_OBERT, "Hi van passar més de vint mil persones.")
    )
    assert veredicte.bona is True


def test_una_resposta_dolenta_torna_el_segon_de_la_resposta(monkeypatch):
    prepara(monkeypatch, {"correcta": decisio("false", decided=True)})
    veredicte = asyncio.run(Q.avalua_resposta("prova", ENUNCIAT_OBERT, "No ho sé."))
    assert veredicte.bona is False
    # El segon surt de la cita de la pregunta oberta, comprovada contra la lliçó.
    assert veredicte.segon_resposta == 14.0


def test_catdecide_insegur_dona_la_resposta_per_bona(monkeypatch):
    prepara(monkeypatch, {"correcta": decisio("false", decided=False, confidence=0.66)})
    veredicte = asyncio.run(Q.avalua_resposta("prova", ENUNCIAT_OBERT, "Una cosa qualsevol."))
    assert veredicte.bona is True
    assert veredicte.missatge == Q.MISSATGE_DUBTE


def test_una_resposta_de_catdecide_illegible_tambe_es_dona_per_bona(monkeypatch):
    prepara(monkeypatch, ErrorDecisio("no es llegeix"))
    veredicte = asyncio.run(Q.avalua_resposta("prova", ENUNCIAT_OBERT, "Vint mil persones."))
    assert veredicte.bona is True
    assert veredicte.segur is False


def test_el_que_senvia_a_catdecide_porta_la_pregunta_el_video_i_la_resposta(monkeypatch):
    enviats = prepara(monkeypatch, {"correcta": decisio("true", decided=True)})
    asyncio.run(Q.avalua_resposta("prova", ENUNCIAT_OBERT, "Vint mil persones."))
    estat = enviats[0]
    assert estat["pregunta"] == ENUNCIAT_OBERT
    assert estat["resposta_de_l_alumne"] == "Vint mil persones."
    assert "seixanta parades" in estat["tros_del_video"]
    assert estat["que_hauria_de_dir"] == "Hi van passar més de vint mil persones."


def test_una_pregunta_que_no_es_la_desada_savalua_igualment(monkeypatch):
    """El servidor s'ha reiniciat i la pregunta regenerada no és la mateixa."""
    enviats = prepara(monkeypatch, {"correcta": decisio("true", decided=True)})
    asyncio.run(Q.avalua_resposta("prova", "Una pregunta que no és la desada?", "Potser."))
    estat = enviats[0]
    assert estat["pregunta"] == "Una pregunta que no és la desada?"
    # Sense la resposta bona de l'altra pregunta: seria avaluar amb el que no toca.
    assert "que_hauria_de_dir" not in estat
    assert "seixanta parades" in estat["tros_del_video"]


def test_una_resposta_buida_no_gasta_cap_crida(monkeypatch):
    enviats = prepara(monkeypatch, {"correcta": decisio("true", decided=True)})
    monkeypatch.setattr(Q, "demana_alia", lambda *a, **kw: pytest.fail("No cal generar res"))
    veredicte = asyncio.run(Q.avalua_resposta("prova", ENUNCIAT_OBERT, "    "))
    assert veredicte.bona is False
    assert enviats == []


def test_avaluar_la_plantilla_no_torna_a_generar_preguntes(monkeypatch):
    munta_cataleg(monkeypatch, llico_de_prova())
    crides = munta_alia(monkeypatch, ["res", "tampoc"])
    enviats = munta_decisio(monkeypatch, {"correcta": decisio("true", decided=True)})
    plantilla = asyncio.run(Q.obte_questionari("prova"))
    enunciat = plantilla.preguntes[-1].enunciat
    resultat = asyncio.run(Q.avalua_resposta("prova", enunciat, "Parla del mercat de Nadal."))
    assert resultat.bona and len(crides) == 2
    assert enviats[0]["pregunta"] == Q.ENUNCIAT_PLANTILLA
    assert "seixanta parades" in enviats[0]["tros_del_video"]


def test_una_resposta_quilometrica_es_retalla(monkeypatch):
    enviats = prepara(monkeypatch, {"correcta": decisio("true", decided=True)})
    asyncio.run(Q.avalua_resposta("prova", ENUNCIAT_OBERT, "paraula " * 2000))
    assert len(enviats[0]["resposta_de_l_alumne"]) <= Q.MAXIM_RESPOSTA


# ---------------------------------------------------------------------------
# El client de CatDecide: llegir el que torna el servei
# ---------------------------------------------------------------------------


def test_llegeix_les_respostes_de_catdecide():
    cru = (
        '{"answers": {"correcta": {"choice": "true", "confidence": 0.96, "decided": true},'
        ' "detall": {"choice": "2", "confidence": 0.9, "decided": true}}}'
    )
    respostes = llegeix_respostes(cru)
    assert respostes["correcta"].choice == "true"
    assert respostes["detall"].decided is True


def test_un_error_dins_del_cos_es_una_fallada_de_servei():
    with pytest.raises(ErrorModel):
        llegeix_respostes('{"error": {"message": "no"}}')


def test_una_resposta_que_no_es_json_no_es_llegeix():
    with pytest.raises(ErrorDecisio):
        llegeix_respostes("ho sento, no puc")


def test_una_resposta_sense_answers_no_es_llegeix():
    with pytest.raises(ErrorDecisio):
        llegeix_respostes('{"altra_cosa": 1}')


def test_les_preguntes_segueixen_els_tres_tipus_de_la_guia():
    preguntes = Q._preguntes_decisio()
    assert preguntes["correcta"].type == "noul"
    # `noul` no porta criteria; `score`, una llista de nivells de menys a més.
    assert preguntes["correcta"].criteria is None
    assert preguntes["detall"].type == "score"
    assert preguntes["detall"].criteria == Q.NIVELLS


def test_la_pregunta_de_decisio_sexporta_sense_els_camps_buits():
    cos = PreguntaDecisio(type="noul", instructions="Va bé?").model_dump(exclude_none=True)
    assert "criteria" not in cos


# ---------------------------------------------------------------------------
# El prompt
# ---------------------------------------------------------------------------


def test_el_prompt_porta_la_transcripcio_i_el_titol():
    missatges = missatges_questionari("El mercat", Q.transcripcio_numerada(SEGMENTS))
    assert missatges[0]["role"] == "system"
    usuari = missatges[-1]["content"]
    assert "El mercat" in usuari
    assert "[6.0] Hi haurà seixanta parades" in usuari


def test_el_prompt_demana_els_camps_en_lordre_de_la_feina():
    """La cita primer: amb l'enunciat primer, el model hi enganxava una línia qualsevol."""
    usuari = missatges_questionari("x", "y")[-1]["content"]
    assert usuari.index('1. "cita"') < usuari.index('4. "enunciat"')
    assert usuari.index('6. "resposta_bona"') < usuari.index('7. "correcta"')


def test_el_max_tokens_queda_lluny_del_context_dalia():
    assert max_tokens_questionari() < 32768
