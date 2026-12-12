# video/ — eines de generació de vídeo

**Separat del frontend a propòsit.** Aquí hi ha Remotion i HyperFrames, que no són
dependències de l'aplicació: si anessin a `frontend/package.json` embrutarien les
dependències de l'app Next, que ja funciona. Si algun dia cal incrustar el reproductor de
Remotion dins de l'app, llavors —i només llavors— s'hi afegeix `@remotion/player`.

| Paquet | Versió | Per a què serveix |
|---|---|---|
| `remotion`, `@remotion/cli` | 4.0.549 | Escriure un vídeo amb React i renderitzar-lo a MP4 |
| `@remotion/player` | 4.0.549 | Incrustar una composició de Remotion en una pàgina |
| `@remotion/captions` | 4.0.549 | Model de subtítols: `{text, startMs, endMs}` |
| `@remotion/install-whisper-cpp` | 4.0.549 | Executa Whisper.cpp **en local** i dona **temps per paraula** |
| `hyperframes` | 0.10.36 | El mateix que Remotion, però escrivint HTML + GSAP. De HeyGen |

## Per a què **no** serveix això

Ni Remotion ni HyperFrames extreuen temps d'un vídeo que ja existeix: són eines de
sortida (codi → MP4). La canonada del projecte fa el camí contrari i segueix sent
**ffmpeg + Whisper d'Aina** (CLAUDE.md §4, decisió 1).

## L'única peça que sí toca la canonada

`@remotion/install-whisper-cpp` amb `tokenLevelTimestamps: true` (bandera `--dtw` de
Whisper.cpp ≥ 1.5.5) retorna temps **per paraula**, que és més precís que el tall per
silencis. Però:

- **No és Whisper d'Aina.** «Paper dels components Aina» és un criteri puntuable del
  jurat (CLAUDE.md §13). Substituir `whisper-large-v3-ca` per un Whisper.cpp genèric
  es veuria, i el model d'Aina està afinat per al català.
- Cal compilar Whisper.cpp i **descarregar un model d'1,5 a 3 GB**.

Per això **el model no s'ha descarregat**: hi ha el paquet, no la instal·lació.
Decisió pendent de l'usuari. Si algun dia es fa, que sigui com a **xarxa de seguretat**
—Aina per al text, Whisper.cpp només per alinear temps— i no com a via principal.

## Llicència — llegiu això abans de créixer

Remotion **no és MIT**. És gratuït per a particulars i equips de **fins a 3 persones**.
L'equip en som exactament 3: hi entrem, però **just al límit**. Si s'hi suma algú, calen
llicències d'empresa. HyperFrames és Apache-2.0.
