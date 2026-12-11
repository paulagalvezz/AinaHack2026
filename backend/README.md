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

El contingut de `data/videos/` està al `.gitignore`: els vídeos no es pugen al repositori.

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
