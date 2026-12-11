# AinaHack2026

Repte 1

### Instal·lació

```bash
pip install openai imageio-ffmpeg python-dotenv numpy silero-vad-lite
```

La clau de l'API es llegeix de `AINA_API_KEY` al fitxer `.env` de l'arrel del repositori. Els vídeos es posen a `data/` i han de durar com a màxim 10 minuts.

### Flux complet

```python
from bbdd import processa_video, carrega_transcripcio, context_paraula
from definition import defineix
from translate import tradueix_transcripcio
from questions import genera_preguntes, corregeix

video_id = processa_video("video.mp4", titol="Llicències obertes", url="https://...")  # transcriu i desa a la BD
transcripcio = carrega_transcripcio(video_id)                                          # segments curts amb temps

traduccio = tradueix_transcripcio(transcripcio, "es")

c = context_paraula(video_id, segment_id=3, posicio=0)                                 # paraula clicada
definicio = defineix(c["frase"], c["w"], "es")

quiz = genera_preguntes(transcripcio, "es")
resultat = corregeix(quiz, [0, 2, 1])
```

Totes les transcripcions tenen el mateix format, de manera que es poden passar a qualsevol funció:

```python
{"video_id", "titol", "durada", "segments": [{"id", "start", "end", "text", "words": [{"w", "start", "end"}]}]}
```

---

### `cliente.py`

Client compartit de l'API de l'AINA Hack. El fan servir tots els altres mòduls.

| Funció | Què fa |
|---|---|
| `get_client()` | Crea el client (una sola vegada) amb la clau del `.env`. |
| `alia(messages)` | Crida ALIA 40B en mode ràpid (sense raonament) i retorna el text. |
| `alia_json(messages)` | Crida ALIA, extreu el JSON de la resposta i torna a provar si surt mal format. |

### `transcripcion.py`

Transcriu un vídeo amb Whisper català. Com que Whisper no retorna marques de temps, l'àudio es talla en finestres: un detector de veu (Silero VAD) troba els trams on es parla, de manera que la música i els silencis no s'envien a Whisper. Cada finestra dura entre 8 i 12 segons aproximadament, i el temps de cada paraula s'estima segons el nombre de lletres.

| Funció | Què fa |
|---|---|
| `transcriu_video(video)` | Transcripció per finestres (8–12 s), amb temps per paraula. Les finestres es transcriuen en paral·lel. |
| `divideix_segments(transcripcio, max_paraules=8)` | Divideix els segments llargs en trossos de 8 paraules com a màxim, preferentment en un signe de puntuació. Cada tros manté els seus segons. No torna a cridar Whisper. |
| `transcriu_video_sencer(video)` | Transcriu tot el vídeo d'una sola vegada. El text surt millor, però sense marques de temps. |
| `desa(transcripcio, fitxer)` | Desa una transcripció en JSON. |

```python
from transcripcion import transcriu_video, divideix_segments, transcriu_video_sencer

finestres = transcriu_video("video.mp4")      # el nom d'un fitxer de data/ o una ruta
petites   = divideix_segments(finestres)
sencera   = transcriu_video_sencer("video.mp4")
```

Cada finestra comença en minúscula i sense punt final, perquè sovint talla a mitja frase. Els textos que Whisper s'inventa sobre la música («♪», «Subtítols…») es descarten.

### `bbdd.py`

Fa les tres transcripcions d'un vídeo, les relaciona entre elles i ho desa tot a SQLite (`data/transcripcions.db`). Funciona com a memòria cau: un vídeo ja processat no torna a cridar Whisper.

La relació es fa paraula per paraula: cada paraula sap a quina finestra, a quin segment curt i a quina frase de la transcripció sencera pertany. Així, quan l'usuari clica una paraula d'un segment curt, se'n pot obtenir la frase completa com a context per a la definició.

| Funció | Què fa |
|---|---|
| `processa_video(video, titol, url, force=False)` | Transcriu, relaciona i desa. Si el vídeo ja hi és, no fa res (amb `force=True` el torna a processar). Si es passa una `url` d'un vídeo ja desat, l'actualitza. |
| `carrega_transcripcio(video_id, tipus="segments")` | Recupera una transcripció. `tipus`: `"segments"` (curts), `"finestres"` o `"sencera"`. |
| `context_paraula(video_id, segment_id, posicio)` | Per a una paraula clicada, retorna la paraula, els seus segons i la frase completa. |
| `carrega_frases(video_id)` | Frases de la transcripció sencera. |
| `llista_videos()` | Vídeos desats amb `id`, `titol`, `url` i `durada`. |

Taules: `videos`, `finestres`, `segments`, `frases` i `paraules`. La taula `paraules` és la que relaciona les altres.

### `translate.py`

Traducció amb SalamandraTA 7B. Inclou els 43 idiomes del model a `IDIOMES` (codi → nom en anglès, com l'espera el model) i `NOMS_IDIOMA` (codi → nom en català, per demanar a ALIA que respongui en aquell idioma).

| Funció | Què fa |
|---|---|
| `tradueix(text, desti, origen="ca")` | Tradueix un text. |
| `tradueix_transcripcio(transcripcio, desti)` | Tradueix tots els segments en paral·lel i en manté l'`id` i els temps, alineats amb el vídeo. |

```python
tradueix("Bon dia a tothom!", "es")             # "¡Buenos días a todos!"
tradueix_transcripcio(transcripcio, "ar")
```

### `definition.py`

Definició contextualitzada d'una paraula: explica què vol dir la paraula **en aquella frase concreta**. La mateixa paraula pot donar definicions diferents segons la frase (per exemple, «banc» per seure o per treure diners). ALIA 40B escriu la definició en català i tradueix la paraula a l'idioma de l'usuari; SalamandraTA tradueix la definició.

| Funció | Què fa |
|---|---|
| `defineix(frase, paraula, idioma="es")` | Retorna `{nom_original, tipus, nom_traduit, definicio, definicio_traduida}`. `definicio` és en català i `definicio_traduida`, en l'idioma de l'usuari. |

```python
defineix("Ens asseiem en un banc de la plaça.", "banc", "es")
```

La paraula es marca amb «» dins la frase. Si no hi apareix exactament, es fa la consulta igualment amb la frase sense marcar.

### `questions.py`

Preguntes de comprensió del vídeo amb ALIA 40B. Les preguntes i les opcions són en català, i l'explicació de la resposta, en l'idioma de l'usuari. La correcció es fa en codi, sense cap model.

| Funció | Què fa |
|---|---|
| `genera_preguntes(transcripcio, idioma="es", n=3)` | Crea `n` preguntes tipus test de 3 opcions i en comprova el format. |
| `corregeix(quiz, respostes)` | Corregeix les respostes (índex de l'opció triada a cada pregunta) i calcula els punts (10 per encert). |
| `valida_preguntes(preguntes)` | Comprova que el JSON d'ALIA té el format esperat. La crida `genera_preguntes`. |

```python
quiz = genera_preguntes(transcripcio, "es")
corregeix(quiz, [1, 0, 2])   # {"encerts", "total", "punts", "detall"}
```
