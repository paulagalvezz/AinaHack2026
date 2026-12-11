"""D'una llista de silencis a una llista de trossos que semblin frases.

Per què trossegem, si Whisper es menja deu minuts sencers: perquè la transcripció
torna **sense marques de temps** i `verbose_json` està trencat. Si tallem nosaltres,
l'inici de cada tros el sabem perquè l'hem decidit (CLAUDE.md §4, decisió 1).

Els llindars són constants amb nom a propòsit: caldrà tocar-los amb altres vídeos.
Els valors de sota estan mesurats sobre `bibliotecaVideos/noticias.mp4` (140,76 s):
amb -25 dB i 0,25 s surten 42 trossos de 3,4 s de mitjana i 6,2 s el més llarg. Els
valors «de llibre» (-30 dB, 0,4 s) donaven trossos de fins a 33 s, que no són frases.
"""

from __future__ import annotations

from dataclasses import dataclass

# Detecció de silencis (paràmetres del filtre `silencedetect` de ffmpeg).
SOROLL_SILENCI_DB = -25.0
DURADA_MINIMA_SILENCI_S = 0.25

# Post-procés dels trossos.
DURADA_MINIMA_TROS_S = 1.2  # un «sí» solt no és una frase: es fusiona amb el veí
DURADA_MAXIMA_TROS_S = 14.0  # per sobre d'això el frontend subratllaria un paràgraf


@dataclass(slots=True)
class Tros:
    """Un fragment d'àudio amb els seus temps reals dins del mitjà."""

    inici: float
    fi: float

    @property
    def durada(self) -> float:
        return self.fi - self.inici


def _punts_de_tall(silencis: list[tuple[float, float]], durada: float) -> list[float]:
    """Talla **pel mig** de cada silenci.

    Així els trossos queden enganxats i cobreixen tot el mitjà: no es perd ni un
    fonema pel camí, i cada tros arriba a Whisper amb una mica de silenci als dos
    extrems, que és el que l'ASR prefereix.
    """
    punts = [0.0]
    for inici, fi in sorted(silencis):
        centre = (max(0.0, inici) + min(durada, fi)) / 2
        if punts[-1] < centre < durada:
            punts.append(centre)
    punts.append(durada)
    return punts


def _fusiona_els_curts(trossos: list[Tros], durada_minima: float) -> list[Tros]:
    """Enganxa cada tros massa curt amb el veí **més curt** dels dos.

    Triar el veí més curt evita anar alimentant sempre el mateix tros fins a fer-ne
    un de desmesurat.
    """
    if len(trossos) <= 1:
        return trossos

    resultat = [Tros(tros.inici, tros.fi) for tros in trossos]
    while len(resultat) > 1:
        index = next(
            (i for i, tros in enumerate(resultat) if tros.durada < durada_minima), None
        )
        if index is None:
            break
        if index == 0:
            vei = 1
        elif index == len(resultat) - 1:
            vei = index - 1
        else:
            vei = index - 1 if resultat[index - 1].durada <= resultat[index + 1].durada else index + 1
        primer, segon = sorted((index, vei))
        resultat[primer] = Tros(resultat[primer].inici, resultat[segon].fi)
        del resultat[segon]
    return resultat


def _parteix_els_llargs(trossos: list[Tros], durada_maxima: float) -> list[Tros]:
    """Parteix en parts iguals el que passi del màxim.

    Aquí ja no queda cap silenci net per on tallar —tots s'han fet servir abans—,
    així que es talla per força. És un tall pitjor que el del silenci, però val més
    això que subratllar mig minut de vídeo com si fos una frase.
    """
    resultat: list[Tros] = []
    for tros in trossos:
        if tros.durada <= durada_maxima:
            resultat.append(tros)
            continue
        parts = int(tros.durada // durada_maxima) + 1
        mida = tros.durada / parts
        for i in range(parts):
            inici = tros.inici + i * mida
            fi = tros.fi if i == parts - 1 else tros.inici + (i + 1) * mida
            resultat.append(Tros(inici, fi))
    return resultat


def calcula_trossos(
    silencis: list[tuple[float, float]],
    durada: float,
    durada_minima: float = DURADA_MINIMA_TROS_S,
    durada_maxima: float = DURADA_MAXIMA_TROS_S,
) -> list[Tros]:
    """Silencis → trossos contigus, cap de massa curt ni de massa llarg."""
    if durada <= 0:
        return []

    punts = _punts_de_tall(silencis, durada)
    trossos = [Tros(punts[i], punts[i + 1]) for i in range(len(punts) - 1)]
    trossos = [tros for tros in trossos if tros.durada > 0]
    trossos = _fusiona_els_curts(trossos, durada_minima)
    trossos = _parteix_els_llargs(trossos, durada_maxima)
    return [Tros(round(tros.inici, 3), round(tros.fi, 3)) for tros in trossos]
