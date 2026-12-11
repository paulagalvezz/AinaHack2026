# Notes sobre `backend/scripts/transcripcion.py`

Per a la Paula. Revisió feta llegint el codi de `origin/main`, **sense executar-lo encara**:
la part mesurada s'afegeix en una segona tanda. Tot el que hi ha aquí és lectura de codi, i
on no n'estic segur ho dic.

**El punt de partida:** la teva canonada és millor que la nostra en la transcripció
pròpiament dita. VAD de veritat en comptes de `silencedetect`, filtre d'al·lucinacions,
temps per paraula i tall per força de puntuació són quatre coses que nosaltres no tenim i
que tu sí. Per això la base ets tu. Les notes de sota són per acabar-la, no per refer-la.

---

## 1. Blocants — s'han d'arreglar

### 1.1 `neteja_text` destrossa els noms propis

```python
def neteja_text(text: str) -> str:
    text = _RE_PUNTS.sub("", text.strip()).rstrip()
    return text[:1].lower() + text[1:]   # ← sempre a minúscula
```

Com que les finestres comencen a mitja frase, abaixar la inicial té sentit **quan la primera
paraula és un connector**. Però aquí s'aplica sempre, i això converteix `Itàlia` en `itàlia`,
`Milei` en `milei` i `Cisjordània` en `cisjordània`.

En una aplicació per **aprendre** català, ensenyar un nom propi en minúscula és ensenyar una
falta. I després A-5 demanarà a ALIA una explicació sostinguda en aquesta frase, amb el nom
propi ja corromput.

**Com arreglar-ho:** abaixa la inicial **només si la primera paraula és a una llista tancada
de connectors**. Si no hi és, deixa-la tal com ve. Això ja ho tenim resolt a
`backend/app/pipeline/fusio.py` (`CONNECTORS_FORTS`, `CONNECTORS_FEBLES`): copia-te'n les
llistes, estan fetes i provades.

### 1.2 Els segments de `divideix_segments` perden la finestra de la qual surten

És el problema més important per a A-5, i és invisible si només mires la transcripció.

`divideix_segments` parteix una finestra de 4-12 s en trossos de ≤8 paraules, i cada tros
en surt amb `id`, `start`, `end`, `text` i `words` — **però sense cap referència a la
finestra d'origen**, i el text sencer de la finestra ja no existeix enlloc.

La regla d'A-5 és que l'explicació d'una paraula **se sustenti en la frase del vídeo i la
citi**. Si a ALIA li passem vuit paraules soltes, el context que rep és insuficient i la
cita que torna serà mutilada.

**Com arreglar-ho:** que cada segment mostrat porti la finestra d'on ve. Amb un identificador
i el text sencer n'hi ha prou:

```python
segments.append({
    "id": len(segments),
    "finestra_id": seg["id"],          # d'on surt
    "finestra_text": seg["text"],      # el context sencer, per a ALIA
    "start": ...,
    "end": ...,
    "text": ...,
    "words": words,
})
```

Així la pantalla ensenya trossos curts —que per al clic va molt bé— i ALIA rep la frase
sencera. Aquesta separació entre *el que es veu* i *el que es cita* és el millor que té el
teu disseny; només falta no perdre-la en partir.

### 1.3 La clau és compartida i no hi ha marcapasos

```python
with ThreadPoolExecutor(max_workers=max_paralel) as pool:   # max_paralel = 4
    textos = list(pool.map(una, range(len(finestres))))
```

El límit és de **60 peticions per minut i 20 alhora per equip**, i **la clau la compartim
els tres**. Quatre fils sense cap espera entre peticions poden fregar el topall ells sols;
si dos de nosaltres llancem alhora, el superem segur.

El `max_retries=6` del client absorbeix els 429, però no els evita: els provoca i després
espera. I quan s'esgoten els sis intents, **salta l'excepció i es perd la feina sencera**,
perquè `una()` només atrapa `APIConnectionError` i `APITimeoutError`, no `RateLimitError`.

**Com arreglar-ho:** una espera mínima entre inicis de petició i atrapar també el 429.
Nosaltres vam mesurar **39 peticions en 58,4 s amb 1,5 s de separació i cap 429**. Amb
quatre fils i 1,5 s de marcapasos vas a ~40 peticions/minut, que deixa marge per als altres
dos.

### 1.4 Si peta a la meitat, es perd tot

`tempfile.TemporaryDirectory()` esborra els retalls en sortir, i els textos només viuen a
memòria. Un tall de connexió al minut 9 d'un vídeo de 10 vol dir tornar a pagar totes les
peticions.

Per a un vídeo és una molèstia. Per al precàlcul dels 20 abans de la demo, és el que fa que
la nit no arribi.

**Com arreglar-ho:** desa el text de cada finestra a disc així que arribi, amb una
signatura del mitjà perquè no s'aprofiti un estat d'un vídeo diferent. Nosaltres ho tenim a
`backend/app/pipeline/estat.py` (`media/_treball/<id>/estat.json`, escriptura atòmica) i
funciona: provat matant el procés al tros 5 de 39, la segona passada en demana exactament
34. Copia-ho o fes-ho a la teva manera, però que hi sigui.

---

## 2. Millores de qualitat

### 2.1 Els temps per paraula poden ser molt millors amb el que ja tens

```python
pesos = [len(_RE_NO_LLETRA.sub("", t)) + 1 + (2 if _RE_PUNT_FINAL.search(t) else 0) for t in tokens]
```

Repartir la finestra proporcionalment a la llargada dels tokens assumeix **velocitat de
parla constant i cap pausa**. Però una finestra pot contenir pauses de fins a 1 s
(`pausa_llarga`), i llavors totes les paraules posteriors queden desplaçades.

**Tens la solució a la mà i no la fas servir:** ja has calculat `probs`, la probabilitat de
veu fotograma a fotograma. Reparteix els pesos **sobre els fotogrames amb veu** de la
finestra en comptes de sobre el temps total. Els silencis interiors deixen de comptar i les
paraules cauen on toca.

Això importa de debò: A-10 retalla l'àudio original per sentir com ho diu la persona del
vídeo, i A-5 ha de resaltar la paraula clicada. Amb l'estimació actual, en una finestra amb
una pausa al mig, el retall et pot caure sobre la paraula del costat.

I digues sempre que són **estimats**, no mesurats. Whisper no ens els dona.

### 2.2 `es_soroll` pot menjar-se frases bones

```python
SOROLL_CONTE = ["subtítols", "subtitols", ...]
return not t or "♪" in text or t in SOROLL_EXACTE or any(p in t for p in SOROLL_CONTE)
```

`SOROLL_EXACTE` compara el text sencer: perfecte. Però `SOROLL_CONTE` busca la paraula **a
dins**, i en un informatiu que parli de la llei audiovisual, una frase legítima com
*«...obliga a emetre amb subtítols en català»* desapareixeria sense deixar rastre.

**Com arreglar-ho:** exigeix que el fragment sigui curt perquè compti com a soroll, per
exemple `len(t.split()) <= 6`, o ancora el patró al principi del text. Una al·lucinació
d'Amara.org mai ve enmig d'una frase llarga.

### 2.3 `construeix_finestres` peta al final de l'àudio

```python
a, b = int((ini + min_len) / FRAME), int((ini + max_len) / FRAME)
tall = (a + int(np.argmin(probs[a:b]))) * FRAME
```

Si `a >= len(probs)` —un tram de veu que arriba fins al final del fitxer—, `probs[a:b]` surt
buit i `np.argmin` llança `ValueError`. No passa amb `noticias.mp4`, però passarà amb algun
dels 20, i passarà de matinada.

**Com arreglar-ho:** acota `b` a `len(probs)` i, si el tall queda buit, parteix pel mig.

### 2.4 Noms en català

`start`, `end`, `w`, `words`, `video_id`, i els comentaris en castellà. `CLAUDE.md` §8 i §12
demanen els noms de domini i els comentaris en català: `inici`, `fi`, `text`, `paraules`.

És cosmètic, però el nostre contracte `Lliçó` ja usa `inici`/`fi`/`text`, i si ho canvies
ara t'estalvies la meitat de l'adaptador del punt 3.

---

## 3. Encaix amb el contracte `Lliçó`

El contracte és a `backend/app/contracte.py` i és **compartit i congelat**: qualsevol canvi
ens bloqueja els tres alhora, així que no el toquis sense parlar-ho.

La teva funció torna `{video_id, titol, durada, segments[].start/end/text/words}`. El
contracte vol una `Llico` amb `segments: list[Segment]` i `Segment{inici, fi, text}`.

- **L'adaptador és petit**: renomenar claus i embolicar-ho amb les metadades. Mitja hora.
- **El problema de debò són els temps per paraula**: al contracte actual **no tenen on
  viure**, i són el que fa possible A-5 i A-10. O s'afegeix un camp a `Segment`, o es perden.

Això **no ho decideixes tu ni jo**: és un canvi de contracte i l'ha de validar l'equip.
Jo defensaré que s'hi afegeixin, perquè sense ells el clic a la paraula és endevinar.

---

## 4. El que NO has de tocar

- **Els errors de Whisper en noms propis.** `Melloni` per Meloni, `Javier Millé` per Milei,
  `Assís-Jordània` per Cisjordània, `l'AIS` per ICE. No els corregeixis a mà: seria inventar
  text que el model no ha dit, i `CLAUDE.md` §11 ho prohibeix. Queden com a limitació real.
- **La cobertura no cal que sigui del 100 %.** La teva canonada descarta els trams sense veu
  i deixa forats entre segments. Això està bé i el frontend ja ho aguanta: el resaltat manté
  l'últim segment que ha començat, així que durant la música no parpelleja ni es queda buit.
  No t'inventis segments per tapar forats.
