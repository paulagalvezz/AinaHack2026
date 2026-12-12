"""Proves del magatzem de feines i de l'endpoint `POST /api/feines` — B-12.

Res d'aquí toca la xarxa ni ffmpeg: la feina de fons se substitueix per un doble que
només apunta amb quins arguments l'han cridada. El que es prova és el contracte
—quins codis, quins missatges en català i quants cops s'engega la feina—, no yt-dlp.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ARREL_BACKEND = Path(__file__).resolve().parents[1]
if str(ARREL_BACKEND) not in sys.path:
    sys.path.insert(0, str(ARREL_BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import aplicacio  # noqa: E402
from app.services import feines  # noqa: E402
from app.services.feines import EstatFeina, OrigenFeina  # noqa: E402


@pytest.fixture(autouse=True)
def base_de_dades_neta(tmp_path: Path):
    """Cada prova amb la seva base de dades: res de tocar la de `data/`."""
    feines.usa_base_dades(tmp_path / "feines.sqlite")
    yield
    feines.usa_base_dades(tmp_path / "ja-no-s-usa.sqlite")


@pytest.fixture
def engegades(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Substitueix la feina de fons i recull amb quins arguments s'ha engegat."""
    crides: list[tuple] = []

    async def doble(id_feina: str, dades_fitxer: bytes | None = None) -> None:
        crides.append((id_feina, dades_fitxer))

    monkeypatch.setattr(feines, "executa_feina", doble)
    return crides


@pytest.fixture
def client(engegades: list[tuple]) -> TestClient:
    return TestClient(aplicacio)


# ---------------------------------------------------------------------------
# el magatzem
# ---------------------------------------------------------------------------


def test_crea_una_feina_nova_i_diu_que_cal_engegar_la() -> None:
    feina, cal_engegar = feines.crea_o_recupera(
        OrigenFeina.ENLLAC, "https://exemple.cat/v", "enllac:v"
    )
    assert cal_engegar is True
    assert feina.estat is EstatFeina.ENCUADA
    assert feina.origen is OrigenFeina.ENLLAC
    assert feina.referencia == "https://exemple.cat/v"
    assert feina.id_llico is None
    assert feina.pas


def test_la_mateixa_empremta_torna_la_mateixa_feina_i_no_la_torna_a_engegar() -> None:
    primera, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/v", "enllac:v")
    segona, cal_engegar = feines.crea_o_recupera(
        OrigenFeina.ENLLAC, "https://a/v", "enllac:v"
    )
    assert segona.id == primera.id
    assert cal_engegar is False


def test_una_feina_fallada_es_reinicia_quan_es_torna_a_enviar() -> None:
    feina, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/v", "enllac:v")
    feines.marca_fallada(feina.id, "BLOCKED", "YouTube ha bloquejat la baixada.")

    represa, cal_engegar = feines.crea_o_recupera(
        OrigenFeina.ENLLAC, "https://a/v", "enllac:v"
    )
    assert represa.id == feina.id
    assert cal_engegar is True
    assert represa.estat is EstatFeina.ENCUADA
    assert represa.codi_error is None
    assert represa.missatge_error is None


def test_marca_enllestida_desa_el_mitja_i_deixa_la_llico_buida() -> None:
    feina, _ = feines.crea_o_recupera(OrigenFeina.FITXER, "video2.mp4", "fitxer:up_1")
    feines.marca_enllestida(
        feina.id,
        id_mitja="up-1",
        titol="Video2",
        mitja_url="/media/up-1.mp4",
        durada=25.4,
        nomes_audio=False,
    )

    desada = feines.obte_feina(feina.id)
    assert desada is not None
    assert desada.estat is EstatFeina.ENLLESTIDA
    assert desada.mitja_url == "/media/up-1.mp4"
    assert desada.durada == pytest.approx(25.4)
    assert desada.nomes_audio is False
    # La `Lliçó` és B-14: aquí encara no n'hi ha cap.
    assert desada.id_llico is None


def test_el_reinici_del_servidor_tanca_les_feines_a_mitges() -> None:
    a_mitges, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/1", "enllac:1")
    feines.marca_estat(a_mitges.id, EstatFeina.DESCARREGANT)
    acabada, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/2", "enllac:2")
    feines.marca_enllestida(
        acabada.id,
        id_mitja="x",
        titol="X",
        mitja_url="/media/x.mp4",
        durada=1.0,
        nomes_audio=False,
    )

    assert feines.recupera_interrompudes() == 1

    represa = feines.obte_feina(a_mitges.id)
    assert represa is not None
    assert represa.estat is EstatFeina.FALLADA
    assert represa.codi_error == "INTERROMPUDA"
    assert "reiniciat" in (represa.missatge_error or "")

    intacta = feines.obte_feina(acabada.id)
    assert intacta is not None and intacta.estat is EstatFeina.ENLLESTIDA


# ---------------------------------------------------------------------------
# empremtes
# ---------------------------------------------------------------------------


def test_dos_enllacos_del_mateix_video_tenen_la_mateixa_empremta() -> None:
    llarg = "https://www.youtube.com/watch?v=LJ5Uw9J-HjM&t=42"
    curt = "https://youtu.be/LJ5Uw9J-HjM"
    assert feines.empremta_enllac(llarg) == feines.empremta_enllac(curt)


def test_dos_videos_diferents_tenen_empremtes_diferents() -> None:
    assert feines.empremta_enllac(
        "https://www.youtube.com/watch?v=LJ5Uw9J-HjM"
    ) != feines.empremta_enllac("https://www.youtube.com/watch?v=z35cI5Tvqcg")


def test_un_enllac_sense_identificador_llegible_es_queda_amb_lurl() -> None:
    assert feines.empremta_enllac("  https://exemple.cat/v  ") == "enllac:https://exemple.cat/v"


def test_lempremta_del_fitxer_es_el_mateix_id_que_fa_luploader(tmp_path: Path) -> None:
    from app.sources.uploader import file_id

    dades = b"uns quants bytes de video"
    fitxer = tmp_path / "v.mp4"
    fitxer.write_bytes(dades)
    assert feines.empremta_fitxer(dades) == f"fitxer:{file_id(fitxer)}"


# ---------------------------------------------------------------------------
# POST /api/feines  ·  enllaç
# ---------------------------------------------------------------------------


def test_un_enllac_valid_crea_la_feina_i_lengega(
    client: TestClient, engegades: list[tuple]
) -> None:
    resposta = client.post(
        "/api/feines", json={"url": "https://www.youtube.com/watch?v=LJ5Uw9J-HjM"}
    )
    assert resposta.status_code == 202
    id_feina = resposta.json()["id_feina"]
    assert id_feina
    assert engegades == [(id_feina, None)]


def test_el_doble_enviament_de_strictmode_no_engega_dues_feines(
    client: TestClient, engegades: list[tuple]
) -> None:
    cos = {"url": "https://www.youtube.com/watch?v=LJ5Uw9J-HjM"}
    primera = client.post("/api/feines", json=cos).json()["id_feina"]
    segona = client.post("/api/feines", json=cos).json()["id_feina"]

    assert primera == segona
    assert len(engegades) == 1


def test_un_text_que_no_es_un_enllac_torna_400_en_catala(client: TestClient) -> None:
    resposta = client.post("/api/feines", json={"url": "vídeo del mòbil"})
    assert resposta.status_code == 400
    assert "http://" in resposta.json()["detail"]


def test_sense_url_torna_400_en_catala(client: TestClient) -> None:
    resposta = client.post("/api/feines", json={})
    assert resposta.status_code == 400
    assert resposta.json()["detail"] == "Falta l'enllaç del vídeo."


def test_un_cos_illegible_torna_400_en_catala(client: TestClient) -> None:
    resposta = client.post(
        "/api/feines", content=b"{no es json", headers={"Content-Type": "application/json"}
    )
    assert resposta.status_code == 400
    assert "No hem entès" in resposta.json()["detail"]


# ---------------------------------------------------------------------------
# POST /api/feines  ·  fitxer
# ---------------------------------------------------------------------------


def test_un_fitxer_crea_la_feina_i_li_passa_els_bytes(
    client: TestClient, engegades: list[tuple]
) -> None:
    resposta = client.post(
        "/api/feines", files={"fitxer": ("video2.mp4", b"bytes de prova", "video/mp4")}
    )
    assert resposta.status_code == 202
    id_feina = resposta.json()["id_feina"]
    assert engegades == [(id_feina, b"bytes de prova")]

    estat = client.get(f"/api/feines/{id_feina}").json()
    assert estat["origen"] == "fitxer"
    assert estat["referencia"] == "video2.mp4"


def test_el_mateix_fitxer_dues_vegades_es_una_sola_feina(
    client: TestClient, engegades: list[tuple]
) -> None:
    fitxer = {"fitxer": ("video2.mp4", b"bytes de prova", "video/mp4")}
    primera = client.post("/api/feines", files=fitxer).json()["id_feina"]
    segona = client.post(
        "/api/feines", files={"fitxer": ("un-altre-nom.mp4", b"bytes de prova", "video/mp4")}
    ).json()["id_feina"]

    assert primera == segona
    assert len(engegades) == 1


def test_una_extensio_que_no_sabem_obrir_torna_400_en_catala(client: TestClient) -> None:
    resposta = client.post(
        "/api/feines", files={"fitxer": ("apunts.pdf", b"%PDF-1.4", "application/pdf")}
    )
    assert resposta.status_code == 400
    assert ".pdf" in resposta.json()["detail"]


def test_un_fitxer_buit_torna_400_en_catala(client: TestClient) -> None:
    resposta = client.post("/api/feines", files={"fitxer": ("buit.mp4", b"", "video/mp4")})
    assert resposta.status_code == 400
    assert resposta.json()["detail"] == "El fitxer és buit."


# ---------------------------------------------------------------------------
# GET /api/feines/{id}
# ---------------------------------------------------------------------------


def test_el_sondeig_torna_tot_el_que_necessita_la_pantalla_despera(
    client: TestClient,
) -> None:
    id_feina = client.post(
        "/api/feines", json={"url": "https://www.youtube.com/watch?v=LJ5Uw9J-HjM"}
    ).json()["id_feina"]

    cos = client.get(f"/api/feines/{id_feina}").json()
    assert cos["id_feina"] == id_feina
    assert cos["estat"] == "encuada"
    assert cos["origen"] == "enllac"
    assert cos["error"] is None
    assert cos["id_llico"] is None
    assert cos["mitja_url"] is None
    assert cos["pas"]
    assert cos["creada_el"] and cos["actualitzada_el"]


def test_una_feina_fallada_surt_amb_codi_i_missatge_en_catala(client: TestClient) -> None:
    id_feina = client.post("/api/feines", json={"url": "https://a.cat/v"}).json()["id_feina"]
    feines.marca_fallada(
        id_feina, "NEEDS_LOGIN", "YouTube demana iniciar sessió per veure aquest contingut."
    )

    cos = client.get(f"/api/feines/{id_feina}").json()
    assert cos["estat"] == "fallada"
    assert cos["error"] == {
        "codi": "NEEDS_LOGIN",
        "missatge": "YouTube demana iniciar sessió per veure aquest contingut.",
    }


def test_una_feina_que_no_existeix_torna_404_en_catala(client: TestClient) -> None:
    resposta = client.get("/api/feines/no-existeix")
    assert resposta.status_code == 404
    assert "no existeix" in resposta.json()["detail"]


# ---------------------------------------------------------------------------
# la feina de fons
# ---------------------------------------------------------------------------


def test_un_error_de_font_queda_desat_amb_el_seu_codi_i_el_seu_missatge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`executa_feina` no ha de deixar escapar res: tot acaba en una feina fallada."""
    import asyncio

    from app.sources import DownloadError

    feina, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/v", "enllac:v")

    def peta(id_feina: str, dades: bytes | None) -> None:
        raise DownloadError("BLOCKED", "YouTube ha bloquejat la baixada en aquest moment.")

    monkeypatch.setattr(feines, "_treballa", peta)
    asyncio.run(feines.executa_feina(feina.id))

    desada = feines.obte_feina(feina.id)
    assert desada is not None
    assert desada.estat is EstatFeina.FALLADA
    assert desada.codi_error == "BLOCKED"
    assert "bloquejat" in (desada.missatge_error or "")


def test_una_fallada_inesperada_no_deixa_la_feina_penjada(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    feina, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/v", "enllac:v")

    def peta(id_feina: str, dades: bytes | None) -> None:
        raise ZeroDivisionError("res a veure amb el domini")

    monkeypatch.setattr(feines, "_treballa", peta)
    asyncio.run(feines.executa_feina(feina.id))

    desada = feines.obte_feina(feina.id)
    assert desada is not None
    assert desada.estat is EstatFeina.FALLADA
    assert desada.codi_error == "DESCONEGUT"
    # El missatge que llegeix l'usuari no pot ser una traça en anglès.
    assert "ZeroDivision" not in (desada.missatge_error or "")


def test_un_fitxer_sense_bytes_falla_en_catala(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    feina, _ = feines.crea_o_recupera(OrigenFeina.FITXER, "v.mp4", "fitxer:up_2")
    asyncio.run(feines.executa_feina(feina.id, None))

    desada = feines.obte_feina(feina.id)
    assert desada is not None
    assert desada.estat is EstatFeina.FALLADA
    assert desada.codi_error == "MITJA_NO_VALID"
    assert "sencer" in (desada.missatge_error or "")


def test_neteja_les_restes_duna_baixada_tallada(tmp_path: Path, monkeypatch) -> None:
    carpeta = tmp_path / "videos"
    carpeta.mkdir()
    (carpeta / "abc123.mp4.part").write_bytes(b"mitja baixada")
    (carpeta / "abc123.mp4").write_bytes(b"sencer")
    monkeypatch.setattr(feines, "DATA_DIR", carpeta)

    feines._neteja_restes("abc123")

    assert not (carpeta / "abc123.mp4.part").exists()
    assert (carpeta / "abc123.mp4").exists()


# ---------------------------------------------------------------------------
# el magatzem caigut no es pot emportar la resta de l'API
# ---------------------------------------------------------------------------
#
# CLAUDE.md §4, decisió 3: el catàleg precalculat és la xarxa de seguretat. Si una
# fallada del bloc B el pot tombar, la xarxa de seguretat ja no existeix.


@pytest.fixture
def magatzem_caigut(tmp_path: Path) -> Path:
    """Apunta la base de dades a una ruta impossible: el pare és un fitxer."""
    obstacle = tmp_path / "soc-un-fitxer.txt"
    obstacle.write_text("no soc una carpeta", encoding="utf-8")
    ruta = obstacle / "feines.sqlite"
    feines.usa_base_dades(ruta)
    return ruta


def test_el_magatzem_inaccessible_surt_com_a_error_de_domini(magatzem_caigut: Path) -> None:
    """Mai un `sqlite3.OperationalError` cru: qui crida ha de poder explicar-ho."""
    with pytest.raises(feines.ErrorMagatzem):
        feines.obte_feina("qualsevol")
    with pytest.raises(feines.ErrorMagatzem):
        feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/v", "enllac:v")


def test_amb_el_magatzem_caigut_el_cataleg_i_la_salut_segueixen_responent(
    client: TestClient, magatzem_caigut: Path
) -> None:
    assert client.get("/api/salut").status_code == 200
    assert client.get("/api/cataleg").status_code == 200


def test_amb_el_magatzem_caigut_les_feines_donen_503_en_catala(
    client: TestClient, magatzem_caigut: Path
) -> None:
    creacio = client.post("/api/feines", json={"url": "https://www.youtube.com/watch?v=LJ5Uw9J-HjM"})
    assert creacio.status_code == 503
    assert "catàleg" in creacio.json()["detail"]

    sondeig = client.get("/api/feines/qualsevol")
    assert sondeig.status_code == 503
    assert "catàleg" in sondeig.json()["detail"]


def test_la_recuperacio_no_peta_quan_el_magatzem_no_respon(magatzem_caigut: Path) -> None:
    """La neteja de feines interrompudes és un extra, no un requisit per arrencar."""
    feines._recuperacio_provada = False
    feines._assegura_recuperacio()  # no ha de llençar res
    assert feines._recuperacio_provada is True


def test_importar_lapp_amb_la_base_de_dades_impossible_no_tomba_lapi(tmp_path: Path) -> None:
    """La prova de debò: un procés nou, la base de dades trencada i l'API dempeus.

    Es fa en un subprocés perquè el que es vol comprovar és l'**import** d'`app.main`
    —que és on la crida a `recupera_interrompudes()` en el cos del mòdul tombava tota
    l'aplicació—, i en aquest procés ja fa estona que està importada.
    """
    import os
    import subprocess
    import sys

    obstacle = tmp_path / "soc-un-fitxer.txt"
    obstacle.write_text("no soc una carpeta", encoding="utf-8")

    guio = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import aplicacio\n"
        "c = TestClient(aplicacio)\n"
        "print('salut', c.get('/api/salut').status_code)\n"
        "print('cataleg', c.get('/api/cataleg').status_code)\n"
        "r = c.post('/api/feines', json={'url': 'https://youtu.be/LJ5Uw9J-HjM'})\n"
        "print('feines', r.status_code)\n"
        "print('detall', r.json()['detail'])\n"
    )
    entorn = {
        **os.environ,
        "AINAHACK_BD_FEINES": str(obstacle / "feines.sqlite"),
        "PYTHONPATH": str(ARREL_BACKEND),
        "PYTHONIOENCODING": "utf-8",
    }
    acabat = subprocess.run(
        [sys.executable, "-c", guio],
        cwd=ARREL_BACKEND,
        env=entorn,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )

    assert acabat.returncode == 0, acabat.stderr
    assert "salut 200" in acabat.stdout
    assert "cataleg 200" in acabat.stdout
    assert "feines 503" in acabat.stdout
    assert "catàleg" in acabat.stdout


def test_la_neteja_de_feines_interrompudes_es_fa_sola_al_primer_us() -> None:
    """Ja no és a l'import del router, però ha de seguir passant.

    Es simula un reinici: una feina es queda a mitges, s'arma la recuperació com si el
    procés acabés de néixer, i el primer que toqui el magatzem l'ha de tancar.
    """
    a_mitges, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/1", "enllac:1")
    feines.marca_estat(a_mitges.id, EstatFeina.DESCARREGANT)

    feines._recuperacio_provada = False  # com si el servidor acabés d'arrencar
    represa = feines.obte_feina(a_mitges.id)

    assert represa is not None
    assert represa.estat is EstatFeina.FALLADA
    assert represa.codi_error == "INTERROMPUDA"


def test_la_neteja_nomes_es_prova_un_cop_per_proces() -> None:
    """Si es repetís, mataria les feines que aquest mateix procés està treballant."""
    feines._recuperacio_provada = False
    feines.obte_feina("escalfa-la-recuperacio")

    treballant, _ = feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/2", "enllac:2")
    feines.marca_estat(treballant.id, EstatFeina.DESCARREGANT)

    feines.obte_feina(treballant.id)
    feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/3", "enllac:3")

    viva = feines.obte_feina(treballant.id)
    assert viva is not None
    assert viva.estat is EstatFeina.DESCARREGANT


@pytest.fixture
def magatzem_bloquejat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Una altra connexió reté la base de dades en exclusiva, com un uvicorn veí.

    Cas diferent del de la ruta impossible, i el que va passar de debò: aquí la
    connexió s'obre **bé** i el que peta és la consulta. Si això no es tradueix,
    surt un 500 amb traça en anglès en comptes del 503 explicat.
    """
    import sqlite3

    # Sense escurçar l'espera, cada consulta bloquejada es menja els segons sencers
    # que el magatzem concedeix i la bateria de proves s'eternitza.
    monkeypatch.setattr(feines, "ESPERA_BD_S", 0.2)

    ruta = tmp_path / "feines.sqlite"
    feines.usa_base_dades(ruta)
    feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/v", "enllac:v")  # crea l'esquema

    intrus = sqlite3.connect(ruta, timeout=1, isolation_level=None)
    intrus.execute("BEGIN EXCLUSIVE")
    try:
        yield ruta
    finally:
        intrus.execute("ROLLBACK")
        intrus.close()


def test_una_consulta_bloquejada_tambe_surt_com_a_error_de_domini(
    magatzem_bloquejat: Path,
) -> None:
    with pytest.raises(feines.ErrorMagatzem):
        feines.crea_o_recupera(OrigenFeina.ENLLAC, "https://a/altre", "enllac:altre")


def test_amb_la_base_de_dades_bloquejada_les_feines_donen_503_i_el_cataleg_200(
    client: TestClient, magatzem_bloquejat: Path
) -> None:
    assert client.get("/api/cataleg").status_code == 200
    assert client.get("/api/salut").status_code == 200

    creacio = client.post("/api/feines", json={"url": "https://youtu.be/LJ5Uw9J-HjM"})
    assert creacio.status_code == 503
    assert "catàleg" in creacio.json()["detail"]
