# Com s'arrenca en local

Cal **dues terminals de PowerShell** obertes alhora, totes dues a `C:\LMPET\AinaHack`.

## 1. Backend — FastAPI, port 8000

```powershell
cd C:\LMPET\AinaHack\backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API: <http://127.0.0.1:8000/api/cataleg>
- Documentació automàtica: <http://127.0.0.1:8000/docs>
- Mitjans: <http://127.0.0.1:8000/media/> (servits amb `StaticFiles`, amb suport de
  peticions per rang — és el que permet saltar dins del vídeo)

Si encara no tens l'entorn virtual:

```powershell
cd C:\LMPET\AinaHack\backend; python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Frontend — Next, port 3000

```powershell
cd C:\LMPET\AinaHack\frontend; npm run dev
```

- Aplicació: <http://localhost:3000/>
- [Mapa interactiu del projecte](http://localhost:3000/mapa). La simulació funciona
  només amb el frontend i no consumeix quota d'AinaKIT. Els recomptes pressuposen
  consultes diferents i cap reintent. Els exemples de `src/app/mapa/flow.ts` fan
  servir el nombre de talls de `media/_treball/<id>/estat.json` abans de la fusió.
  Per comprovar els càlculs, des de `frontend/` amb Node 22.18 o posterior, executa
  `node --test tests/mapa.test.mjs`.

Si encara no tens les dependències: `cd C:\LMPET\AinaHack\frontend; npm install`

## Per què dos ports i cap problema de CORS

`frontend/next.config.ts` reescriu `/api/*` i `/media/*` cap a `http://127.0.0.1:8000`.
Per al navegador tot ve de `localhost:3000`, així que no hi ha CORS i no cal configurar-lo
al backend. **El backend ha d'estar engegat abans que el frontend serveixi cap pàgina
útil**, perquè el catàleg es demana des del navegador.

## Dades de prova

`catalog/_prova.json` és **bastida de desenvolupament**: text provisional, no una
transcripció real. Depèn que `media/prova-noticies.mp4` existeixi (còpia de
`bibliotecaVideos/noticias.mp4`). Ni `media/` ni `bibliotecaVideos/` es versionen, així
que en una màquina nova cal copiar el vídeo a mà:

```powershell
Copy-Item C:\LMPET\AinaHack\bibliotecaVideos\noticias.mp4 C:\LMPET\AinaHack\media\prova-noticies.mp4
```
