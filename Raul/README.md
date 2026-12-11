# Raul — Bloc B (El teu vídeo)

Backend per al bloc B: l'usuari enganxa una URL de YouTube i en surt una `Lliçó`.

## Posada en marxa

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt    # Windows
.venv/bin/pip install -r requirements.txt        # macOS / Linux
```

Per al notebook de proves, `requirements-dev.txt` en comptes de `requirements.txt`.

Cal tenir **ffmpeg** al PATH (ja hi és en aquesta màquina).

## Com encaixa

```
validation.py   les regles: límits, errors, el contracte VideoInfo
normalise.py    deixa qualsevol fitxer reproduïble: h264 · aac · mp4 · ≤1280
       ↑  ↑
downloader.py   YouTube · Instagram · TikTok
uploader.py     fitxer local
```

Les dues fonts passen per la mateixa porta i deixen el mateix resultat.
Res del que hi ha més avall sap d'on ve un vídeo.

## `validation.py` — B-13, la porta compartida

Totes les regles en un sol lloc: límit de 5 min, mida màxima, extensions,
`SourceError` i el contracte `VideoInfo`. **El perill que evita**: canviar el límit
en una font i oblidar l'altra.

`check_language()` és el ganxo per comprovar que l'àudio és català. Sense detector no
fa res; quan existeixi `transcriber.py` se li passa i la comprovació s'activa de cop
per als enllaços i per als fitxers pujats alhora.

## `normalise.py` — que es pugui reproduir

Garanteix, vingui d'on vingui: **h264 · aac · mp4 · cap costat per sobre de 1280 ·
`+faststart`**. Tria el camí més barat que ho compleixi: deixar-ho estar → canviar
el contenidor → reconvertir.

No és teòric. YouTube serveix VP9 (Safari no el reprodueix), TikTok serveix HEVC
(Chrome i Firefox no el reprodueixen), i els verticals venen a 1080x1920.

## `downloader.py` — B-12

Baixa el vídeo de **YouTube, Instagram o TikTok**, amb el límit de durada comprovat
**abans** de baixar res.

```bash
.venv/Scripts/python downloader.py "https://www.youtube.com/watch?v=..."
.venv/Scripts/python downloader.py "<url>" --probe-only    # només metadades
.venv/Scripts/python downloader.py "<url>" --json          # sortida per a l'API
.venv/Scripts/python downloader.py "<url>" -v              # amb progrés de yt-dlp
```

Com a mòdul:

```python
from downloader import download, probe, DownloadError

try:
    result = download("https://youtu.be/...")
    print(result.path, result.from_cache)
except DownloadError as err:
    print(err.code, err.message)   # message ja és en català, per ensenyar-lo tal qual
```

### Què fa i per què

| | |
|---|---|
| **Límit de 5 min** | Es comprova amb `probe()`, sense baixar cap byte (B-13). |
| **Caché permanent** | Els fitxers es guarden per id de YouTube a `data/videos/`. Si ja hi és, es retorna immediatament (B-16). |
| **Caché sense xarxa** | L'id es treu de la URL localment i les metadades del `.json` del costat: un vídeo ja baixat es resol en ~0,6 ms i **funciona sense internet**. |
| **Errors explicables** | Tot error de yt-dlp es mapeja a un `code` per als logs i un `message` en català per a l'usuari. |
| **Sempre reproduïble** | El que arriba passa per `normalise`: el format demanat a yt-dlp és una preferència, no una garantia. |
| **Un id per lloc** | YouTube es queda sense prefix (els fitxers ja guardats segueixen valent); TikTok `tt_`, Instagram `ig_`, pujades `up_`. |

### Quins llocs funcionen de debò

| | |
|---|---|
| **YouTube** | va bé; algun 403 quan ens limiten |
| **TikTok** | va bé. Els carrusels de fotos donen `NO_MEDIA`. Els enllaços curts (`vm.`/`vt.`) necessiten una consulta a la xarxa per saber l'id |
| **Instagram** | **sovint demana sessió iniciada** → `NEEDS_LOGIN`. Els reels públics de vegades van. Aquí és on la pujada de fitxer val més |

### Codis d'error

`UNSUPPORTED_URL` · `RESTRICTED` · `UNAVAILABLE` · `NO_MEDIA` · `NEEDS_LOGIN` ·
`TOO_LONG` · `LIVE` · `BLOCKED` · `NETWORK` · `UNKNOWN`

Tots porten el missatge en català ja escrit i anomenen el lloc que ens ha dit que no.
`BLOCKED`, `NEEDS_LOGIN` i `UNKNOWN` conviden a pujar el fitxer directament.

## Sortida

```
data/videos/
├── <video_id>.mp4     # H.264 720p + AAC
└── <video_id>.json    # títol, durada, canal, URL
```

`data/` està al `.gitignore`: els vídeos no es pugen al repositori.

## `uploader.py` — B-12, l'alternativa a la URL

Quan la baixada de YouTube falla, l'usuari puja el fitxer. **El resultat és indistingible
del d'una URL**: mateix `VideoInfo`, mateixa carpeta, mateix tipus d'error, i sempre un
fitxer que el navegador pot reproduir.

```bash
.venv/Scripts/python uploader.py "C:/ruta/al/video.mkv"
.venv/Scripts/python uploader.py "<fitxer>" --probe-only
.venv/Scripts/python uploader.py "<fitxer>" --json
```

```python
from uploader import ingest, ingest_bytes, UploadError

r = ingest("video.mkv")                              # des de disc
r = ingest_bytes(dades, "classe.mp4")                # des d'un UploadFile de FastAPI
```

### Què fa i per què

| | |
|---|---|
| **Mateixes garanties** | Passa per `normalise`, igual que una baixada. |
| **Sense àudio, fora** | Sense pista d'àudio no hi ha transcripció, i això no es veu mirant la mida del fitxer. |
| **El mateix límit de 5 min** | Pujar no és una drecera per saltar-se'l. |
| **Caché per contingut** | L'id és el hash del fitxer (`up_xxxxxxxxxxx`), així el mateix vídeo amb un altre nom no es reprocessa. |
| **Àudio sol** | Un mp3 passa i surt com a `.m4a`. La porta oberta al pòdcast del diagrama, de franc. |

Les comprovacions van de barates a cares: existeix → mida → extensió → ffprobe → durada →
hash → convertir. Un fitxer dolent es rebutja en mil·lisegons.

### Codis d'error

`NOT_FOUND` · `EMPTY` · `TOO_BIG` · `UNSUPPORTED_FORMAT` · `UNREADABLE` · `NO_AUDIO` ·
`TOO_LONG` · `CONVERT_FAILED` · `NO_FFMPEG` · `TIMEOUT`

`UploadError` i `DownloadError` són germans (tots dos de `SourceError`), així l'API pot capturar els dos orígens amb un sol
`except` i encara distingir-los quan li convingui.

## `proves.ipynb` — banc de proves

Obre'l a VS Code i tria el kernel **Python (Raul .venv)**. *Run All* i ja està.

```
40 correctes · 0 fallades · 0 errors · 3 saltades
```

Dos interruptors a la cel·la de configuració:

| | |
|---|---|
| `RUN_NETWORK` | proves que surten a internet |
| `RUN_SLOW` | proves que baixen vídeos sencers |

Amb els dos a `False` queda una passada offline: tot `uploader` i la lògica pura del
baixador, en pocs segons. Les proves de `uploader` no surten mai a internet; els fitxers
de prova es fabriquen amb ffmpeg allà mateix.
Útil mentre edites codi; posa'ls a `True` abans de donar res per bo.

`autoreload` ja està activat: pots editar un `.py` i tornar a executar només la cel·la de
proves, sense reiniciar el kernel.

### Com hi afegeixes un mòdul nou

La secció 5 del notebook té la plantilla. Les seccions 3.2–3.4 ja estan creades i saltades
per a `audio.py`, `transcriber.py` i `lesson.py`: quan el fitxer existeixi, la prova deixa
de saltar sola i només cal omplir-la. La 3.1 (`uploader`) ja està plena i serveix d'exemple.

## Pendent del bloc B

- [x] B-12 — baixada de YouTube, Instagram i TikTok (`downloader.py`)
- [x] B-12 — pujada de fitxer com a alternativa (`uploader.py`)
- [x] B-13 — regles compartides per totes les fonts (`validation.py`)
- [ ] B-13 — comprovar que l'àudio és català: el ganxo hi és, falta el detector
- [ ] B-14 — cua de processat amb estats i pantalla d'espera
- [ ] B-15 — generació per davant del punt de reproducció
