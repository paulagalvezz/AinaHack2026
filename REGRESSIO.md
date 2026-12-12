# Llista de regressió

Un recorregut per apartat ja validat. **Es passa sencera a cada ronda**, no una mostra: la
pregunta que importa no és «això nou funciona?» sinó «ha trencat res del que ja anava?»
(CLAUDE.md §11).

Es valida sempre a **Google Chrome**, amb la consola i la pestanya de xarxa obertes, amb
els dos servidors aixecats (vegeu [README-dev.md](README-dev.md)).

| # | Apartat | Recorregut | Què ha de passar | Última ronda |
|---|---|---|---|---|
| R1 | A-0 | `GET http://127.0.0.1:8000/api/cataleg` | 200 amb la llista de lliçons, accents correctes | fusió main ✅ |
| R2 | A-0 | `GET /api/cataleg/no-existeix` | 404 amb missatge **en català** | fusió main ✅ |
| R3 | A-0 | `curl -H "Range: bytes=1000000-1100000" /media/<fitxer>.mp4` | **206 Partial Content** amb `content-range`. Si torna 200, el salt està trencat | fusió main ✅ |
| R4 | A-1 | Obrir `localhost:3000/` | Graella del catàleg amb portada, durada, temàtica, nivell i estat | fusió main ✅ |
| R5 | A-1 | Clicar una targeta | Navega a `/llico/<id>` | fusió main ✅ |
| R6 | A-1 | Obrir `/llico/no-existeix` | Pantalla d'error en català, no pàgina en blanc ni excepció | fusió main ✅ |
| R7 | A-2 | A la pàgina de la lliçó, prémer *Reprodueix* | El vídeo avança i el botó passa a *Pausa* | fusió main ✅ |
| R8 | A-2 | Prémer *Salta a 0:30* mentre es reprodueix | Salta a ~0:32 i **continua reproduint**; a la xarxa, `206` sobre el mitjà | fusió main ✅ |
| R9 | A-2 | Mirar la consola després del recorregut | **Cap error ni excepció**. Només avisos de dev de Next | fusió main ✅ |
| R10 | A-2 | Mirar la pàgina a 1568 px i a 375 px | Dues columnes a escriptori; una sola columna a mòbil, sense desbordaments | fusió main ⚠️ mòbil no vist |
| R11 | A-3 | Reproduir i mirar el panell de transcripció | La frase en curs es resalta sola i avança amb el vídeo | fusió main ✅ |
| R12 | A-3 | Aturar-se en un **forat de silenci** entre dues frases | Es manté resaltada l'última frase; **no parpelleja** ni es queda sense cap | fusió main ✅ |
| R13 | A-3 | Deixar córrer el vídeo amb el panell obert | El panell segueix la frase en curs, i **`window.scrollY` no es mou** | fusió main ✅ |
| R14 | A-3 | Fer scroll a mà dins del panell mentre es reprodueix | El seguiment s'atura i apareix **«Torna a seguir el vídeo»** | fusió main ✅ |
| R15 | A-3 | Esperar uns segons sense tocar res | El seguiment es reprèn sol i torna a la frase en curs | fusió main ✅ |
| R16 | A-4 | **Amb el vídeo en pausa**, clicar una frase llunyana | Salta al seu segon i **segueix en pausa** | fusió main ✅ |
| R17 | A-4 | **Amb el vídeo reproduint**, clicar una frase | Salta al seu segon i **segueix reproduint** | fusió main ✅ |
| R18 | A-4 | Tabular fins a una frase i prémer Enter | Salta al seu segon; anell de focus visible | fusió main ✅ |
| R19 | A-2+A-3 | Prémer *Salta a 0:30* amb el panell obert | El vídeo salta **i el panell hi va darrere**, resaltant la frase d'aquell segon | fusió main ✅ |

## Ronda «fusió de main» (12/12, matinada)

Passada sencera de R1 a R19 **amb la lliçó real** `noticies` (26 segments de Whisper
d'Aina), no amb la bastida. Tot verd. A més:

- `main` fusionada a `canonada` sense trencar res: `contracte.py` i `main.py` intactes.
- 16 tests passen.
- El segment fusionat de 10,4 s es resalta correctament mentre avança el vídeo.
- Mòbil: **segueix sense validar**. És l'únic punt pendent de tota la llista.

## Encara no validat

- `npm run build` de producció: mai executat. Només `tsc --noEmit` i `eslint`, tots dos nets.
- **Mòbil: no validat.** El subagent ho va comprovar dins d'un iframe de 375 px; l'agent revisor va intentar redimensionar la finestra de Chrome a 390 px i **el canvi no va arribar a la finestra**, així que la vista de mòbil **no s'ha vist mai de veritat**.
- Arrossegar la barra de desplaçament del panell amb el ratolí: no dispara `wheel`, només l'event `scroll`. No provat.
- `onTouchMove` en un dispositiu tàctil real: no provat.
- Una lliçó `nomes_audio`, i una lliçó amb centenars de segments: no provades.
- Estat d'error del catàleg amb el backend caigut: el codi hi és, el recorregut no s'ha fet.
- `onError` del `<video>`: el codi hi és, el recorregut no s'ha fet.
- No hi ha cap test automàtic. `backend/tests/` és buit.

## Reduir aquesta llista

Si es fa llarga i cal escurçar-la, **és decisió de l'usuari, no de l'agent revisor**
(CLAUDE.md §11). No es deixa de provar res sense preguntar-ho abans.
