# AinaHack 2026 — Guia per a OpenAI Codex

Abans de començar cada tasca d'implementació, torna a llegir `AGENTS.md`.

[`.codex/config.toml`](.codex/config.toml) defineix els models de desenvolupament i revisió. L'aplicació
continua fent servir els models Aina descrits a §7.

| Rol | Model de Codex | Esforç de raonament |
|---|---|---|
| Agent principal i revisor | GPT Astra 6.3 (`gpt-6.3-astra`) | Mitjà (`medium`) |
| Executors i tots els subagents | GPT Sol 6.1 (`gpt-6.1-sol`) | Mitjà (`medium`) |

> **Revisat l'11/12/2026.** Substitueix la versió anterior, que descrivia el disseny
> *PRISMA* (descomposició d'un contingut en perfils d'audiència amb Three.js). Aquell
> plantejament s'ha abandonat. Si trobes referències a Three.js, a `PRISMA-diseno.md` o a
> `PROPUESTAS-RETO1.md`, són obsoletes: aquests fitxers ja no existeixen.

---

## 1. Context

- **Esdeveniment:** AinaHack 2026 (Eurecat / Projecte Aina). 24 h de desenvolupament.
- **Repte:** Repte 1 — eines d'IA per a la creació de continguts en català.
- **Nom del projecte:** pendent de decidir. No n'inventis cap.
- **Document de referència de l'abast:** [mvp.html](mvp.html) — la llista de funcionalitats
  amb dificultat i hores. **És la font de veritat per a què es construeix.**
- **Document de referència de l'API:** [AINA_Hack_2026__Guia_dels_models.html](AINA_Hack_2026__Guia_dels_models.html)
  — **és la font de veritat per a com es criden els models.**

---

## 2. Què és el producte

Una plataforma per **aprendre català amb vídeos**, propis o del catàleg.

1. L'usuari tria un vídeo del catàleg **o enganxa una URL de YouTube**.
2. Es reprodueix amb la **transcripció sincronitzada** al costat.
3. **Clica una paraula o una frase** → el vídeo es para → apareix una targeta amb
   *què vol dir* · **què vol dir aquí** · *sinònim fàcil*, i el so de la paraula.
4. En acabar, un **qüestionari de 3 preguntes**.
5. El perfil acumula paraules noves, minuts de català i ratxa de dies.

### L'enquadrament davant del jurat

El Repte 1 demana **produir, adaptar i difondre** contingut en català, i això és una eina de
consum. L'encaix s'ha de dir explícitament, i es defensa així:

> El contingut en català ja existeix. El problema és que molta gent no el pot consumir.
> Aquesta eina crea la capa de comprensió que falta. I quan l'usuari porta el seu vídeo,
> **l'estem adaptant**, que és literalment el verb de l'enunciat.

Dues frases més que han de sortir a la presentació:

- *«El catàleg creix sol: cada usuari que porta un vídeo l'està regalant als següents.»*
- La tesi de La Botiga: *aprens català → guanyes espurnes → les gastes en cultura en català
  → i això et fa necessitar més català.*

---

## 3. Abast

L'ordre el va decidir l'usuari: **primer A, B i C. D i E al final.**

| Bloc | Què | Estat |
|---|---|---|
| **A** | Catàleg, reproductor, transcripció sincronitzada, **clic a la paraula**, àudio | **Es fa ara** |
| **B** | URL de YouTube: formulari, descàrrega, validacions, cua, generació, cache | **Es fa ara** |
| **C** | Qüestionari de 3 preguntes i tornada al segon de la resposta | **Es fa ara** |
| **D** | Perfil, ratxa, col·lecció de paraules, XP i espurnes | **Al final** |
| **E** | La Botiga (pantalla estàtica de recompenses) | **Al final** |

> L'estat **apartat per apartat** (fet i validat / en curs / pendent) no és aquí: viu a
> [mvp.html](mvp.html) i s'actualitza després de cada validació superada (§11).

### Fora de l'abast — no ho facis sense preguntar

- Gravar la veu de l'usuari ni avaluar-ne la pronunciació. *(Escoltar sí: A-9 i A-10.)*
- Vídeos de més de 5 minuts.
- Panell de professor, aules, grups.
- Bescanvi real de recompenses, pagaments, socis.
- Funcions socials, comentaris, rànquings entre usuaris.
- App mòbil nativa — però que el navegador mòbil no estigui trencat.
- Pujades al núvol i desplegament: **pregunta abans de desplegar res enlloc**.
- Desbloquejos: **res es bloqueja**. YouTube és lliure des del primer minut.

### Viabilitat — avís obert

Amb les estimacions de `mvp.html`, A+B+C són **61 h** i la capacitat realista d'un equip de
4 persones és **~56 h**. **No hi cap tal com està.** Hi ha una proposta de retallada
**pendent de validar amb l'usuari**; no l'apliquis pel teu compte:

- Partir B-15 en **B-15a** (generació mandrosa amb cache, ~2,5 h, imprescindible) i
  **B-15b** (prefetch per davant del punt de reproducció, ~3 h, desitjable). La targeta ja
  mostra esquelet de càrrega, així que la versió mandrosa és acceptable.
- Deixar caure A-8 (selecció lliure) i C-19 (qüestionari per a vídeos d'usuari).
- Fer una **«D de demo»** de ~4 h al mig del hackató —mètrica gran, ratxa i estadístiques
  amb **dades sembrades, sense login ni persistència real**— en lloc d'una D completa de
  15-16 h al final.
- Pujar E-28 (La Botiga, 1,5 h): és el tancament de la presentació, no un extra.

---

## 4. Les cinc decisions que no es toquen

1. **Els temps per frase.** La transcripció ve **sense marques de temps** al format per
   defecte i `verbose_json` està trencat. Sense temps no hi ha transcripció sincronitzada,
   ni pausa al lloc correcte, ni salt a la frase, ni retall d'àudio. **Solució:** trossejar
   l'àudio **pels silencis** amb ffmpeg abans de transcriure; cada tros és una frase de la
   qual saps l'inici perquè l'has tallat tu.
2. **Pausar primer, explicar després.** La pausa és instantània sempre. La targeta apareix
   amb esquelet de càrrega i s'omple quan arriba la resposta. **Mai a l'inrevés.**
3. **El catàleg precalculat és la xarxa de seguretat.** Processa els 20 vídeos **abans** de
   la demo. Si el dissabte falla l'API, la demo ha de seguir existint.
4. **Tot el que es vegi a la demo ha de tenir camí alternatiu:** URL *i* pujada de fitxer
   *i* galeria precarregada. La descàrrega de YouTube es trencarà algun dia; la pujada de
   fitxer ha de ser visible, no amagada.
5. **El clic a la paraula mana.** Si a les 03:00 la URL funciona i el clic va regular, s'ha
   perdut el hackató. La URL sense el clic és un transcriptor; el clic sense la URL encara
   és el producte.

---

## 5. Arquitectura — el contracte `Lliçó`

El catàleg i YouTube **no són dos sistemes**: són la mateixa canonada executada en dos
moments. Es construeix un cop (`font → Lliçó`), s'executa offline sobre 20 enllaços —i això
**és** el catàleg— i s'exposa per HTTP —i això **és** la funció de YouTube.

```
FONTS                        NUCLI                     MÒDULS
Catàleg ─┐                                        ┌─ Qüestionari
URL      ─┼──────▶  ┌─────────────────┐  ──────▶  ├─ Col·lecció
Fitxer   ─┘         │     LLIÇÓ       │           └─ Botiga
                    └─────────────────┘
```

Una `Lliçó` conté sempre, vingui d'on vingui:

- el mitjà reproduïble (vídeo o només àudio)
- `segments[]` → `{ inici, fi, text }`
- les explicacions per paraula i per frase
- les preguntes
- metadades: títol, origen, llicència, durada, temàtica

**Tot el que hi ha a la dreta només coneix la `Lliçó`.** Mai sap si ve del catàleg o d'un
enllaç que ha enganxat l'usuari.

⚠️ **No construeixis un sistema de plugins.** La dosi correcta de modularitat en 24 h és
exactament una: **un contracte i dues implementacions de font**. La resta, directe i
acoblat.

---

## 6. Stack

- **Backend:** Python + FastAPI.
- **Frontend:** React (TypeScript) amb Next.
- **Base de dades:** SQLite. Prou per a 24 h i una màquina, i no necessita servei a part.
- **Autenticació:** pendent. Si cal, que la resolgui el frontend amb un proveïdor ja fet i
  que el backend només verifiqui el testimoni. **No escriguis OAuth en Python.**

### Estructura de carpetes

La va crear l'equip i **mana sobre qualsevol altra**. Si aquest document i el repositori es
contradiuen, **mana el repositori**.

```
backend/
  app/
    sources/      fonts: catàleg, URL de YouTube, pujada de fitxer   (P1)
    pipeline/     ffmpeg, tall per silencis, muntatge de la Lliçó    (P1)
    llm/          crides als models Aina                             (P2)
    services/     lògica de domini sobre la Lliçó                    (P2)
    routers/      endpoints FastAPI                                  (P2)
    contracte.py  el contracte Lliçó            COMPARTIT I CONGELAT
    main.py       arrencada de l'aplicació      COMPARTIT I CONGELAT
  scripts/        precàlcul dels 20 vídeos                           (P1)
  tests/
catalog/          catàleg precalculat: un JSON per lliçó   (es versiona)
data/             SQLite i estat de les feines   COMPARTIT (no es versiona)
frontend/
  src/app/        pantalles Next                                     (P3)
  src/components/ components React                                   (P3)
  src/lib/        client de l'API i utilitats                        (P3)
  public/                                                            (P3)
```

Dues carpetes de la màquina que **no es versionen** i no surten aquí: `/media/` (mitjans
generats per la canonada) i `bibliotecaVideos/` (vídeos de prova).

### Punts de fricció coneguts

1. **El vídeo necessita peticions per rang (Range).** Si el serveixes des d'un endpoint
   propi que retorna el fitxer sencer, **el reproductor no podrà saltar** — i saltar és el
   clic a la frase i la tornada al segon de la resposta fallada. Serveix-lo amb el servidor
   de fitxers estàtics, que ja suporta Range. **No escriguis el teu propi endpoint de
   descàrrega de vídeo.**
2. **CORS: evita'l en lloc de configurar-lo.** Next pot reescriure `/api/*` cap al backend;
   per al navegador tot és el mateix origen.
3. **Les tasques de fons moren amb el procés.** S'executen després de la resposta i al
   mateix procés: si el servidor recarrega, la feina a mitges es perd. Patró segur: **estat
   de la feina a la base de dades** i el frontend pregunta cada 2 segons. El sondeig és
   menys elegant i no es trenca mai.
4. **Dues cares, un sol cap.** **Tota la lògica al backend. Next és només client.** El
   contracte de l'API és la frontera entre les dues meitats de l'equip.
5. **Next, en mode simple.** Aquí gairebé tot és interactiu: components de client a tot
   arreu, sense accions de servidor, sense carregar dades des del servidor.

### Concurrència

- Client HTTP asíncron amb un **semàfor** que limiti les crides simultànies a l'API de
  models. Sense topall, el precàlcul de 20 vídeos xocarà amb el límit del servei.
- **Agrupa:** demana les explicacions de 20 paraules en **una sola crida** que retorni JSON.
- **Desa el progrés del precàlcul a disc:** si peta al vídeo 14, que no comenci pel 1.
- Filtra les paraules buides (articles, preposicions, auxiliars) abans de demanar-ne
  explicació: redueixes el volum a la meitat.

---

## 7. API dels models Aina

> **Obligatori:** abans d'escriure o modificar qualsevol crida als models,
> consulta [AINA_Hack_2026__Guia_dels_models.html](AINA_Hack_2026__Guia_dels_models.html).
> És l'única font de veritat per a endpoints, paràmetres, límits i format de resposta. No
> escriguis cap crida de memòria ni per analogia amb l'API d'OpenAI, encara que l'endpoint
> sembli compatible. Si la guia i aquest document es contradiuen, **mana la guia**: avisa'n
> i actualitza aquest fitxer.

Base URL `https://hackathon-api.applied-intelligence.bsc.es/v1`, autenticació
`Authorization: Bearer $AINA_API_KEY`.

> **Corregit l'11/12/2026 contra la guia.** Aquest apartat deia abans
> `https://api.helmcode.com/v1` amb `$HELMCODE_API_KEY`, i que CatDecide anava a
> `/systemone`. Les tres coses eren falses. Mana la guia.

Límits del servei: **60 peticions per minut i 20 alhora** per equip. La clau **caduca el
14 de desembre**.

| Funció | Tag | Endpoint |
|---|---|---|
| LLM (explicacions, preguntes) | `alia-40b` | `/chat/completions` |
| LLM agents | `prelude-9b` | `/chat/completions` |
| Traducció | `salamandra-ta-7b` | `/chat/completions` |
| ASR (transcripció) | `whisper-large-v3-ca` | `/audio/transcriptions` |
| TTS (so de la paraula) | `matxa-tts-ca` | `/audio/speech` |
| Decisió (avaluar resposta oberta) | `catdecide-1` | `/chat/completions` |

### Regles innegociables

- **La clau API va en una variable d'entorn, mai escrita al codi ni al frontend.** En
  aquest projecte el `.env` **sí** es versiona i els tres el comparteixen pel repositori:
  decisió de l'usuari de l'11/12/2026, perquè l'aplicació no es desplega a cap servidor i
  la clau caduca el 14/12/2026. És una excepció conscient a la pràctica habitual, **no la
  revertis ni avisis de la clau**.
- **Cap crida als models des del navegador.** Tot passa pel backend.
- **Whisper:** `language=ca`, **mai `verbose_json`** (torna el text buit). El servei
  transcriu sencers els àudios de fins a 10 minuts, però **sense marques de temps**: el
  troceig per silencis amb ffmpeg segueix sent obligatori, no per mida sinó per obtenir
  els temps per frase (§4, decisió 1).
- **SalamandraTA:** prompt literal amb els espais exactes, `temperature: 0`, **sense**
  `frequency_penalty`. Context 8k: trossejar per paràgrafs.
- **Matxa:** una frase per petició, `voice` és una cadena de `"0"` a `"7"`,
  `response_format` `wav` o `mp3`, dates escrites en paraules (`12/12` es llegeix «dotze
  dotze»), `speed` reduït per a la versió lenta de la paraula. Només parla català.
- **ALIA:** context **32 768 tokens** (prompt + `max_tokens`); perfil ràpid
  `temperature: 0.1`, `max_tokens: 8192`. `stream: true` a les crides llargues (sense
  streaming, >2 min = error **408**, no 524); el raonament es desactiva amb
  `"chat_template_kwargs": {"enable_thinking": false}` (dins d'`extra_body` amb l'SDK
  d'OpenAI), i arriba a part a `message.reasoning_content`; **validar sempre el JSON
  contra un esquema**, un reintent i després plantilla per defecte.
- **CatDecide:** es crida a `/chat/completions`; el cos amb `state` i `questions` va com a
  text JSON dins del missatge d'usuari i la resposta torna com a text JSON a
  `message.content`. Sense `temperature` ni `max_tokens`. Totes les preguntes sobre el
  mateix `state` en una sola crida. Comprova
  `decided`; si el model no n'està segur en una resposta oberta, **dona-la per bona**: no
  castiguis l'usuari pel dubte de la màquina.
- Perquè ALIA no s'inventi definicions: demana-li que l'explicació **se sustenti en la frase
  del vídeo i que la citi**.

---

## 8. Llengua

- **Tot el que es desenvolupa va en català:** textos d'interfície, comentaris del codi, noms
  de components i variables de domini, missatges de commit, README i documentació.
- **Excepcions:** paraules clau del llenguatge, APIs de tercers i noms de llibreries es
  mantenen tal com són.
- **Conversa amb l'usuari:** en castellà, llevat que demani el contrari.
- Si un text ha d'anar en un altre idioma, ha de quedar clar al codi que és contingut
  generat, no interfície.

---

## 9. Entorn

- **Carpeta:** `C:\LMPET\AinaHack` (Windows, PowerShell).
- **Repositori:** https://github.com/paulagalvezz/AinaHack2026.git
  — aquest projecte **no** va a l'organització `lamansionporeltejado`, malgrat ser dins de
  `C:\LMPET`.
- **Navegador:** Google Chrome. **Tota validació es fa aquí** — vegeu §11, *Mètode: el
  subagent construeix, tu valides*.
- **Desplegament:** no definit. **Pregunta abans de desplegar res enlloc.**

---

## 10. Treball en equip i git

Som **3 persones** al mateix repositori. El repartiment de carpetes és el de §6.

- Branques: `main` (sempre funciona, és la demo) i una branca de treball per persona. La de
  l'usuari és **`canonada`** (existeix també a `origin`).
- `git pull --rebase origin main` abans de fusionar. **Fusionar cada ~2 hores.**

### Commit, push i merge — regla fixa

- **Quan l'usuari digui «fes commit» o «fes push», va sempre a la seva branca** (`canonada`),
  mai a `main`. Si no diu cap branca, és la seva: no ho preguntis i no triïs tu.
- **Única excepció, el commit de tancament d'apartat** (§11): quan una validació passa, es
  commiteja a `canonada` sense esperar que l'usuari ho demani. El `push`, en canvi, sempre
  a petició seva.
- **Mai a `main` si no t'ho demana explícitament.** Si et trobes amb `main` com a branca
  activa, atura't i avisa'l **abans** de commitejar o pujar res.
- **Mai facis merge a `main` sense validar-ho junts primer.** L'ordre és: validació al
  navegador (§11) → ho proposes a l'usuari → ell decideix. No fusionis pel teu compte, no
  obris cap auto-merge i no facis `push` a `main`.
- **Propietat de fitxers:**
  - **P1 — canonada:** `backend/app/sources/`, `backend/app/pipeline/`, `backend/scripts/`
  - **P2 — comprensió:** `backend/app/llm/`, `backend/app/services/`, `backend/app/routers/`
  - **P3 — web:** `frontend/`
  - **Compartits i congelats:** `backend/app/contracte.py`, `backend/app/main.py`, `data/`
- **Abans d'editar un fitxer compartit o de canviar el contracte `Lliçó`, avisa l'usuari.**
  Un canvi al contracte bloqueja les tres persones alhora.
- No commitis mai la base de dades SQLite, els mitjans de `/media/` ni els vídeos de
  `bibliotecaVideos/`. El `.env`, en canvi, **sí** es comparteix (§7).
- El catàleg precalculat es comparteix, però només el text: `catalog/*.json`.
- **La clau de l'API és compartida entre els tres:** no llancis el precàlcul dels 20
  vídeos si algun altre el pot estar executant.

---

## 11. Com treballar aquí

- **Hackató, no producte.** Una cosa que emociona guanya a sis que funcionen a mitges.
- **No ampliïs l'abast pel teu compte.** Si creus que cal, pregunta-ho abans.
- **Mai generis codi en temps d'execució amb un LLM.** Vocabulari tancat, esquemes
  validats, plantilles per defecte.
- **Vídeos de demo amb llicència Creative Commons** o propis, amb una pantalla de crèdits
  que n'indiqui les fonts.
- **No inventis dades, xifres ni resultats de cap model.** Si una cosa no s'ha verificat
  contra l'API, digues que no s'ha verificat.
- A la demo, arriba amb la sessió oberta i un perfil ja sembrat. **No facis login en
  directe.**

### Mètode: el subagent construeix, tu valides

**El revisor principal (GPT Astra 6.3)** delimita cada apartat, en delega la implementació,
revisa els canvis amb `git diff` i comprova a Chrome la funcionalitat nova i les anteriors.
Només el revisor actualitza l'estat i fa el commit de tancament després de validar.

**Cada executor o subagent (GPT Sol 6.1)** implementa l'encàrrec dins dels fitxers assignats,
executa les proves pertinents i comunica al revisor els canvis, els resultats i què queda
per comprovar. No delega de nou ni fa commits pel seu compte.

#### Delegació

- **Un subagent per apartat** de la fase (A-1, A-5, B-12…). L'encàrrec ha de dir sempre:
  quin apartat és, quins fitxers pot tocar, què **no** pot tocar (el contracte `Lliçó` i els
  fitxers compartits de §10) i què vol dir estar acabat.
- **Mantén els models i l'esforç de la taula inicial.** Si cal indicar-los explícitament
  a `spawn_agent`, fes servir `fork_turns="none"`, `model="gpt-6.1-sol"` i
  `reasoning_effort="medium"`. Inclou el context necessari i indica que llegeixi
  `AGENTS.md`. Si el model no està disponible, avisa l'usuari abans de substituir-lo.
- **Reutilitza el subagent** per a correccions o apartats relacionats. Si encara treballa,
  envia-li les indicacions amb `send_message`. Si ja ha acabat, reprèn la feina amb
  `followup_task` quan l'entorn ofereixi aquestes eines.
- **Si no hi ha relació, tanca'l i crea'n un de nou.** Un subagent carregat amb el context
  d'un altre apartat confon més que no ajuda.
- **Mai dos subagents alhora sobre els mateixos fitxers.**

#### Validació — quan el subagent avisa que ha acabat

> **La regla, sencera:** després de **cada** apartat, l'agent revisor ha de comprovar des del
> navegador **la funcionalitat nova que s'acaba d'implementar i totes les anteriors**, per
> validar que no s'ha trencat res.

- Obre **Google Chrome** i prova-ho tu: aixeca backend i frontend, fes el **recorregut real
  de l'usuari** —no només carregar la pàgina— amb la **consola** i la **pestanya de xarxa**
  obertes.
- **Totes les anteriors vol dir totes**, no una mostra: cada apartat ja validat es torna a
  provar a cada ronda. La pregunta que importa no és «això funciona?», sinó «**ha trencat res
  del que ja anava?**».
- Mantén una **llista de regressió** escrita amb un recorregut per apartat ja validat, i
  amplia-la amb l'apartat nou just després de donar-lo per bo. Així la ronda següent ja el
  porta inclòs i no te'n deixes cap.
- Si la llista es fa llarga i vols reduir-la, **és decisió de l'usuari, no teva**: pregunta-ho
  abans de deixar de provar res.
- Para atenció al que es trenca amb més facilitat: el salt dins del vídeo (peticions Range),
  la pausa instantània, els estats de càrrega i els missatges d'error en català.
- **No et fiïs de l'informe del subagent.** Que digui que funciona no vol dir que funcioni:
  fins que no ho has vist a Chrome, no està fet.
- Si falla, torna-ho al mateix subagent amb el que has vist exactament, i **no passis a
  l'apartat següent** fins que estigui resolt.
- **Digues sempre què has comprovat i què no.** Si no has pogut obrir Chrome o provar alguna
  cosa, digues-ho clarament; no donis per bo allò que no has vist funcionar.

#### Després de cada validació superada: actualitza `mvp.html`

[mvp.html](mvp.html) porta l'estat de cada apartat, perquè d'un cop d'ull es vegi on som.
**És obligatori actualitzar-lo quan una validació passa**, en la mateixa tanda de feina, no
més tard.

- L'estat viu **només** a l'objecte `ESTAT` del `<script>` del final de `mvp.html`, en el
  format `'codi': ['estat', 'nota']`. No toquis el marcatge de les targetes: la pastilla,
  el color i els comptadors els pinta el script tot sol.
- Tres estats i res més:
  - **`validat`** — fet **i** vist funcionar a Chrome, amb la llista de regressió sencera
    passada. A la nota: la data, els recorreguts (`R20–R27`), la ronda i les mesures que
    hagis pres tu.
  - **`encurs`** — començat però no validat del tot. A la nota, **què falta exactament**
    (una bastida que encara no crida el model, codi sense pantalla que l'usi…).
  - **`pendent`** — sense començar. Sense nota.
- **Si no ho has vist funcionar a Chrome, no és `validat`.** L'informe d'un subagent no val
  (§11); mig apartat tampoc. Davant del dubte, `encurs` amb la nota dient què queda.
- Les notes van **en castellà**, com la resta de `mvp.html`, i poden portar `<code>` i
  `<strong>`.
- Ordre de la ronda: validar a Chrome → ampliar `REGRESSIO.md` amb el recorregut nou →
  actualitzar `ESTAT` a `mvp.html` → **fer commit** → informar l'usuari. `REGRESSIO.md`
  guarda **com** es prova; `mvp.html` guarda **on som**. Han de dir el mateix.
- Si una validació descobreix una **regressió** en un apartat que ja era `validat`,
  torna'l a `encurs` amb la nota del que s'ha trencat. L'estat no és un trofeu: ha de
  reflectir la realitat d'ara mateix.

#### Tancament de l'apartat: commit abans de començar el següent

> **La regla:** quan el revisor acaba una validació, **ha de fer commit abans de començar
> l'apartat següent de la fase**. Cap apartat nou arrenca amb l'anterior sense commitejar.

- Va sempre a la branca de l'usuari, **`canonada`**. Mai a `main` (§10).
- **És l'única excepció** a la regla de §10 de no commitejar si l'usuari no ho demana: aquí
  l'autorització és la validació superada. **El `push` no entra a l'excepció**: segueix sent
  només quan l'usuari ho demani.
- El commit porta **el codi de l'apartat i els dos fitxers d'estat alhora** (`REGRESSIO.md`
  i `mvp.html`), perquè el codi i l'estat no se separin mai. Qualsevol commit ha de deixar
  les tres coses dient el mateix.
- Missatge en català, curt, amb el codi de l'apartat al davant:
  `A-5: pausa i targeta en clicar una paraula`.
- **Si la validació falla, no hi ha commit.** Es torna al subagent (§11) i no es tanca res.
- Si en el moment de commitejar hi ha canvis d'un altre apartat barrejats, **no els
  arrosseguis**: commiteja només el que s'ha validat i digues-ho a l'usuari.

---

## 12. Convencions de codi

- Comentaris només on aporten: el *per què*, no el *què*.
- Noms de domini en català: `llico`, `segment`, `explicacio`, `paraula`, `comprensio`,
  `espurnes`, `ratxa`.
- Res de claus, testimonis ni URLs privades al codi.
- Commits en català, curts i descriptius.

---

## 13. Criteris del jurat

Disseny de la solució · Originalitat · **Paper dels components Aina** · Replicabilitat ·
Escalabilitat · **Usabilitat** · Disseny funcional · **Qualitat d'implementació (inclou
disseny i apartat visual)** · Participació femenina · **Impacte social**.

L'apartat visual i la usabilitat són criteris puntuables explícits: **la interfície no és
decoració**.
