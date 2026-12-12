"""La canonada sencera: d'un mitjà ja preparat a una `Lliçó` validada.

    mitjà → àudio 16 kHz → silencis → trossos → Whisper → Segment[] → Lliçó

Aquí no es toca mai el contracte: es construeix un `Llico` i prou. Les explicacions i
les preguntes es deixen buides perquè les fan altres apartats (A-5/A-6 i el bloc C).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.contracte import Llico, Origen, Segment
from app.pipeline.estat import (
    EstatCanonada,
    TrosDesat,
    calcula_signatura,
    desa_estat,
    llegeix_estat,
)
from app.pipeline.fusio import DURADA_MAXIMA_FUSIO_S, fusiona_segments
from app.pipeline.ffmpeg_eines import (
    detecta_silencis,
    durada_del_mitja,
    extreu_audio,
    retalla_audio,
)
from app.pipeline.talls import (
    DURADA_MAXIMA_TROS_S,
    DURADA_MINIMA_SILENCI_S,
    DURADA_MINIMA_TROS_S,
    SOROLL_SILENCI_DB,
    calcula_trossos,
)
from app.pipeline.transcripcio import (
    SIMULTANIES_PER_DEFECTE,
    PAUSA_ENTRE_PETICIONS_S,
    obte_clau_api,
    text_es_buit,
    transcriu_trossos,
)

NOM_AUDIO_COMPLET = "audio.wav"
CARPETA_TROSSOS = "trossos"
DURADA_MOSTRA_S = 30


@dataclass(slots=True)
class MetadadesLlico:
    """El que la canonada no pot deduir del fitxer i li ha de dir qui la crida."""

    id: str
    titol: str
    origen: Origen
    llicencia: str
    tematica: str
    nivell: str
    mitja_url: str
    nomes_audio: bool
    font_url: str | None = None
    portada_url: str | None = None


def munta_llico(
    metadades: MetadadesLlico, durada: float, segments: list[Segment]
) -> Llico:
    """Metadades + segments → `Llico` validada pel contracte."""
    return Llico(
        id=metadades.id,
        titol=metadades.titol,
        origen=metadades.origen,
        font_url=metadades.font_url,
        llicencia=metadades.llicencia,
        durada=round(durada, 3),
        tematica=metadades.tematica,
        nivell=metadades.nivell,
        mitja_url=metadades.mitja_url,
        nomes_audio=metadades.nomes_audio,
        portada_url=metadades.portada_url,
        segments=segments,
        explicacions=[],  # A-5/A-6: les fa una altra persona de l'equip
        preguntes=[],  # bloc C: les fa una altra persona de l'equip
    )


def _prepara_trossos(
    ruta_mitja: Path,
    carpeta_treball: Path,
    soroll_db: float,
    silenci_minim: float,
    durada_minima: float,
    durada_maxima: float,
    reinicia: bool,
    informa: Callable[[str], None],
) -> EstatCanonada:
    """Talla l'àudio i deixa l'estat a disc; si ja hi era i encaixa, el reaprofita."""
    signatura = calcula_signatura(
        ruta_mitja,
        {
            "soroll_db": soroll_db,
            "silenci_minim": silenci_minim,
            "durada_minima": durada_minima,
            "durada_maxima": durada_maxima,
        },
    )
    carpeta_trossos = carpeta_treball / CARPETA_TROSSOS
    anterior = None if reinicia else llegeix_estat(carpeta_treball, signatura)

    if anterior is not None:
        fets = sum(1 for tros in anterior.trossos if tros.text is not None)
        informa(
            f"  S'aprofita el tall anterior: {len(anterior.trossos)} trossos, "
            f"{fets} ja transcrits."
        )
        _assegura_fitxers_dels_trossos(
            carpeta_treball / NOM_AUDIO_COMPLET, carpeta_trossos, anterior, informa
        )
        return anterior

    informa("  S'extreu l'àudio (mono, 16 kHz)…")
    ruta_audio = extreu_audio(ruta_mitja, carpeta_treball / NOM_AUDIO_COMPLET)
    durada = durada_del_mitja(ruta_audio)

    informa(f"  Es busquen els silencis (noise={soroll_db}dB, d={silenci_minim})…")
    silencis = detecta_silencis(ruta_audio, soroll_db, silenci_minim)
    informa(f"  {len(silencis)} silencis trobats.")

    trossos = calcula_trossos(silencis, durada, durada_minima, durada_maxima)
    informa(f"  {len(trossos)} trossos després de fusionar els curts i partir els llargs.")

    estat = EstatCanonada(
        signatura=signatura,
        durada=durada,
        trossos=[
            TrosDesat(index=i, inici=tros.inici, fi=tros.fi, fitxer=f"tros_{i:03d}.wav")
            for i, tros in enumerate(trossos)
        ],
    )
    _assegura_fitxers_dels_trossos(ruta_audio, carpeta_trossos, estat, informa)
    desa_estat(carpeta_treball, estat)
    return estat


def _assegura_fitxers_dels_trossos(
    ruta_audio: Path,
    carpeta_trossos: Path,
    estat: EstatCanonada,
    informa: Callable[[str], None],
) -> None:
    carpeta_trossos.mkdir(parents=True, exist_ok=True)
    a_tallar = [
        tros for tros in estat.trossos if not (carpeta_trossos / tros.fitxer).is_file()
    ]
    if not a_tallar:
        return
    informa(f"  S'exporten {len(a_tallar)} fitxers d'àudio…")
    for tros in a_tallar:
        retalla_audio(ruta_audio, tros.inici, tros.fi, carpeta_trossos / tros.fitxer)


def construeix_llico(
    ruta_mitja: Path,
    metadades: MetadadesLlico,
    carpeta_treball: Path,
    *,
    sense_transcripcio: bool = False,
    simultanies: int = SIMULTANIES_PER_DEFECTE,
    pausa: float = PAUSA_ENTRE_PETICIONS_S,
    soroll_db: float = SOROLL_SILENCI_DB,
    silenci_minim: float = DURADA_MINIMA_SILENCI_S,
    durada_minima: float = DURADA_MINIMA_TROS_S,
    durada_maxima: float = DURADA_MAXIMA_TROS_S,
    fusiona: bool = True,
    fusio_maxima: float = DURADA_MAXIMA_FUSIO_S,
    reinicia: bool = False,
    informa: Callable[[str], None] = print,
    comprova_mostra: Callable[[str], None] | None = None,
    en_progres: Callable[[list[Segment], int, int], None] | None = None,
    en_entenent: Callable[[], None] | None = None,
) -> Llico:
    """Fa tot el camí i retorna la `Lliçó`.

    Amb `sense_transcripcio` es fa el tall sencer i els segments es queden amb els
    temps reals i el text buit: serveix per provar la meitat de ffmpeg sense clau i
    per deixar la canonada a punt d'acabar-se en un minut quan la clau arribi.
    """
    # La clau es comprova **abans** de tallar: val més fallar ara que després de
    # cinc minuts de ffmpeg.
    if not sense_transcripcio:
        obte_clau_api()

    carpeta_treball.mkdir(parents=True, exist_ok=True)
    estat = _prepara_trossos(
        ruta_mitja,
        carpeta_treball,
        soroll_db,
        silenci_minim,
        durada_minima,
        durada_maxima,
        reinicia,
        informa,
    )

    if sense_transcripcio:
        informa("  Mode sense transcripció: els segments queden amb el text buit.")
    else:
        if comprova_mostra is not None:
            # Només talls sencers: no escapcem una frase al segon 30 i aprofitem
            # tant els textos de la mostra com els que ja s'havien desat.
            _transcriu(estat, carpeta_treball, simultanies, pausa, informa, fins=DURADA_MOSTRA_S, en_progres=en_progres)
            mostra = " ".join(t.text or "" for t in estat.trossos if t.fi <= DURADA_MOSTRA_S)
            comprova_mostra(mostra)
        _transcriu(estat, carpeta_treball, simultanies, pausa, informa, en_progres=en_progres)

    if en_entenent is not None:
        en_entenent()

    segments = [
        Segment(inici=tros.inici, fi=tros.fi, text=(tros.text or "").strip())
        for tros in estat.trossos
        if sense_transcripcio or not text_es_buit(tros.text or "")
    ]
    descartats = len(estat.trossos) - len(segments)
    if descartats:
        informa(f"  {descartats} trossos descartats per tornar text buit o només signes.")

    # Pas separat i re-executable: treballa sobre el text ja desat a disc i no fa cap
    # crida a l'API, així que es poden canviar els llindars i tornar a muntar el JSON
    # sense gastar ni una petició. Sense transcripció no hi ha text amb què decidir.
    if fusiona and not sense_transcripcio:
        segments, fusions, blocades = fusiona_segments(segments, fusio_maxima)
        informa(
            f"  Fusió de frases: {fusions} fusions, {blocades} blocades pel topall de "
            f"{fusio_maxima:.0f} s → {len(segments)} segments."
        )

    return munta_llico(metadades, estat.durada, segments)


def _transcriu(
    estat: EstatCanonada,
    carpeta_treball: Path,
    simultanies: int,
    pausa: float,
    informa: Callable[[str], None],
    *,
    fins: float | None = None,
    en_progres: Callable[[list[Segment], int, int], None] | None = None,
) -> None:
    def publica() -> None:
        if en_progres is None:
            return
        # No avancem una frase fins que totes les anteriors han tornat: Whisper
        # pot acabar els talls fora d'ordre. Els talls buits també compten com fets.
        prefix = []
        for tros in estat.trossos:
            if tros.text is None:
                break
            if not text_es_buit(tros.text):
                prefix.append(Segment(inici=tros.inici, fi=tros.fi, text=tros.text.strip()))
        en_progres(prefix, sum(t.text is not None for t in estat.trossos), len(estat.trossos))

    publica()
    carpeta_trossos = carpeta_treball / CARPETA_TROSSOS
    pendents = {
        tros.index: carpeta_trossos / tros.fitxer for tros in estat.pendents()
        if fins is None or tros.fi <= fins
    }
    if not pendents:
        informa("  Tots els trossos ja estaven transcrits.")
        return

    informa(
        f"  Es transcriuen {len(pendents)} trossos amb whisper-large-v3-ca "
        f"({simultanies} alhora)…"
    )
    per_index = {tros.index: tros for tros in estat.trossos}
    fets = 0
    total = len(pendents)

    def en_acabar(index: int, text: str) -> None:
        nonlocal fets
        per_index[index].text = text
        fets += 1
        # Desar a cada tros és barat i és l'única manera que un tall a mitges no
        # llenci les crides ja pagades.
        desa_estat(carpeta_treball, estat)
        publica()
        informa(f"    [{fets}/{total}] tros {index:03d}: {text[:60] or '(buit)'}")

    asyncio.run(
        transcriu_trossos(pendents, simultanies=simultanies, pausa=pausa, en_acabar=en_acabar)
    )
    desa_estat(carpeta_treball, estat)
