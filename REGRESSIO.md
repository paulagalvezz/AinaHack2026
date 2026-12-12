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
| R15 | A-3 | Després del scroll a mà, esperar **12 s** sense tocar res, amb el vídeo reproduint-se i canviant de frase | El seguiment **es queda aturat**: la pastilla no canvia ni un cop i el panell **no es mou sol** | A-3b ✅ |
| R16 | A-4 | **Amb el vídeo en pausa**, clicar una frase llunyana | Salta al seu segon i **segueix en pausa** | fusió main ✅ |
| R17 | A-4 | **Amb el vídeo reproduint**, clicar una frase | Salta al seu segon i **segueix reproduint** | fusió main ✅ |
| R18 | A-4 | Tabular fins a una frase i prémer Enter | Salta al seu segon; anell de focus visible | fusió main ✅ |
| R19 | A-2+A-3 | Prémer *Salta a 0:30* amb el panell obert | El vídeo salta **i el panell hi va darrere**, resaltant la frase d'aquell segon | fusió main ✅ |
| R20 | A-5 | Comparar el text del DOM amb `GET /api/cataleg/<id>` | Unint les paraules es recupera el text **caràcter per caràcter**, a tots els segments | A-5a ✅ |
| R21 | A-5 | **Amb el vídeo reproduint**, clicar una paraula | Es pausa **a l'instant** i **no salta** al principi de la frase | A-5a ✅ |
| R22 | A-5 | Mirar la targeta just després del clic | Apareix amb **esquelet** als tres blocs; el vídeo **no es mou de lloc** | A-5a ✅ |
| R23 | A-5 | Amb la targeta plena, clicar una altra paraula | Torna a l'esquelet, **sense text de la paraula anterior** | A-5a ✅ |
| R24 | A-5 | Tancar amb Escape, amb el botó ✕ i clicant fora | Es tanca i el vídeo **segueix en pausa** | A-5a ✅ |
| R25 | A-5 | Prémer **«Continua el vídeo»** | Es tanca **i reprèn** la reproducció | A-5a ✅ |
| R26 | A-5 | Tabular fins a una paraula i prémer Enter | Pausa i obre la targeta **sense saltar**; Enter sobre la **frase** segueix saltant sense obrir targeta | A-5a ✅ |
| R27 | A-5 | Forçar la fallada de l'explicació (`SIMULA_FALLADA`) | Missatge **en català** amb `role="alert"` i **«Torna-ho a provar»**; el vídeo segueix en pausa | A-5a ✅ |
| R28 | A-5b | Clicar una paraula **nova** | La targeta s'omple amb text d'ALIA en ~2,5 s; els **tres blocs diuen coses diferents** | A-5b ✅ |
| R29 | A-5b | Clicar **la mateixa** paraula un altre cop | S'omple a l'instant des de la cache, **sense cap crida nova** | A-5b ✅ |
| R30 | A-5b | Clicar una **paraula buida** (`una`, `el`, `de`) | Resposta immediata de vocabulari tancat, **sense gastar cap crida a ALIA** | A-5b ✅ |
| R31 | A-5b | Comprovar la **cita** contra el text del segment | La cita és un fragment **literal**; si el model no en dona cap de literal, la targeta surt **sense cita**, mai amb una d'inventada | A-5b ✅ |
| R32 | A-5b | Tallar el servei de models i clicar una paraula | `503` amb codi, targeta d'error **en català**, vídeo en pausa, i **«Torna-ho a provar» recupera** | A-5b ✅ |
| R33 | A-7 | Passar el ratolí per una fila de la transcripció | Apareix el botó **«Explica-la»**; a la resta de files, no | A-7 ✅ |
| R34 | A-7 | Clicar «Explica-la» amb el vídeo reproduint | Pausa a l'instant i **no salta**; targeta amb capçalera **«Frase»** i els tres blocs nous | A-7 ✅ |
| R35 | A-7 | Tabular fins al botó i prémer Enter | El mateix que el clic, **sense saltar** | A-7 ✅ |
| R36 | A-7 | Clicar la **fila** (no el botó) i prémer Enter sobre la fila | **Segueix saltant i no obre cap targeta** (R16-R18 intactes) | A-7 ✅ |
| R37 | A-7 | Demanar una frase **llarga** | El primer bloc **no pot ser la frase copiada**: o està simplificada, o diu que no s'ha pogut simplificar | A-7 ✅ |
| R38 | A-7 | Tallar el servei i clicar «Explica-la» | Error **en català** que diu «d'aquesta frase», `role="alert"`, i «Torna-ho a provar» recupera | A-7 ✅ |
| R39 | A-9 | Clicar una paraula i mirar la targeta | Hi ha **«Escolta»** amb dos controls, **Normal** i **Lenta**, amb `aria-label` en català | A-9 ✅ |
| R40 | A-9 | Prémer **Normal** i després **Lenta** | Sona, i **mai sonen els dos alhora**: el segon atura el primer | A-9 ✅ |
| R41 | A-9 | Escoltar amb el vídeo en pausa | El **vídeo no es mou** ni es reprèn; Escape atura el so i el deixa en pausa | A-9 ✅ |
| R42 | A-9 | Clicar dues vegades la mateixa paraula | **Els mateixos fitxers**: no es torna a cridar Matxa | A-9 ✅ |
| R43 | A-9 | `curl -H "Range: bytes=0-999"` sobre l'àudio de `/media/audio-paraules/` | **206** amb `content-range`: el serveix `StaticFiles`, no un endpoint propi | A-9 ✅ |
| R44 | A-9 | Obrir la targeta de **frase** (A-7) | **No hi ha control de so**: l'àudio és només de paraules | A-9 ✅ |
| R45 | A-10 | Obrir la targeta de frase | Hi ha **«Escolta la frase»** amb **«Com ho diu ell»** i **«Com sona clar»**, els dos **a la mateixa fila i de la mateixa amplada** | A-10 ✅ |
| R46 | A-10 | Prémer els dos controls un darrere l'altre | Sonen, **mai alhora**, i el **vídeo no es mou** ni un fotograma | A-10 ✅ |
| R47 | A-10 | Comparar la durada del retall amb el segment | Dura el segment **+ 0,24 s**, i als extrems el marge es **retalla** (segment 0 i últim) | A-10 ✅ |
| R48 | A-10 | Tornar a obrir la mateixa frase | **Els mateixos fitxers**, ~10 ms: ni ffmpeg ni Matxa | A-10 ✅ |
| R49 | A-10 | Tallar el servei de so amb les dues versions | **Un sol avís** en català amb **un sol** «Torna a provar el so», que recupera | A-10 ✅ |
| R50 | A-10 | Tallar només la veu clara | «Com ho diu ell» segueix **actiu amb el seu àudio**; només la clara avisa i queda desactivada | A-10 ✅ |
| R51 | A-3 | Prémer **«Torna a seguir el vídeo»** | Torna a seguir, porta el panell a la frase actual i **s'hi queda**: l'estirada nostra no compta com a manual | A-3b ✅ |
| R52 | A-3 | Amb el seguiment aturat, clicar una frase | Salta al vídeo **i torna a seguir**, sense obrir cap targeta | A-3b ✅ |
| R53 | B-11 | Des del catàleg, prémer **«Porta el teu vídeo»** | Va a `/el-teu-video`; la capçalera hi porta la pastilla **«El teu vídeo»** i **«Tornar al catàleg»**, que torna | B-11 ✅ |
| R54 | B-11 | Mirar els dos camins de la pantalla | **URL i fitxer a la mateixa alçada i la mateixa amplada** (580 px i 580 px, mateix `top`), els dos amb el límit de **5 minuts dit al formulari** | B-11 ✅ |
| R55 | B-11 | Escriure una cosa que no és un enllaç i **sortir del camp** | Avís **en català** i `aria-invalid`; **mentre s'escriu no surt res** | B-11 ✅ |
| R56 | B-11 | Enganxar una URL vàlida i prémer Enter | `POST /api/feines` **de debò** → **202** i navega a `/espera/<id>`. *(Fins a B-12 l'esperat era un 404 i caixa d'error; canviat a la ronda B-12.)* | B-12 ✅ |
| R57 | B-11 | Arribar al selector de fitxer **amb el teclat** | Tab hi arriba, **l'anell de focus es veu** sobre «Tria un fitxer», i en triar-ne un surt «Triat: … · …» | B-11 ✅ |
| R58 | B-11 | Buscar text en castellà a la pantalla | **Cap**: el control de fitxer diu «Tria un fitxer» i «Cap fitxer triat», no «Seleccionar archivo» | B-11 ✅ |
| R59 | B-11 | Mirar `/el-teu-video` a 375 px | Els dos camins **s'apilen** (`top` 278 i 604), sense desbordament horitzontal | B-11 ✅ |
| R60 | B-12 | Enganxar una URL de YouTube real i enviar-la | Navega a `/espera/<id>`, acaba a **«Ja el tenim»** amb títol, durada i el vídeo **reproduint-se** | B-12 ✅ |
| R61 | B-12 | Mirar la cadència del sondeig a la pantalla d'espera | **~2000 ms** entre peticions i **s'atura** en arribar a un estat final | B-12 ✅ |
| R62 | B-12 | Enviar una URL amb React en mode estricte (doble muntatge) | **Un sol `POST /api/feines`** i **una sola descàrrega**: la feina no es duplica | B-12 ✅ |
| R63 | B-12 | Demanar un tros del vídeo acabat de baixar | **206 Partial Content** amb `content-range`: el salt dins del vídeo seguirà funcionant | B-12 ✅ |
| R64 | B-12 | Pujar un fitxer pel formulari de debò | Navega a `/espera/<id>` i acaba a «Ja el tenim» amb el mitjà reproduint-se; **un sol POST** | B-12 ✅ |
| R65 | B-12 | Enviar una URL que no existeix | Estat **`fallada`** amb missatge **en català** que ofereix **pujar el fitxer** com a sortida | B-12 ✅ |
| R66 | B-12 | Arrencar amb el registre de feines **caigut** (ruta impossible o BD retinguda) | El servidor **arrenca**; `/api/salut` i `/api/cataleg` **200**, `/api/feines` **503 en català**. La xarxa de seguretat del catàleg no cau mai | B-12 ✅ |
| R67 | B-12 | Reiniciar el servidor amb una feina a mitges | La feina queda **`fallada`** amb «La preparació s'ha interromput perquè el servidor s'ha reiniciat. Torna-ho a enviar i continuem.» | B-12 ✅ |
| R68 | Redisseny | Obrir una lliçó i mirar la pantalla | **Una sola columna**: el vídeo a tot l'ample amb el subtítol a dins i la paraula actual en or. La transcripció **no surt duplicada** a fora | Redisseny ✅ |
| R69 | Redisseny | Clicar una paraula del subtítol **amb el vídeo reproduint-se** | Targeta `PARAULA` **als 49 ms** i pausa **als 95 ms**, amb la paraula correcta i les tres seccions reals d'ALIA | Redisseny ✅ |
| R70 | Redisseny | Prémer «Explica la frase» al rètol del subtítol | Obre **la mateixa** targeta que «Explica-la» del plafó: mateixa classe, mateixos botons i **mateix text** (`mateixText: true`), amb els dos àudios d'A-10 | Redisseny ✅ |
| R71 | Redisseny | Arrossegar la barra nativa del vídeo | **16,5 s → 94,4 s**; el subtítol i la frase activa del plafó salten i **coincideixen** | Redisseny ✅ |
| R72 | Redisseny | Desplaçar el plafó a mà i prémer «Torna a seguir el vídeo» | La pastilla desapareix i **no torna** en 6 mostres; el seguiment avança (2:05 → 2:13) i `window.scrollY` no es mou | Redisseny ✅ |
| R73 | Redisseny | Prémer «Mostra la fitxa» | S'obre amb durada, temàtica, nivell, origen i llicència, i **tanca la transcripció**: mai les dues alhora | Redisseny ✅ |
| R74 | So | Prémer «Normal» **la primera vegada**, amb una paraula mai demanada abans | `readyState` **4** al clic i el fitxer sencer al buffer; **cap `waiting`**; sona als **3 ms** i dura tot el fitxer | So ✅ |
| R75 | So | Prémer «Normal» **quatre vegades seguides** | Totes entre **2 i 3 ms**, `currentTime` a 0 en cada clic i **cap parada** en cap de les quatre | So ✅ |
| R76 | So | A-10: «Com ho diu ell» i «Com sona clar» | Sona als **5 ms** sense `waiting`; prémer l'altre **atura el primer**; **tancar la targeta atura el so** | So ✅ |
| R77 | B-15a | Enganxar una URL de YouTube **nova** i esperar | Passa per **«Escoltant el vídeo i escrivint la transcripció…»** i **redirigeix sol** a `/llico/<id>` | B-15a ✅ |
| R78 | B-15a | Mirar la lliçó generada | Títol real de la font, **5 segments** amb text català i temps, `origen: youtube`, `tematica: «Portat per tu»`, `nivell: «Sense nivell»` i llicència honesta | B-15a ✅ |
| R79 | B-15a | Clicar una paraula del vídeo **generat** | Targeta `PARAULA` amb explicació real d'ALIA i **cita de la frase**; els dos botons de so actius | B-15a ✅ |
| R80 | B-15a | Mirar la portada | **5 targetes**: les 3 precalculades i les 2 portades per l'usuari, marcades **«Portat per tu»**, i s'obren igual que qualsevol altra | B-15a ✅ |
| R81 | B-15a | **Trencar** la carpeta de lliçons generades | Amb un JSON corrupte: **200 amb les 5**. Amb una lliçó incompleta: **200 amb les 5**. Amb **la carpeta fora**: **200 amb les 3 precalculades**. La xarxa de seguretat aguanta | B-15a ✅ |
| R82 | B-15a | Tornar a enganxar el mateix vídeo, en forma curta i amb `?t=` | Va **directe** a `/llico/<id>`, sense tornar a transcriure: el dedupe per id de plataforma funciona | B-15a ✅ |
| R83 | R-1 | A la pàgina de la lliçó, prémer **«Mostra el resum»** | Plafó amb **esquelet** primer i després el paràgraf del resum i les **idees clau**, en català | R-1 ✅ |
| R84 | R-1 | Tancar el plafó del resum i tornar-lo a obrir | El **mateix text a l'instant** i **cap petició nova** a `/api/resum` | R-1 ✅ |
| R85 | R-1 | Amb el resum obert, prémer «Mostra la fitxa» | El resum **es tanca**: segueix havent-hi un sol plafó alhora | R-1 ✅ |
| R86 | R-1 | `POST /api/resum` dues vegades per a la mateixa transcripció | El servei reutilitza el resultat. El paràgraf i els punts són idèntics | R-1 ✅ |
| R87 | R-1 | `POST /api/resum` amb una lliçó que no existeix | **404** amb `detail = {codi: SENSE_LLICO, missatge}` **en català** | R-1 ✅ |
| R88 | R-1 | Simular `resposta_illegible` amb HTTP 200, tallar la petició següent i tornar-ho a provar | En tots dos casos apareix un avís en català amb `role="alert"` i «Torna-ho a provar». L'últim intent recupera el resum | R-1 ✅ |
| R89 | C-17 | Sense iniciar el vídeo, prémer «Fes el qüestionari». Repetir-ho mentre es reprodueix | «Posa't a prova» en tots dos casos. El vídeo queda en pausa i el diàleg rep el focus | C-17 ✅ |
| R90 | C-17 | Recarregar la lliçó, passar de la meitat i deixar que acabi el vídeo | Un sol `POST /api/questionari` abans del final. El diàleg s'obre amb «Has acabat el vídeo» quan arriba `ended` | C-17 ✅ |
| R91 | C-17 | Fallar la primera i encertar la segona. Mirar la xarxa | La primera marca la tria i la resposta bona, i indica el minut si es coneix. La segona diu «Correcte». Cap petició en respondre | C-17 ✅ |
| R92 | C-17 | Provar espais en blanc i després escriure una resposta oberta | Amb espais no es pot enviar. Un sol `POST /api/questionari/avalua` en comprovar-la. Si el model dubta, compta com a encert | C-17 ✅ |
| R93 | C-17 | Acabar, repetir, tancar amb Escape i tornar a obrir | El marcador compta els encerts. Repetir comença de zero amb les mateixes preguntes. Tancar no torna a obrir el diàleg ni reprèn el vídeo | C-17 ✅ |
| R94 | C-17 | Simular un 503 en generar i en avaluar. Restablir el servei i prémer «Torna-ho a provar» | Avís en català, un únic botó de reintent i recuperació. Es conserva la resposta escrita | C-17 ✅ |
| R95 | C-17 | Fer que ALIA retorni dues respostes invàlides a `noticies`. Obrir el qüestionari després de la precàrrega i tornar-lo a obrir | Dues frases del vídeo amb un buit i tres opcions cadascuna, seguides de la pregunta oberta. Marcador sobre tres, sense avís ni nova petició de generació | C-17 ✅ |

### R95 · Recuperació de les tres preguntes (12/12)

Amb una resposta il·legible i una segona d'incompleta simulades a l'API, les cinc lliçons
locals han retornat tres preguntes. A Chrome s'han provat les quatre lliçons amb vídeo real
amb aquestes respostes. A `noticies`, la precàrrega, el final del vídeo i la reobertura han
compartit una petició. CatDecide ha avaluat la resposta oberta i el marcador ha estat de
2 de 3. Si no hi ha prou paraules diferents per oferir tres opcions, es manté l'oberta sola.

## Ronda C-17 · el qüestionari (12/12)

R89–R95 a Chrome 145 amb `noticies`, a 1568 i 375 px. Amb ALIA i CatDecide reals,
un error, un encert i una resposta amb dubte han donat **2 de 3**. Una resposta fora
de tema ha rebut un «no» i la indicació **0:39**. En una reproducció amb precàrrega
hi ha hagut una petició per obtenir les preguntes i una per avaluar la resposta oberta.
S'han simulat els 503 i la plantilla a Chrome. Les proves de servei cobreixen el
reintent, la plantilla i la deduplicació de peticions simultànies. S'han afegit
proves per a enunciats i cites repetits i per a opcions incorrectes que apareixen
literalment a la transcripció. El filtre no detecta totes les ambigüitats ni
corregeix noms mal transcrits. A «noticies», per exemple, un topònim apareix
escrit de dues maneres diferents i el model les ha tractades com a opcions diferents.
La compilació de producció amb Webpack i les 76 proves del servei i del client
de decisió han passat sense els canvis locals del resum.

S'han revisat R1–R88 amb els controls actuals i aquestes equivalències:

- R8, R10, R19 i R44 segueixen el redisseny i A-10. Barra nativa, una columna,
  dos àudios de frase. Salt fins a 95,2 s amb subtítol i transcripció coincidents.
  R27 es cobreix amb el 503 de R32 perquè `SIMULA_FALLADA` ja no existeix.
- R15 ha mantingut el desplaçament manual durant 12 s. A R52, amb una fila visible,
  el clic ha reprès el seguiment. Forçar el desplaçament fins a una fila fora de
  pantalla amb l'eina de prova també pot activar el mode manual.
- R40–R50 i R74–R76 s'han mesurat amb els esdeveniments d'àudio de Chrome,
  sense escolta humana. Quatre reproduccions completes de «coalició» sense
  `waiting`. Els errors de xarxa s'han simulat al navegador.
- R53–R82 en un entorn temporal. Tant YouTube com el fitxer han obert una
  lliçó reproduïble després de la transcripció (B-15a substitueix la previsualització
  de R60 i R64). R66, R67 i R81 s'han comprovat per HTTP amb dades de prova.
  R83–R88 amb els canvis locals del resum. Cap prova en un mòbil físic.

## Ronda «fusió de main» (12/12, matinada)

Passada sencera de R1 a R19 **amb la lliçó real** `noticies` (26 segments de Whisper
d'Aina), no amb la bastida. Tot verd. A més:

- `main` fusionada a `canonada` sense trencar res: `contracte.py` i `main.py` intactes.
- 16 tests passen.
- El segment fusionat de 10,4 s es resalta correctament mentre avança el vídeo.
- Mòbil: **segueix sense validar**. És l'únic punt pendent de tota la llista.

## Ronda «A-5a» (12/12)

Passada sencera de R1 a R27 amb les dues lliçons. **Tot verd.** Mesures de l'agent revisor,
no de l'informe del subagent:

- Integritat del text: **26/26 i 45/45 segments idèntics** al JSON del backend, caràcter a
  caràcter. 429 i 443 paraules clicables.
- **La pausa triga 0,5 ms** des del clic (`dt` del vídeo: 0,001 s). És al mateix tick, no
  espera cap re-render. Decisió 2 del CLAUDE.md, mesurada.
- Esquelet visible **als 50 ms** amb els tres blocs buits; omplert després.
- El reproductor **no es mou** en obrir la targeta: dx 0, dy 0, `scrollY` 0.
- Zero peticions de xarxa des de la targeta: l'única crida de la pàgina és
  `/api/cataleg/noticies`.
- Consola neta després del recorregut sencer.

### R15 arreglat (era deute d'A-3, no una regressió d'A-5)

El seguiment es reprenia sol i **3 segons després tornava enrere tot sol**. La causa era
`FINESTRA_PROGRAMATICA_MS = 800`: l'animació suau de tornada dura més de 800 ms quan la
distància és gran, i els events `scroll` que arribaven després es prenien per manuals.

Confirmat que era preexistent amb un A/B (`git stash push -u -- frontend/`): amb **0
paraules clicables** passava igual. L'alçada mitjana de fila és **79,9 px amb i sense
A-5**, o sigui que A-5 no va tocar el layout.

Ara es vigila l'arribada al destí amb `requestAnimationFrame` en lloc d'un termini fix.
Mesurat després de l'arreglo, amb la roda cap amunt i el vídeo reproduint:

| | `noticies` | `_prova` |
|---|---|---|
| distància de tornada | 1.613 px | 2.072 px |
| als 5 s | Segueix | Segueix |
| als 8 s | **Segueix** | **Segueix** |
| als 12 s | **Segueix** | **Segueix** |

### Mòbil: vist per fi, però amb reserva

A **370 px**: columna única (transcripció sota el vídeo), **sense desbordament
horitzontal**, 429 paraules clicables, i la targeta com a **full inferior de 327 px** que
hi cap sencer.

**Reserva important:** s'ha mesurat dins d'un **iframe de 375 px**, que sí avalua les
media queries contra el seu propi viewport, però **no és un mòbil**: no hi ha tàctil, ni
agent d'usuari mòbil, ni barra del navegador que canvia d'alçada. Segueix sense provar-se
en un dispositiu real.

### Avís sobre l'eina, no sobre el codi

La finestra de Chrome va quedar **minimitzada i fora de pantalla** (`outerWidth` 159,
`screenX` −21333) per una crida de redimensionat d'un subagent, i `resize_window` no la
recupera: diu «success» i no canvia res. Amb la finestra així, **el gest físic de la roda
no arriba a la pàgina**. Els recorreguts de roda d'aquesta ronda s'han fet despatxant
`WheelEvent` + `scrollTop` sobre el panell, que és el mateix parell d'events que genera
una roda a nivell de DOM i recorre el mateix codi, **però no és el ratolí**. Els clics per
referència, les tecles i les captures sí que funcionen amb normalitat.

**Repassat.** L'usuari va restaurar la finestra (1280×752 a 0,0) i R14 i R15 s'han tornat
a passar amb la **roda de debò** (`computer scroll`, no events despatxats):

- R14: **1 event `wheel`** i 41 de `scroll` arriben al panell; va de 1.613 a 613 px i surt
  «Torna a seguir el vídeo». ✅
- R15: el panell torna sol a 1.673 px i es queda a «Segueix el vídeo» als **5, 8 i 12 s**,
  amb 73 events de `scroll` pel camí. No torna enrere. ✅

**No cridis `resize_window`**: és el que va deixar la finestra fora de pantalla, i no la
recupera. Per això la vista de mòbil segueix comprovada només per iframe.

## Ronda «A-5b + A-6» (12/12)

ALIA connectat de debò. Passada de R1 a R32 **contra l'aplicació real**
(`uvicorn app.main:aplicacio`), no contra el llançador de proves del subagent. Tot verd,
consola sense errors.

Mesures de l'agent revisor:

| | |
|---|---|
| Pausa des del clic | **0,6 ms** (no ha canviat amb A-5b) |
| Esquelet visible | 5 blocs als 60 ms **i encara als 560 ms** |
| Paraula nova | 2.548 ms (`coalició`), 2.684 ms (`protestes`), 2.535 ms (`presó`) |
| Paraula repetida | **123 ms**, des de la cache, sense cap crida |
| Paraula buida (`una`) | immediata, **zero crides a ALIA** |

Qualitat del que torna ALIA, comprovada paraula a paraula:

- `presó` → general «Lloc on es tanquen les persones que han comès un delicte» · aquí «la
  pena de presó que poden rebre les persones que bloquegen una carretera o una via de
  tren». **Els dos blocs diuen coses diferents de debò**, que és tot el sentit d'A-6.
- `coalició` → general «Acord entre dos o més partits polítics» · aquí «l'acord entre
  partits per formar el govern italià».
- La **cita de `presó` és literal**: «fins als dos anys de presó si s'actua en grup.»,
  comprovat com a subcadena del segment.

### Nota sobre `main.py`

Ha calgut registrar l'encaminador nou a `backend/app/main.py`, que és **compartit i
congelat** (§10). Són dues línies additives (`from app.routers import cataleg, explicacio`
i `aplicacio.include_router(explicacio.encaminador)`): no toquen el contracte `Lliçó` ni
cap altra ruta. **Avisat a l'usuari abans de commitejar.**

### El que segueix sense validar

- **R10 a 375 px de debò.** Igual que abans: vist per iframe, no en un mòbil.
- En desenvolupament, React dispara l'efecte dues vegades i cada clic fa **2 POST** a
  `/api/explicacio`. El backend els dedueix i només en surt **una** crida a ALIA, però
  convé tornar-ho a mirar amb `npm run build`, que tampoc s'ha executat mai.
- El comportament amb 20 peticions simultànies (el límit de l'equip) **no s'ha provat**.

## Ronda «A-7» (12/12)

Explicació de la frase. Passada de R1 a R38 **contra l'aplicació real**. Tot verd,
consola sense errors, **93 tests** (+9).

### La interacció: un botó, no el clic

Clicar la frase ja saltava (A-4, validat a R16-R19) i això no es podia tocar, així que
l'explicació de la frase va a un botó **«Explica-la»** propi de cada fila, ocult fins que
s'hi passa el ratolí o la fila rep el focus, però **sempre al DOM** perquè s'hi pugui
arribar amb el tabulador. Comprovat que R16, R17 i R18 segueixen saltant **sense obrir
cap targeta**, i que el clic a una paraula segueix donant la capçalera «Paraula» amb els
blocs d'A-6.

### El defecte que va caldre arreglar: ALIA copiava la frase

El primer bloc havia de ser la frase amb paraules més fàcils, i el model **tornava la
frase sencera, caràcter per caràcter**. Mesurat amb frases que no s'havien demanat mai:

| Frase | Mots | Abans | Ara |
|---|---|---|---|
| 0:08 | 38 | còpia literal | **simplificada**: «…bloquejar una carretera o una via de tren amb el propi cos és il·legal allà» |
| 0:18 | 17 | còpia literal | detectada → text honest, conservant els altres dos blocs |
| 0:45 | 5 | reescrita bé | reescrita bé |

**Quatre voltes de prompt no ho van resoldre**, així que la comprovació es fa al backend i
no es confia en la redacció: `SequenceMatcher` sobre la **llista de paraules** (no de
caràcters), llindar **0,85**, i mínim **8 mots** per mesurar perquè en una frase curta
canviar-ne un ja dona 0,75. La igualtat exacta mot a mot es caça sempre, sigui quina
sigui la llargada. Si la segona temptativa torna a copiar, el bloc diu la veritat —*«No
s'ha pogut simplificar aquesta frase»*— i es mantenen «què la fa difícil» i la paraula
clau, que solen ser bons igualment.

És el mateix principi que la cita d'A-5b: al model se li demana bé, però no se'l creu
sense verificar.

### Detall menor, no bloquejant

En frases de dues o tres paraules, la paraula clau i la cita poden ser el mateix mot
(«israelians» a sota d'«israelians»). Redundant, no incorrecte.

### Arreglat per l'agent revisor

El subagent va quedar-se sense quota a mitja edició i va deixar `registre` fet servir i
no definit a `services/explicacions.py`, cosa que feia que `/api/explicacio-frase`
tornés **500**. Una línia: `registre = logging.getLogger(__name__)`.

## Ronda «A-9» (12/12)

So de la paraula amb Matxa. Passada de R1 a R44, tot verd, consola neta, **102 tests**
(+9). Fet amb un subagent de **Sonnet 5.5**, perquè Opus s'havia quedat sense quota
(CLAUDE.md §11 ho preveu).

| | |
|---|---|
| Àudio normal | 0,98 s |
| Àudio lent | 1,39 s (**+42%**, igual que a la prova contra l'API) |
| El vídeo durant el so | **no es mou**: 100,52 s abans, durant i després |
| Dos controls alhora | **mai**: el segon atura el primer |
| Segona vegada la mateixa paraula | els mateixos fitxers, cap crida nova |
| Servei del fitxer | `/media/audio-paraules/*.wav`, **206** amb `content-range` |

### Un ensurt que no ho era

En una primera mesura la targeta va sortir amb els tres blocs **buits** i sense esquelet,
cosa que hauria estat una regressió de la decisió 2 del CLAUDE.md. **No ho és.** Mesurat
després amb tres paraules noves i mostreig cada 50 ms (108 mostres en total): **cap mostra
amb l'esquelet apagat i el text buit**. L'esquelet aguanta els 2,4-3,6 s que triga ALIA i
salta directament al text complet. La lectura buida va ser un artefacte del meu bucle, que
sortia al primer instant sense esquelet durant un remuntatge del component.

### Desviació a tenir present

Les URLs de l'àudio surten d'un endpoint propi, `POST /api/audio-paraula`, i **no dels
camps `audio_normal_url` i `audio_lent_url` del contracte**, que queden a `None`. Es va
fer així perquè ALIA i Matxa no s'esperin l'un a l'altre: si el so triga o falla, el text
es veu igual. **Els camps del contracte segueixen sent el lloc natural per al catàleg
precalculat**, on els dos àudios ja existiran abans d'obrir la lliçó. Qui faci el
precàlcul els ha d'omplir.

### No validat

- Que **se senti bé** de debò: només s'ha comprovat que `currentTime` avança i que la
  capçalera `RIFF` és vàlida. **Ningú no ha escoltat l'àudio.**
- El límit de 20 peticions per minut contra l'API real.

## Ronda «A-10» (12/12)

El retall de la veu original i la veu clara de Matxa, junts a la targeta de frase. Passada
de R1 a R50, **118 tests** (+16), `tsc` i `lint` nets, consola neta. Dues rondes: la
primera va tornar al subagent.

| | |
|---|---|
| Retall de `noticies` 0:23 | 6,11 s per a un segment de 5,867 s (**+0,24**) |
| Veu clara de la mateixa frase | 7,48 s |
| Extrems | segment 0 → 5,85 s per a 5,728; últim → 7,68 s per a 7,558 (el marge es retalla) |
| Primera vegada | **147 ms** el retall, **875 ms** Matxa |
| Segona vegada | **10 ms** els dos, els mateixos fitxers |
| Servei del fitxer | `/media/retalls-segments/` i `/media/audio-frases/`, **206** amb `content-range`, pel 8000 i pel proxy del 3000 |
| El vídeo mentre sona | **quiet**: 45,63 s abans, durant i després |

### El que va tornar al subagent

1. **Els dos botons no quedaven junts.** La targeta fa 390 px i l'etiqueta «ESCOLTA LA
   FRASE» més els dos botons no hi cabien: «Com sona clar» queia a la línia de sota i
   desalineat (y=369 contra y=417). Tot el sentit d'A-10 és comparar les dues veus d'un
   cop d'ull. Ara l'etiqueta té línia pròpia i els dos botons van en una fila seva, els
   dos de 172 px i la mateixa `y`; a 387 px d'ample, els dos de 149 px i sense desbordar.
2. **L'avís d'error sortia dues vegades**, idèntic, un per versió. Ara, si les dues cauen
   amb el mateix missatge, surt **un** avís i **un** botó de reintent.

### Deute previ trobat aquí, que **no** és d'A-10

En fer scroll manual al panell, el seguiment **es torna a activar sol als 4 segons** i
estira el panell cap avall (scroll 1332 → 2211); tot seguit la pastilla torna a dir «Torna
a seguir el vídeo». Resultat: et treu d'on llegies **i** es queda sense seguir. És la
constant `PAUSA_SEGUIMENT_MS = 4000` d'A-3.

**Comprovat que és previ**, no una regressió d'A-10: amb els canvis d'A-10 desats a un
stash i el codi tal com està commitejat, passa exactament igual i amb els mateixos temps
(TORNA fins a 3,2 s, SEGUEIX i estirada a 3,6–4,8 s, TORNA un altre cop a 5,2 s). Per això
A-3 torna a **`encurs`**. Si s'arregla o es deixa, ho decideix l'usuari.

### No validat

- Que **se senti bé** cap dels dos àudios: ningú no els ha escoltat. Només s'ha comprovat
  que `currentTime` avança i que el fitxer existeix i té la durada esperada.
- Frases per sobre del límit de 320 caràcters de Matxa: la més llarga del catàleg en fa
  209, així que el truncament només s'ha provat amb test unitari.

## Ronda «A-3b» (12/12)

Es treu el retorn automàtic del seguiment. Decisió de l'usuari després de trobar el deute
a la ronda d'A-10.

**Abans:** `PAUSA_SEGUIMENT_MS = 4000` tornava a activar el seguiment sol als 4 s d'un
scroll a mà, estirava el panell cap avall (scroll 1332 → 2211) i tot seguit la pastilla
tornava a dir «Torna a seguir el vídeo». Et treia d'on llegies **i** es quedava sense
seguir. Qui aprèn una llengua llegeix endarrere a propòsit.

**Ara:** el scroll a mà atura el seguiment **fins que l'usuari digui el contrari**. Es
torna a seguir només per la pastilla o clicant una frase, que ja hi eren.

| | |
|---|---|
| Després del scroll a mà | **30 mostres en 11,9 s**: la pastilla sempre «Torna a seguir el vídeo» i el scroll clavat a 1482, amb el vídeo de 124,7 s a 136,6 s creuant frases |
| Prémer la pastilla | torna a seguir, porta el panell de 1482 a 2211 i **s'hi queda** les 24 mostres |
| Seguint | 14 mostres en 12,6 s: sempre «Segueix el vídeo», scroll de 1328 a 1937 |
| Clicar una frase amb el seguiment parat | salta de 115 s a 99,5 s, torna a seguir i s'hi queda; cap targeta |

### No validat

- **L'animació del desplaçament suau.** La finestra de Chrome estava tapada per
  l'aplicació i `requestAnimationFrame` hi va escanyat: **2 fotogrames en 2 segons**. Es
  pot afirmar que el panell **arriba** al destí i que el seguiment s'hi queda; **no** es
  pot afirmar res sobre si l'animació es veu fluida. Cal mirar-ho amb la finestra al
  davant.
- Tàctil (`onTouchMove`) i mòbil de debò.
- Fer scroll amb la targeta d'explicació oberta.

## Ronda «B-11» (12/12)

Primera ronda del bloc B. Es passa **tota** la llista, R1 a R52, i s'hi afegeixen R53-R59.

**Tot verd, amb una excepció que no és una regressió:** el recorregut **R27** ja no es pot
fer tal com està escrit. Demanava forçar la fallada amb `SIMULA_FALLADA`, i aquesta variable
**ja no existeix enlloc del codi** (`grep` a `frontend/src` i `backend/app`: cap resultat).
Era una drecera de desenvolupament de la ronda A-5a que es va treure. El que R27 comprovava
—error en català amb `role="alert"` i «Torna-ho a provar» que recupera— el cobreix R32 amb
un 503 de debò. **Decidir si R27 es retira o es torna a escriure és de l'usuari, no de
l'agent revisor** (CLAUDE.md §11): mentrestant es queda a la llista, marcat aquí.

### El defecte que va tornar al subagent

El selector de fitxer pintava **«Seleccionar archivo»** i **«Ningún archivo seleccionado»**,
en castellà, perquè aquest text el posa Chrome i ni `lang="ca"` ni el CSS el toquen. Estava
**al mig del camí alternatiu** que CLAUDE.md §4 decisió 4 declara obligatori i visible, i
§8 demana tota la interfície en català. Arreglat amagant l'`input` de debò —posició
absoluta, 1×1 px, `opacity:0`, `clip-path`, **mai `display:none`**, que l'hauria tret del
tabulador— amb un `<label>` a sobre. Comprovat que **Tab hi arriba** i que **l'anell de
focus verd es veu** sobre el botó (R57).

### Com s'ha mesurat

| | |
|---|---|
| Els dos camins | **580 px i 580 px, mateix `top` 264**: estan de veritat al mateix nivell, no un amagat sota l'altre |
| A 375 px | `top` 278 i 604, `scrollWidth == clientWidth`: s'apilen sense desbordar |
| L'enviament | `POST /api/feines` vist a la pestanya de xarxa amb **404 real** del backend |
| Text del DOM contra l'API | **26/26 segments idèntics**, caràcter a caràcter (R20) |
| Seguiment aturat | **30 mostres en 13,3 s**: `scrollTop` clavat a 1193 i la pastilla sense canviar (R15) |
| Paraules buides | `la`, `de`, `una`, `el` → `codi: "paraula_buida"` en **6-10 ms**, cap crida a ALIA (R30) |
| Retall de la frase | segment 55,404-62,817 s (7,413 s) → retall de **7,65 s**: marge **+0,237 s** (R47) |
| Segona vegada | mateixa URL d'àudio, **8-12 ms**, ni ffmpeg ni Matxa (R42, R48) |
| Rang sobre l'àudio | `206` amb `content-range: bytes 0-999/244974` des de `StaticFiles` (R43) |
| Rang a través del proxy de Next | `GET /media/noticies.mp4` amb `Range` → **206**, o sigui que la reescriptura no el trenca (R3, R8) |

### Desviacions de mètode, dites tal com són

- **R27 no s'ha pogut fer** (vegeu més amunt).
- **R30 s'ha comprovat cridant `/api/explicacio` des de la consola de la pàgina**, no
  clicant la paraula. Motiu: `la` i `de` fan 15 px d'ample i el panell es mou sol mentre
  segueix el vídeo, així que el clic requeia a la fila i saltava en comptes d'obrir la
  targeta. És el mateix endpoint i el mateix navegador, però **no és el clic**.
- **R32, R38, R49 i R50 s'han fet interceptant `fetch` a la pàgina** i tornant el 503 amb
  la forma exacta que dona el backend (`detail.codi = "SENSE_SERVEI"`), no apagant el
  servei de models de debò. Es valida la cara del frontend, no el camí del backend.
- **Ningú ha escoltat cap àudio**: només se n'ha mesurat la durada, el `currentTime` del
  vídeo i la capçalera del fitxer.
- **R12** s'ha vist durant el mostreig de la reproducció (la frase resaltada no es queda
  mai buida), no aturant el vídeo a propòsit dins d'un forat de silenci.

### Un ensurt que no ho era

Tres clics seguits van semblar perduts: no obrien cap targeta i no feien cap crida. No és
un defecte. El panell **segueix el vídeo i es desplaça sol**, així que les coordenades
mesurades un instant abans ja no hi eren quan arribava el clic, i requeia a la fila —que
salta, que és el que toca. Amb el vídeo en pausa i el seguiment aturat, el clic va bé
sempre.

### No validat en aquesta ronda

- El camí del **fitxer** acaba amb «No s'ha pogut contactar amb el servidor. Comprova que
  el backend estigui engegat», que és **mentida**: el backend corria. Passa perquè FastAPI
  talla la connexió amb el 404 abans d'empassar-se els 6,6 MB del multipart i el `fetch`
  peta. És un artefacte de què l'endpoint encara no existeix; **es torna a mirar a B-12**.
- La branca d'**èxit** del formulari (caixa verda amb l'identificador de la feina): no hi
  ha endpoint, així que no s'ha vist mai.
- `npm run build` de producció: segueix sense executar-se mai.
- Mòbil de debò i tàctil: segueixen sense validar; tot el que es diu de 375 px és per iframe.

## Ronda «B-12» (12/12)

Passada sencera de **R1 a R59** més els recorreguts nous **R60–R67**. Tot verd.

### El defecte que va tornar al subagent

La primera entrega **tombava l'API sencera**. `routers/feines.py` tocava la base de dades
**en importar-se**, i com que `main.py` importa el router, un `database is locked` es
va endur el catàleg, el reproductor i les explicacions. No era una hipòtesi: hi havia la
traça al registre. Xoca de ple amb §4 decisió 3 — el catàleg precalculat **és** la xarxa de
seguretat de la demo.

Arreglat movent la neteja de feines interrompudes a **mandrosa** (primer ús, un sol cop per
procés) i traduint qualsevol `sqlite3.Error` a `ErrorMagatzem` → **503 en català**. Mateix
reflex que `ad3f7c9` amb yt-dlp: l'error es fabrica al punt d'ús, no a la importació.

Pel camí van sortir dos problemes més de la mateixa família:

- El `PRAGMA journal_mode=WAL` **no respecta el temps d'espera** de SQLite: amb una altra
  connexió oberta falla a l'instant. Era el disparador exacte de la traça.
- `timeout=30` enverinava el sondeig: amb el magatzem encallat, cada petició esperava 30 s
  i la pantalla d'espera les amuntegava. Ara l'espera és de **5 s**.

### Com ho he comprovat jo

Amb **dos servidors d'usar i llençar** (ports 8014 i 8015), mai el del 8000, i amb una
**còpia** de la base de dades, no la de debò:

- **Ruta de BD impossible:** el servidor arrenca. `/api/salut` 200, `/api/cataleg` **200 amb
  les 3 lliçons**, `/api/feines` **503** amb «Ara mateix no podem preparar vídeos nous…».
- **BD retinguda en exclusiva per un altre procés:** igual, i el catàleg contesta en
  **0,03 s**. En mode WAL un lector no es bloqueja, així que el **sondeig segueix viu** i
  només es degrada **crear** feines.

### Mesures de la ronda

- **Clic a la paraula:** targeta als **35,7 ms** amb **5 esquelets**, pausa als **58,3 ms**,
  contingut real als **2437 ms**. La decisió 2 («pausar primer, explicar després») es
  compleix amb més de dos segons de marge.
- **R20:** 26/26 segments idèntics caràcter a caràcter contra `/api/cataleg/noticies`.
- **Seguiment:** aturat mostrava la pastilla «Torna a seguir el vídeo»; en prémer-la el
  panell torna (`scrollTop` 292 → 1588 → 1687) i la frase activa queda **sempre dins**.
- **Salt:** d'un vídeo a 119,95 s a la frase 3 (18,473 s), **seguint reproduint** i sense
  obrir cap targeta.
- **B-12:** `/espera/1d385ee82775`, vídeo de **164,42 s**, sondeig a **2005 ms**, `206` amb
  `content-range: bytes 500000-600000/40309701`.

### Matisos que convé no confondre amb regressions

- **R33** diu «cap “Explica-la” visible sense passar-hi per sobre». Amb el vídeo **en marxa**
  n'hi ha **un** de visible: el de la **frase activa**, que és la intenció. La mesura de «0 de
  26» de rondes anteriors es va fer amb el vídeo **sense començar**. No és una regressió.
- La pantalla d'espera encara **no construeix la lliçó** (`id_llico` queda a `null`): els
  vídeos baixats **no surten al catàleg**. És correcte per a B-12; això és B-14 i B-16.

### Què no he validat

- **R27** segueix sense poder-se fer: demanava forçar la fallada amb `SIMULA_FALLADA`, que
  **ja no existeix** enlloc. El que comprovava el cobreix R32 amb un 503 real. **Retirar-la o
  reescriure-la és decisió de l'usuari.**
- **La caixa d'error del formulari amb un 503** del magatzem: no l'he sabuda provocar sense
  trencar la base de dades bona. Pel codi va per la mateixa branca que qualsevol error que no
  sigui 404/405, ja validada a B-11, però **no l'he vista amb els meus ulls**.
- El registre de la consola **només cobreix el recorregut de B-12**: l'eina comença a
  registrar quan se la crida, i la vaig posar en marxa just abans d'aquell tram. Als trams
  anteriors no hi va haver cap error visible, però **no en tinc registre**.

## Ronda «redisseny» (12/12)

La pantalla de la lliçó passa a **una sola columna** amb la transcripció **dins del vídeo**,
i els dos plafons (transcripció i fitxa) comencen **amagats**, cadascun amb el seu botó.
S'adopta la paleta del frontend de la Paula i es retiren els controls de prova.

**El que s'ha comprovat a Chrome** (R68–R73, i a sobre R12 i R14 de passada):

- Les **dues targetes són la mateixa**. Aquesta era la queixa de l'usuari: des del vídeo
  s'obtenien funcions diferents que des del plafó. Mesurat per als dos camins sobre la
  mateixa frase: `mateixText: true`, `mateixosBotons: true`, i tots dos **pausen el vídeo**.
  El que faltava no era la targeta de paraula —ja era idèntica— sinó **arribar a la frase**:
  des del vídeo no hi havia cap «Explica-la», així que A-7 i A-10 quedaven fora d'abast per
  a qui es quedés a la pantalla neta. Ara hi ha una pastilla «Explica la frase» al rètol.
- La pastilla queda **71 px per sobre de la vora inferior del vídeo**, o sia que no es posa
  mai damunt dels controls natius, i `elementFromPoint` sobre la barra segueix tornant
  `VIDEO`: **l'arrossegament no s'ha perdut** (R71).
- **Cap error a la consola** en tot el recorregut.

**El karaoke per paraula és una estimació, no una mesura.** `lib/karaoke.ts` reparteix la
durada de la frase entre les paraules en proporció a les lletres. Serveix per pintar, **no**
per retallar àudio ni per saltar. Els temps reals per paraula existeixen: són a la taula
`paraules` de `data/transcripcions.db`, que la canonada d'en Raúl ja omple. Enganxar-los
voldria dir tocar el contracte `Lliçó`, que està congelat.

**El que NO s'ha comprovat en aquesta ronda:**

- La llista **sencera** R1–R67. S'han repassat els recorreguts que el redisseny podia
  trencar (el clic a la paraula, la pastilla, el salt, els plafons, la portada) i prou:
  l'usuari va demanar el `push` mentre validava i vaig escurçar la ronda. **R16–R50 i tot
  el bloc B (R53–R67) no s'han tornat a passar.**
- Cap lliçó `nomes_audio` amb el rètol nou.
- Mòbil real.

## Ronda «so de la paraula» (12/12)

L'usuari va avisar que **la veu «Normal» sonava tallada la primera vegada** i perfecta la
segona. No es perdia àudio: el fitxer es reproduïa sencer. El que se sentia era una
**parada seca a l'atac**, i eren dues causes alhora.

**El diagnòstic, mesurat abans de tocar res** (paraula «sala», 0,755 s):

| | en fred | en calent |
|---|---|---|
| `readyState` al clic | **0** | 4 |
| `waiting` | **+3 ms** | **+2 ms** (cau de 4 a 1) |
| `playing` | **+83 ms** | **+40 ms** |

1. **En fred**, l'`<audio>` només es muntava quan arribaven les URLs, i l'usuari podia
   prémer el mateix instant: `preload="auto"` encara no havia baixat **ni un byte**.
2. **En calent**, la parada era **culpa nostra**: `element.currentTime = 0` abans de
   `play()` quan ja era 0. Aquell salt inútil **buidava el descodificador** i costava 40 ms
   de silenci a *cada* reproducció.

**Com ha quedat** (paraula «rebaixat», 0,929 s, mai demanada abans):

| | 1a (fred) | 2a | 3a | 4a |
|---|---|---|---|---|
| `readyState` al clic | **4** | 4 | 4 | 4 |
| `waiting` | **cap** | cap | cap | cap |
| `playing` | **+3 ms** | +2 ms | +3 ms | +2 ms |

Els bytes es baixen a un `blob:` en arribar la URL, el botó no s'activa fins a
`canplaythrough`, i el rebobinat s'ha mogut a `ended`, quan no sona res.

**Per mesurar-ho cal un ganxo.** L'element d'àudio **ja no és al DOM**: el crea el hook amb
`new Audio()`, així que `document.querySelector('audio')` torna `null`. Per instrumentar-lo
s'ha d'embolcallar `window.Audio` **abans** d'obrir la targeta i quedar-se els elements que
crea. Queda apuntat aquí perquè la ronda següent no ho hagi de tornar a descobrir.

**El que NO s'ha arreglat, i no és d'aquí:** des que s'obre la targeta fins que el botó
s'activa passen entre **660 ms i 1,2 s**, i gairebé tot és la crida a
`/api/audio-paraula`. La baixada del blob són 9-12 ms. Si algun dia molesta, és al backend.

**El que NO s'ha comprovat:** el tall de xarxa a mitja baixada del blob (el codi el tracta,
el recorregut no s'ha fet), una lliçó `nomes_audio`, i mòbil real.

## Ronda «B-15a» (12/12)

Un vídeo portat per l'usuari **ja arriba a ser una lliçó**. Abans la feina acabava
`enllestida` amb `id_llico: null` i el vídeo es veia mut; ara la canonada encadena fins a la
`Lliçó`, es desa a `data/llicons/<id>.json` (fora del control de versions) i la pantalla
d'espera porta sola a `/llico/<id>`.

**El recorregut sencer, a Chrome, amb una URL que no s'havia fet servir mai**
(`4FENs3jgw28`, 47,7 s): formulari → pantalla d'espera amb el pas nou → redirecció
automàtica → lliçó amb **5 segments** de text català i temps reals → clic a la paraula amb
explicació real d'ALIA i cita de la frase → so de la paraula sense talls.

**El catàleg creix sol.** La portada ja ensenya **5 targetes**: les 3 precalculades i les 2
portades per l'usuari, amb la pastilla «Portat per tu». S'obren exactament igual: el
frontend no sap d'on venen (§5).

**La xarxa de seguretat, provada a mà trencant-la** (§4, decisió 3): amb un JSON corrupte
dins de `data/llicons/`, amb una lliçó a mitges, i amb **la carpeta sencera fora**. En els
tres casos `/api/cataleg` respon **200**; sense la carpeta, amb les 3 de sempre. Això era el
que més m'importava i és el que més fàcil hauria estat trencar.

**Tornar a enganxar el mateix vídeo** —en forma curta i amb `?t=12`, que és una cadena
diferent— va **directe** a la lliçó, sense tornar a transcriure. B-16 ve regalat.

### Una regressió que vaig creure trobar, i que NO existia

Vaig escriure aquí que la pastilla **«Explica la frase» gairebé no es podia prémer** i que
se l'empassaven els controls natius del vídeo. **Era fals, i la culpa era de la meva
mesura.** Ho deixo escrit perquè la propera ronda no hi torni a caure.

Els clics que envio **no sempre arriben a la coordenada que demano**. Mesurat amb un
listener de captura que apunta `event.clientY`:

| Enviat | Arribat | Desfase |
|---|---|---|
| 652 | 665 | **+13** |
| 630 | 643 | **+13** |
| 623 | 635 | **+12** |
| 576 / 584 / 590 | 576 / 584 / 590 | **0** |

La pastilla va de `y=573` a `y=596`. Quan vaig clicar «al centre», 584, aquell dia el clic
va arribar a 596-597: **just per sota de la vora**. D'aquí el «no fa res».

**El desfase no és constant**: en una pàgina era de 13 px i en una altra de zero, i no sé
dir per què. Per això la conclusió operativa és aquesta:

> **Mai donis per bo que el clic ha caigut on l'has enviat.** Registra `event.clientY` i
> `event.target` amb un listener de captura i compara'ls amb el `getBoundingClientRect()` de
> l'element. Si el `target` no és el que esperaves, el defecte és de la mesura, no del
> producte.

Comprovat després amb aquest mètode: tres clics a **576, 584 i 590**, tots tres arriben on
s'envien, tots tres cauen sobre `BUTTON.subtitols__explica` i **tots tres obren la targeta**
de frase amb els seus quatre botons i el vídeo pausat. **La pastilla sempre va estar bé** i
torna a ser al rètol del subtítol, que és on l'usuari la vol.

El mateix error em va fer dir que l'arrossegament de la barra nativa fallava: estava
clicant a `y = baix − 36` quan la barra és a `y = baix − 16`. Amb la y bona, el salt és de
**57,3 s a 108,8 s** i el subtítol s'hi posa al dia.

Una cosa sí que és certa i es manté: **`document.elementFromPoint` no veu els controls
natius del vídeo**, perquè viuen en un shadow root tancat. Aquí no era el problema, però
segueix sent una trampa real.

**El que NO s'ha comprovat en aquesta ronda:** la pujada de fitxer de punta a punta amb la
lliçó generada, un enllaç de TikTok fins a la lliçó, una lliçó `nomes_audio`, i la llista
sencera R1–R76.

## Ronda «R-1 · el resum» (12/12)

Funcionalitat **nova**, demanada per l'usuari i **fora de la llista de `mvp.html`**: un tercer
botó, «Mostra el resum», que obre un plafó amb un resum en text de la lliçó generat per ALIA
a partir dels `segments[]` de la transcripció.

### El que s'ha mesurat de debò

- **Crida real a ALIA**, no simulada: `4,4 s` el primer resum de `noticies` (26 segments) i
  `2,7 s` el de `video2`. `codi: "ok"` les dues vegades, JSON llegible **a la primera**.
- **Cache del servei:** 2,7 s → **6,6 ms** → **8,9 ms**, amb `md5` idèntic als tres.
- **El resum se sustenta en la transcripció.** Contrastat frase a frase contra el text real:
  Itàlia (bloquejar una carretera), Eslovàquia (ràdio i TV pública), Israel (condemnes a
  palestins), Argentina (crims de la dictadura), Xile (penes a exagents) i els Estats Units
  (deportacions). **No s'hi ha trobat res inventat.**
- **Esquelet abans del text** (CLAUDE.md §4, decisió 2): `aria-busy="true"` i 3 línies
  d'esquelet mostrejades als 130, 261, 381, 511, 646 i 778 ms, amb el text encara buit.
- **Mandrós i només un cop:** amb el seguiment de xarxa engegat, tancar i tornar a obrir el
  plafó dona **zero** peticions a `/api/resum`.

### Desviació, dita tal com és

El prompt demana **3–5 frases i 3–4 punts**. A `noticies` ALIA n'ha tornat **7 frases i 6
punts** les dues vegades; a `4fens3jgw28`, 3 i 4, que sí que compleix. El topall
`MAXIM_PUNTS = 6` del servei és qui evita que la llista creixi. **No és un defecte de
funcionament** —el text és correcte i sustentat— però el prompt no mana tant com diu.

### On viu l'endpoint, i per què

`POST /api/resum` és dins de `routers/explicacio.py`, no en un router propi: enregistrar-ne
un de nou obligaria a tocar `app/main.py`, que és **COMPARTIT I CONGELAT** (CLAUDE.md §10).

### El que NO s'ha validat en aquesta ronda

- **La llista sencera R1–R82: no.** S'han passat **R1–R9, R11, R13, R16, R19–R26, R28–R34,
  R36, R37, R39, R40, R43–R46, R51, R53–R55, R57, R58, R68, R70 i R73** (43 recorreguts).
  **Queden sense passar:** R10, R12, R14, R15, R17, R18, R27, R35, R38, R41, R42, R47–R50,
  R52, R56, R59, **R60–R67**, R69, R71, R72, R74–R76 i **R77–R82** (B-15a).
- **R60–R67 (bloc B) no s'han tornat a passar a propòsit:** algú de l'equip hi està
  treballant ara mateix (B-15a i el qüestionari), amb fitxers a mig fer al mateix directori.
  Revalidar feina en vol d'un altre no és d'aquesta ronda.
- **Mòbil: no.** `resize_window` no ha tingut efecte (`innerWidth` s'ha quedat a 1600), així
  que el plafó del resum **no s'ha vist mai en ample de mòbil**.
- **Ningú ha escoltat cap àudio**: com a les rondes anteriors, només s'ha mesurat `duration`
  i `currentTime`.
- El **retall per llargada** (16 000 caràcters) i el **422** d'una lliçó sense transcripció
  no s'han provat contra dades reals: cap lliçó del catàleg s'hi acosta ni està buida.

### Dos falsos positius meus, per si tornen a sortir

1. **R70 «text diferent»:** era que la targeta encara tenia l'esquelet quan la vaig llegir.
   Amb prou espera, els dos textos són **idèntics**.
2. **R32 «el reintent no recupera»:** era un `window.fetch` parxejat que m'havia quedat
   d'una prova anterior i es menjava la petició. En una pestanya neta, **recupera**.
   *Moralitat: restaura sempre `window.fetch` abans de concloure res.*

## Segona ronda del resum (12/12)

- R83–R88 en Chrome amb `noticies` i `video2`. S'ha comprovat la càrrega amb la petició
  retinguda, la reobertura amb teclat i el canvi de plafó durant i després de la càrrega.
  Les respostes correctes han vingut d'ALIA. Els dos errors de R88 s'han simulat al navegador.
- En amplades de 320, 375, 390, 430, 768, 1280 i 1366 px, l'amplada del document ha coincidit
  amb la de la finestra. El paràgraf i les idees passen de dues columnes a una quan cal.
- El servei demana una cita per idea i mostra fins a quatre idees diferents. Accepta un
  fragment coincident de vuit paraules o tota la cita si té entre tres i set paraules.
  La coincidència textual no garanteix que el model hagi interpretat bé la cita.
  El paràgraf es mostra sencer encara que no hi hagi cap punt vàlid.

## Integració del qüestionari amb el resum (12/12)

El qüestionari té prioritat. Obrir-lo amb el botó o amb el final del vídeo tanca
els plafons inferiors i la targeta d'explicació. El resum conserva la petició i el
text per a la següent obertura. El botó del qüestionari conserva la seva posició
abans del botó nou del resum.

Comprovat amb Chrome a 390 i 1366 px, amb respostes de xarxa simulades:

- Obrir el qüestionari amb el resum carregant. Respondre la primera pregunta i
  completar el resum en segon pla. Es manté el veredicte de la pregunta i el
  resum continua ocult.
- Fallar la primera, encertar la segona i respondre l'oberta amb un veredicte de
  dubte favorable. Marcador de dos encerts sobre tres, una sola avaluació.
- Repetir, tancar amb Escape i recuperar el resum sense una altra petició.
- Acabar el vídeo amb reproducció real i el resum obert. S'obre el qüestionari
  amb «Has acabat el vídeo», el resum es tanca i el vídeo queda aturat.
- En una pàgina nova, passar de la meitat del vídeo. La precàrrega no atura la
  reproducció. Acabar amb aquella petició pendent obre l'esquelet del qüestionari.
  La plantilla de tres preguntes es reutilitza en tancar i tornar a obrir.
- Un error 503 del resum no impedeix la precàrrega ni el qüestionari.

270 proves del backend i 14 del frontend superades, TypeScript i ESLint nets.
Aquestes proves d'integració comproven els fluxos amb xarxa simulada, sense
afegir crides reals als models.

## Ronda B-15b · anticipació d'explicacions (12/12)

Chrome, lliçó generada `4fens3jgw28`, amb les peticions a `/api/explicacio*`
registrades. Només s'ha simulat el primer 503 de R92.

- **R89.** Obrir la lliçó sense reproduir-la. Cap petició. Engegar-la i
  esperar la frase i «tarda». Pausar i clicar cadascuna. Les targetes han
  mostrat el text en 117 i 49 ms sense repetir cap petició. En tres segons
  de pausa no se n'ha enviat cap més.
- **R90.** En una pàgina nova, deixar avançar el vídeo. La frase que comença
  a 10,622 s ja estava disponible a 5,3 s. Saltar a 12 s i obrir la frase.
  El recompte es manté en tres peticions.
- **R91.** Després de les dues primeres peticions, saltar a 16 s i reprendre.
  La següent correspon a la frase d'aquell segment. A `noticies`, cap petició
  automàtica durant els primers 3,5 s de reproducció.
- **R92.** Fer tornar 503 a la primera precàrrega. El vídeo avança 3,18 s
  sense cap reintent automàtic. Clicar «Explica la frase» i comprovar que
  arriba el text amb un 200.

270 proves del backend i 17 del frontend superades, TypeScript i ESLint nets.
En aquesta ronda no s'ha repetit tota la llista manual anterior.

## B-13 · durada i idioma (12/12)

- R96. Pujar un MP3 de més de cinc minuts. Apareix l’avís de durada i no es transcriu.
- R97. Pujar veu en castellà i anglès. Amb Whisper real i veus sintètiques de Windows,
  WRONG_LANGUAGE després de 6/9 i 7/9 talls respectivament. Comprovar els talls pendents
  a estat.json. La primera versió acceptava el castellà pels accents que hi afegia Whisper.
- R98. Pujar 36 s de notícies en català. Els 9 talls es transcriuen un cop i s’obre la lliçó.
- R99. Enganxar 4FENs3jgw28 sense memòria cau. Dels 5 talls, primer se’n fan 2 i després 3.
  Comprovar el clic, el catàleg, la resposta 206 i la mateixa feina amb l’enllaç curt.

Ronda de Chrome amb consola i xarxa, inclosos els recorreguts previs de catàleg,
reproductor, transcripció, targetes, àudio, formularis, feines, resum, qüestionari i
anticipació. Els R89–R92 de B-15b es distingeixen dels de C-17 pel títol de la ronda.
S’han usat bases temporals, un silenci simulat, errors de xarxa induïts i una resposta
de dubte simulada per al qüestionari. R27 es comprova amb 503 i R8/R19 amb el control
actual. El so es comprova per reproducció i durada. No se n’ha jutjat la qualitat auditiva.
286 proves del backend superades.

## B-14 · cua i transcripció en curs (12/12)

- R100. Amb dues pestanyes, pujar 36 s de notícies i després un MP3 massa llarg.
  El segon mostra «A la cua» fins que el primer acaba i després rep l’avís de durada.
- R101. Amb la base anterior de proves, comprovar que es conserven els identificadors.
  Observar la transcripció de Whisper amb els temps en ordre. En una ronda es van
  veure 1, 2, 4, 5, 6 i 8 de 9 fragments abans d’obrir la lliçó. Recarregar durant
  la transcripció conserva les frases. A 375 px hi ha 16 px de marge als costats.
- R102. Enganxar un enllaç nou. Mirar les fases de descàrrega, escolta, unió i
  preparació. Les dues darreres van acabar entre sondejos. S’ha comprovat la llista
  final de quatre fases a l’API i s’han reproduït les transicions a Chrome amb
  respostes simulades per veure cada indicador actiu sense alentir el producte.
- R103. Retardar una consulta 3 s i tornar un 503 simulat. Només una consulta en
  curs, recuperació i redirecció. Amb 404 no es torna a consultar. En reproduir
  els fragments enregistrats, la llista avança fins al final sense moure la pàgina.
- R104. En una API temporal amb el treballador retingut, admetre 8 feines, repetir-ne
  una i enviar-ne una de nova. La repetida conserva l’identificador, la nova rep
  un 429 amb avís en català i el catàleg continua responent amb 200.

Ronda anterior repetida a Chrome amb consola i xarxa, inclosos R96–R99 i B-15b.
Les avaries de xarxa, el silenci i el dubte del qüestionari es van simular com a B-13.
La precàrrega va demanar la segona frase abans que sonés, però en una prova la
resposta va arribar a 13,4 s per a una frase que començava a 10,6 s.
291 proves del backend i 17 del frontend superades. TypeScript i ESLint nets.

## Integració amb main · sessió i perfil (12/12)

Validació a Chrome amb comptes i SQLite temporals després del rebase sobre a45581e.
Recorreguts del catàleg, reproducció i salt amb Range 206, transcripció, pausa en clicar,
targetes, àudio normal/lent i de frase, errors i reintents, resum, qüestionari i precàrrega.
Comprovats URL real, fitxers, límit de durada, rebuig de castellà i anglès, cua amb dues
pestanyes, transcripció parcial amb recàrrega i pantalla a 375 px. Sense excepcions de pàgina.

- R105. Registrar-se, consultar una paraula, comprovar +2 XP i la col·lecció. Avançar
  fins a 36 s, recarregar i continuar des del punt guardat. El perfil mostra la lliçó,
  el títol de la paraula i el temps correcte. Abans de corregir estadistiques, comptava
  el progrés però ometia les lliçons JSON perquè consultava un catàleg parcial.
- R106. Respondre el qüestionari amb 2/3 encerts. El resultat desa +20 XP i +20 espurnes.
  Repetir, tancar i arribar al final del vídeo. Apareix «Has acabat el vídeo».
- R107. Obrir perfil, botiga i crèdits; comprovar amplada mòbil. Sortir i intentar entrar
  a una lliçó. Es torna al formulari d’accés amb la ruta de retorn.

El 503, el tall de xarxa, el dubte favorable i la plantilla del qüestionari es van
simular per repetir les branques de recuperació. Whisper, explicacions, resum i àudio
es van provar contra els serveis reals. L’àudio s’ha comprovat per reproducció i durada,
sense valorar-ne la qualitat auditiva ni provar un dispositiu mòbil físic.
337 proves del backend i 17 del frontend passen; TypeScript i ESLint nets.
Corregit també l’aïllament de test_cataleg, que llegia les lliçons locals reals.

## Canvis demanats · validació dels punts 1–4 (12/12)

- R108. «Tornar a l’inici» porta al catàleg, també a 375 px.
- R109. Filtrar per temàtica, cercar NOTICIES sense accent, combinar, comprovar
  buit i recuperar totes les lliçons. Sense desbordament mòbil.
- R110. Reproduir el final d’un vídeo curt sense veure la resta no obre el qüestionari.
  Reproduir tots els trams l’obre; després es pot tancar i tornar a obrir.
  Provat amb vídeo real retallat de 8 s, accelerat a 4x, i compte temporal.
- R111. Generar transcripció de curt8, guardar en SQLite, apartar el JSON temporal,
  reiniciar API amb ASR bloquejat i obrir la lliçó amb HTTP 200 i vídeo 206.
- R112. Generar preguntes reals d’ALIA, reiniciar amb ALIA bloquejat i comparar
  resposta idèntica recuperada de SQLite. No es barregen respostes ni punts d’usuaris.

Importades a la BD local les 26 frases de noticies i 3 de video2 amb còpia prèvia;
conservades les files de les dues generades perquè les URL ja existien.
Les 20 transcripcions del seed ja existien. Els 18 MP4 que falten a data/videos no
s’han descarregat. No s’han inventat temps de paraula ni contingut.
359 proves del backend i 22 del frontend passen; TypeScript i ESLint nets.
Els punts 5–7 encara no s’han començat en aquesta validació.

## Canvis demanats · validació final dels punts 1–8 (12/12)

- R113. Repetir inici, filtre i visionat complet amb un compte temporal. Saltar al
  final no obre el qüestionari. Reproduir el vídeo sencer l’obre.
- R114. Respondre tres preguntes tancades i comprovar marcador 3/3, sense camp
  obert ni petició d’avaluació de text. La plantilla de recuperació també en té tres.
- R115. Activar traducció, triar castellà i anglès i saltar entre segments. El text
  traduït canvia sota el subtítol català dins del vídeo. Desactivar-la l’amaga.
  Es comprova el clic a una paraula i la pausa amb traducció activa.
- R116. Vista de 375 px amb text llarg. Els dos subtítols queden dins del vídeo,
  mantenen text llegible, indiquen quan es poden desplaçar i deixen visible
  «Explica la frase». Controls natius accessibles. El selector recorda l’idioma.
- R117. En completar el vídeo, la targeta del catàleg mostra «Completat» amb text
  rgb(20,83,45) i fons rgb(220,252,231). La fitxa ja no apareix.

Les traduccions es van comprovar amb SalamandraTA real. El qüestionari real va
utilitzar la plantilla de tres opcions quan el model no va donar un format vàlid.
Les comprovacions es van fer amb Chrome i bases temporals, sense mòbil físic.
377 proves del backend i 25 del frontend superades, TypeScript i ESLint nets.

## Encara no validat

- `npm run build` de producció: mai executat. Només `tsc --noEmit` i `eslint`, tots dos nets.
- **Mòbil en un dispositiu real: no validat.** La vista de 370 px s'ha vist per iframe (vegeu la ronda A-5a), però no en un mòbil de debò ni amb tàctil.
- Arrossegar la barra de desplaçament del panell amb el ratolí: no dispara `wheel`, només l'event `scroll`. No provat.
- `onTouchMove` en un dispositiu tàctil real: no provat.
- Una lliçó `nomes_audio`, i una lliçó amb centenars de segments: no provades.
- Estat d'error del catàleg amb el backend caigut: el codi hi és, el recorregut no s'ha fet.
- `onError` del `<video>`: el codi hi és, el recorregut no s'ha fet.

## Reduir aquesta llista

Si es fa llarga i cal escurçar-la, **és decisió de l'usuari, no de l'agent revisor**
(CLAUDE.md §11). No es deixa de provar res sense preguntar-ho abans.
