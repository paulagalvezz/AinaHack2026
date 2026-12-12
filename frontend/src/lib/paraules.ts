/**
 * Trossejar la frase en paraules clicables (A-5).
 *
 * Regla que no es pot trencar: **unint el `text` de totes les peces, en ordre, es
 * recupera la frase original caràcter per caràcter**. El text ve de Whisper i porta
 * accents, apòstrofs, cometes, punts volats (`cancel·lar`) i guionets; res d'això es
 * pot perdre ni normalitzar pel camí.
 */

/** Una peça del text d'una frase: o bé és una paraula clicable, o bé és text pla. */
export interface PecaFrase {
  /** Text literal, tal com surt a la transcripció. */
  text: string;
  /** Terme que s'enviarà a demanar, sense el prefix elidit. `null` = no clicable. */
  paraula: string | null;
}

/** Dades que viatgen des del clic a una paraula fins a la targeta. */
export interface ParaulaClicada {
  /** El terme net, sense `l'` ni puntuació. */
  paraula: string;
  /** La frase sencera del segment: l'explicació s'hi ha de sustentar (CLAUDE.md §7). */
  frase: string;
  /** Identifica **aquesta** aparició, no totes les del mateix mot. */
  clau: string;
}

/** B-15b. El mateix terme que envia el clic, inclosos els apòstrofs. */
export function preparaSegment(segment: { inici: number; fi: number; text: string }) {
  const mots = trossejaFrase(segment.text)
    .map((peca) => peca.paraula)
    .filter((mot): mot is string => !!mot && mot.length <= 80);
  return { ...segment, mots: [...new Set(mots)].sort((a, b) => b.length - a.length) };
}

/** Primer la frase i el mot més llarg de cada tram. Després repartim les
 * oportunitats entre els trams perquè una frase llarga no acapari tot el minut. */
export function* candidatsExplicacio(
  segments: ReturnType<typeof preparaSegment>[],
  temps: number,
) {
  const finestra = segments.filter(
    (s) => s.fi > temps && s.inici <= temps + 60 && s.text.trim() && s.text.length <= 2000,
  );
  for (const { text: frase, mots } of finestra) {
    yield { frase };
    if (mots.length) yield { frase, mot: mots[0] };
  }
  for (let i = 1; finestra.some((s) => s.mots.length > i); i++) {
    for (const { text: frase, mots } of finestra) {
      if (mots[i]) yield { frase, mot: mots[i] };
    }
  }
}

/**
 * Caràcters que poden formar part d'un mot: lletres, xifres, marques de combinació,
 * el punt volat de `cancel·lar`, el guionet de `anar-hi` i els dos apòstrofs.
 */
const RUNA_MOT = "[\\p{L}\\p{N}\\p{M}'’·-]+";

/** Caràcters que, a la vora d'un mot, són puntuació i no part del mot. */
const VORA = /['’·-]/;

const TE_LLETRA = /\p{L}/u;

/**
 * Longitud mínima de la cua perquè l'apòstrof es consideri un prefix elidit.
 *
 * `l'any` → «any», però `dóna-me'n` i `se'n` no s'han de partir: el que queda darrere
 * l'apòstrof és un pronom feble d'una lletra, no una paraula que es pugui explicar.
 */
const MINIM_CUA_APOSTROF = 2;

export function trossejaFrase(text: string): PecaFrase[] {
  const peces: PecaFrase[] = [];

  const afegeix = (tros: string, paraula: string | null) => {
    if (!tros) return;
    const ultima = peces[peces.length - 1];
    // Fusionem text pla consecutiu per no omplir el DOM de <span> buits de sentit.
    if (ultima && ultima.paraula === null && paraula === null) ultima.text += tros;
    else peces.push({ text: tros, paraula });
  };

  const runa = new RegExp(RUNA_MOT, "gu");
  let darrer = 0;
  let troballa: RegExpExecArray | null;

  while ((troballa = runa.exec(text)) !== null) {
    afegeix(text.slice(darrer, troballa.index), null);
    darrer = troballa.index + troballa[0].length;
    afegeixMot(troballa[0], afegeix);
  }
  afegeix(text.slice(darrer), null);

  return peces;
}

function afegeixMot(brut: string, afegeix: (tros: string, paraula: string | null) => void) {
  // Xifres soles o guionets solts: no hi ha res a explicar.
  if (!TE_LLETRA.test(brut)) {
    afegeix(brut, null);
    return;
  }

  let inici = 0;
  let fi = brut.length;
  while (inici < fi && VORA.test(brut[inici])) inici += 1;
  while (fi > inici && VORA.test(brut[fi - 1])) fi -= 1;

  const nucli = brut.slice(inici, fi);
  afegeix(brut.slice(0, inici), null);

  const tall = Math.max(nucli.lastIndexOf("'"), nucli.lastIndexOf("’"));
  const cua = tall >= 0 ? nucli.slice(tall + 1) : "";

  if (cua.length >= MINIM_CUA_APOSTROF && TE_LLETRA.test(cua)) {
    afegeix(nucli.slice(0, tall + 1), null);
    afegeix(cua, cua);
  } else {
    afegeix(nucli, nucli);
  }

  afegeix(brut.slice(fi), null);
}
