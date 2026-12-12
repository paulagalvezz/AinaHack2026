# Backend

## ffmpeg: cal tenir-lo abans de res

**`ffmpeg` i `ffprobe` han de ser al PATH.** No s'instal·len amb `pip` i no hi ha
manera d'evitar-los: tota pujada i gairebé tota baixada hi passa. Si falten, el
codi ho diu amb el codi d'error `NO_FFMPEG`, però no pot continuar.

```bash
ffmpeg -version      # ha de respondre alguna cosa
ffprobe -version
```

Windows: `winget install Gyan.FFmpeg` · macOS: `brew install ffmpeg` ·
Debian/Ubuntu: `sudo apt install ffmpeg`

## Posada en marxa

```bash
python -m venv .venv
.venv/Scripts/pip install -r backend/requirements.txt    # Windows
.venv/bin/pip install -r backend/requirements.txt        # macOS / Linux
```

Tot s'executa **des de l'arrel del repositori**, no des de `backend/`.

## Bloc B — d'una URL o un fitxer a un vídeo reproduïble

```
app/services/validation.py   les regles: límits, errors, el contracte VideoInfo
app/services/normalise.py    deixa qualsevol fitxer reproduïble: h264 · aac · mp4 · ≤1280
            ↑  ↑
app/sources/downloader.py    YouTube · Instagram · TikTok
app/sources/uploader.py      fitxer pujat per l'usuari
```

Les dues fonts passen per la mateixa porta i deixen el mateix resultat a
`data/videos/`. **Res del que hi ha més avall sap d'on ve un vídeo**: rep un
`VideoInfo` i un `.mp4`, i prou.

### Des de codi

```python
from app.sources.downloader import download, probe, DownloadError
from app.sources.uploader import ingest, ingest_bytes, UploadError
from app.services.validation import SourceError

try:
    r = download("https://youtu.be/...")      # o ingest_bytes(dades, "classe.mp4")
    print(r.info.title, r.path, r.from_cache)
except SourceError as err:
    print(err.code, err.message)              # message ja és en català
```

`DownloadError` i `UploadError` són **germans**, totes dues filles de `SourceError`:
amb un sol `except SourceError` s'atrapen les dues fonts, i encara es poden
distingir quan convingui.

### Des de la línia d'ordres

```bash
python -m app.sources.downloader "https://www.youtube.com/watch?v=..."
python -m app.sources.downloader "<url>" --probe-only   # només metadades, no baixa
python -m app.sources.downloader "<url>" --json         # sortida per a l'API
python -m app.sources.uploader "C:/ruta/al/video.mkv"
```

Des de `backend/`, o des de l'arrel amb `PYTHONPATH=backend`.

### Què garanteix

| | |
|---|---|
| **Sempre reproduïble** | h264 · aac · mp4 · cap costat per sobre de 1280 · `+faststart`. No és teòric: YouTube serveix VP9 (Safari no el reprodueix), TikTok serveix HEVC (Chrome i Firefox no), i els verticals venen a 1080x1920. |
| **Límit de 5 min** | Es comprova **abans** de baixar cap byte. Pujar un fitxer no és una drecera per saltar-se'l. |
| **Caché permanent** | Per id a `data/videos/`. Un vídeo ja baixat es resol en ~0,6 ms **sense tocar la xarxa** (B-16). |
| **Sense àudio, fora** | Sense pista d'àudio no hi ha transcripció, i això no es veu mirant la mida del fitxer. |
| **Errors explicables** | Cada error porta un `code` per als logs i un `message` en català per ensenyar tal qual a l'usuari. |

Ids per origen: YouTube sense prefix, TikTok `tt_`, Instagram `ig_`, pujades `up_`
(el hash del contingut, així el mateix fitxer amb un altre nom no es reprocessa).

### Quins llocs funcionen de debò

| | |
|---|---|
| **YouTube** | va bé; algun 403 quan ens limiten |
| **TikTok** | va bé. Els carrusels de fotos donen `NO_MEDIA` |
| **Instagram** | **sovint demana sessió iniciada** → `NEEDS_LOGIN`. Aquí és on la pujada de fitxer val més |

### Codis d'error

Baixada: `UNSUPPORTED_URL` · `RESTRICTED` · `UNAVAILABLE` · `NO_MEDIA` ·
`NEEDS_LOGIN` · `TOO_LONG` · `LIVE` · `BLOCKED` · `NETWORK` · `UNKNOWN`

Pujada: `NOT_FOUND` · `EMPTY` · `TOO_BIG` · `UNSUPPORTED_FORMAT` · `UNREADABLE` ·
`NO_AUDIO` · `TOO_LONG` · `CONVERT_FAILED` · `NO_FFMPEG` · `TIMEOUT`

## Sortida

```
data/videos/
├── <id>.mp4     # h264 ≤1280 + aac
└── <id>.json    # títol, durada, canal, URL
```

El contingut de `data/videos/` està al `.gitignore` (la carpeta es manté amb un
`.gitkeep`): cap vídeo ni cap àudio es puja al repositori, es tornen a baixar
amb `seed.py`.

## Catàleg — `catalog/videos.json`

La llista triada a mà de vídeos que ofereix l'app: 20 vídeos, 5 categories, 4 a
cada una. És l'únic contingut que decideix una persona i no el pipeline, així
que **sí que va al repositori** (a diferència de `data/videos/`, que està
ignorat).

Una persona hi escriu `id`, `categoria`, `tipus_contingut` i `url`. La resta
—`titol`, `video_id` i `durada`— es demana a la plataforma amb
`downloader.probe()`, que llegeix les metadades **sense baixar cap byte**.

```bash
python -m app.services.catalog                # omple el que falti
python -m app.services.catalog --force        # torna a demanar-ho tot
python -m app.services.catalog --dry-run      # ensenya què faria, no escriu
```

```python
from app.services.catalog import afegeix_metadades, carrega, categories, per_categoria

afegeix_metadades()                 # {"completats", "errors", "categories_desconegudes", ...}
carrega()                           # les entrades, per servir-les al frontend
categories()                        # les 5 categories, en ordre
per_categoria("Esports")            # les entrades d'una categoria
```

**`video_id` és el camp que lliga el catàleg amb la resta.** L'`id` del catàleg
és editorial (`CAT-007`); tot el pipeline va per l'id de la plataforma
(`tt_7716317089560136982`), que és el nom del fitxer a `data/videos/` i la clau
de `videos.id` a la BD. Lligar-ho per `url` no funcionaria: els enllaços curts
de TikTok (`vm.tiktok.com/...`) no són la URL que retorna la plataforma.

```python
from app.sources.downloader import download
from bbdd import processa_video

for e in carrega():
    r = download(e["url"])
    processa_video(r.path, titol=e["titol"], url=e["url"], categoria=e["categoria"])
```

Els enllaços es consulten en paral·lel (8 alhora). Un que falli no atura la
resta: queda a `errors` amb el codi i el missatge de sempre, i l'entrada manté
el que tingués. El fitxer s'escriu de cop (fitxer temporal + `replace`), així
que una execució interrompuda no deixa el catàleg a mitges. Les categories es
comproven contra les 5 de `CATEGORIES`: una que no hi sigui es reporta, no es
corregeix sola.

## Sembrar la biblioteca — `scripts/seed.py`

**Els vídeos no són al repositori.** Són grans i no són nostres, així que cadascú
se'ls baixa un cop. Transcriure'ls també és d'un sol cop: queda a la base de
dades i ja no es torna a fer.

```bash
# 1. ffmpeg al PATH (mireu més amunt) i l'entorn, des de l'arrel del repositori:
python -m venv .venv
.venv/Scripts/pip install -r backend/requirements.txt    # Windows
.venv/bin/pip install -r backend/requirements.txt        # macOS / Linux

# 2. la clau de l'API al fitxer .env de l'arrel del repositori:
#    AINA_API_KEY=la-teva-clau

# 3. baixar i transcriure els vint vídeos del catàleg:
.venv/Scripts/python backend/scripts/seed.py             # Windows
.venv/bin/python backend/scripts/seed.py                 # macOS / Linux
```

La baixada són un parell de minuts; la transcripció triga el que triga passar
~47 minuts d'àudio per Whisper. **Es pot aturar i tornar a engegar quan sigui**:
els vídeos ja baixats i les transcripcions ja fetes se salten, i no costen res.

| Opció | Per a què |
|---|---|
| `--baixa-nomes` | Només baixa. No cal la clau de l'API. |
| `--only CAT-003 CAT-007` | Només aquests vídeos del catàleg. |
| `--limit 3` | Els tres primers, per provar. |
| `--dry-run` | Ensenya què faria, sense fer res. |
| `--force` | Torna a baixar i transcriure encara que ja hi siguin. |

Si falta `AINA_API_KEY`, el programa ho diu i para de seguida (sense ella, el
client es quedaria esperant una resposta per teclat que ningú veuria). Mentre no
la tingueu, `--baixa-nomes` ja deixa els vídeos a punt.

Un enllaç que falli no atura la resta: surt a la llista d'errors del final i els
altres dinou continuen.

## Biblioteca compartida — `app/services/library.py`

El catàleg és la **llavor**; la biblioteca és el que l'app ensenya de debò: la
taula `videos` de `data/transcripcions.db`. Hi ha els vint vídeos del catàleg,
un cop processats, **més tot el que hi afegeix qualsevol persona** des d'un
enllaç o un fitxer. Una pujada la veu tothom: hi ha una biblioteca, no una per
usuari.

```python
from app.services.library import (categories, videos, detalls,
                                  assigna_categoria, reanomena, SENSE_CATEGORIA)

categories()                                    # les 5, amb quants vídeos té cada una
videos("Esports")                               # els vídeos d'una categoria
videos(SENSE_CATEGORIA)                         # els que ningú ha classificat encara
assigna_categoria("up_1f3c8a9b2d4", "Esports")  # classificar una pujada nova
reanomena("up_1f3c8a9b2d4", "Entrevista a l'Aitana Bonmatí")
```

| Funció | Què fa |
|---|---|
| `categories()` | Les 5 categories **sempre**, encara que una tingui 0 vídeos: si desapareix del filtre, ningú no hi pot tornar a posar res. Al final, i només si n'hi ha, `Sense categoria` amb els que queden per classificar. |
| `videos(categoria=None)` | La biblioteca, o una categoria. Cada vídeo porta `font` (YouTube, TikTok, Instagram, pujada), deduïda de l'id: no cal cap columna nova. |
| `detalls(video_id)` | Un vídeo. |
| `assigna_categoria(video_id, categoria)` | El posa en una categoria o el canvia de categoria. No torna a transcriure res. |
| `reanomena(video_id, titol)` | Li posa el nom de debò. |
| `normalitza_categoria(text)` · `normalitza_titol(text)` | Les regles, per validar abans de desar. |
| `es_del_cataleg(video_id)` · `ids_del_cataleg()` | Si un vídeo és dels vint triats a mà. |

```bash
python -m app.services.library --categories
python -m app.services.library --sense-categoria
python -m app.services.library --assigna up_1f3c8a9b2d4 "Esports"
python -m app.services.library --reanomena up_1f3c8a9b2d4 "Títol de debò"
python -m app.services.library --reanomena LOqa0vEzXq8 "..." --forca   # vídeo del catàleg
```

**Qui pot editar què.** Els vídeos que afegeix la gent els pot arreglar
qualsevol: és el sentit d'una biblioteca compartida. Els vint del catàleg, no
—`DEL_CATALEG`—, perquè estan triats i revisats a mà i ningú els ha de poder
reanomenar sense voler. Cada vídeo porta `del_cataleg`, així el frontend només
ensenya el botó d'editar a qui el pot fer servir. L'equip ho pot saltar
(`permet_cataleg=True`, o `--forca` a la línia d'ordres), però un vídeo del
catàleg es canvia millor al JSON, on el canvi es veu al git.

**Triar categoria és opcional.** Qui puja un vídeo pot no triar-ne cap: queda a
`Sense categoria`, a la vista de tothom, i qualsevol el pot classificar després.
Això no és cap error, és la cua de feina.

**Per què cal reanomenar.** Un fitxer pujat es titula amb el nom del fitxer
(`VID_20261212_094133`), i algun TikTok torna com a `TikTok video #7716…` perquè
el post no té descripció. Això ho ha d'arreglar una persona.

**Per què es validen les categories.** Una categoria escrita a mà no és una
errada petita: és un vídeo que desapareix de tots els filtres i que ningú no
anirà a buscar. `assigna_categoria` perdona les majúscules i els espais, però
una categoria que no sigui una de les cinc la rebutja amb `CATEGORIA_INVALIDA`.
Els errors són `LibraryError`, germana de `DownloadError` i `UploadError`: un
sol `except SourceError` continua cobrint tot el backend.

Els canvis es desen **a la base de dades, mai a `catalog/videos.json`**: aquell
fitxer és la llavor que hi ha al git, no l'estat viu. El mòdul no importa ni
yt-dlp ni res de la transcripció, així que un procés d'API el pot carregar sol.

## Proves — `tests/proves.ipynb`

Obre'l a VS Code, tria el kernel del `.venv` i *Run All*.

```
40 correctes · 0 fallades · 0 errors · 3 saltades
```

Dos interruptors a la cel·la de configuració: `RUN_NETWORK` (proves que surten a
internet) i `RUN_SLOW` (proves que baixen vídeos sencers). Amb els dos a `False`
queda una passada offline de pocs segons, útil mentre edites. Posa'ls a `True`
abans de donar res per bo.

Les seccions 3.2–3.4 ja estan creades i saltades per a `audio.py`, `transcriber.py`
i `lesson.py`: quan el fitxer existeixi, la prova deixa de saltar sola.

## Pendent del bloc B

- [x] B-12 — baixada de YouTube, Instagram i TikTok
- [x] B-12 — pujada de fitxer com a alternativa
- [x] B-13 — regles compartides per totes les fonts
- [ ] B-13 — comprovar que l'àudio és català: el ganxo (`check_language`) hi és, falta el detector
- [ ] B-14 — cua de processat amb estats i pantalla d'espera
- [ ] B-15 — generació per davant del punt de reproducció
