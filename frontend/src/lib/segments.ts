import type { Segment } from "./api";

/** Dades que viatgen des del botó «Explica-la» fins a la targeta (A-7). */
export interface FraseExplicada {
  /** La frase sencera del segment, que és alhora el terme i el seu propi context. */
  frase: string;
  /** Identifica **aquest** segment, per marcar-ne el botó mentre la targeta és oberta. */
  clau: string;
  /**
   * Posició del segment dins de la lliçó.
   *
   * A-10 la necessita: el backend en treu els temps per retallar l'àudio del vídeo, i
   * així el navegador no li pot demanar un tros arbitrari.
   */
  index: number;
}

/**
 * Índex del segment que s'ha de veure resaltat, o -1 si encara no n'hi ha cap.
 *
 * Entre dos segments hi ha forats de silenci (al vídeo de prova, de 0,14 a 0,7 s) on
 * literalment `inici <= t < fi` no es compleix per a cap segment. Si allà deixéssim el
 * resaltat a zero, parpellejaria a cada pausa de qui parla. Per això retornem **l'últim
 * segment que ja ha començat** i el mantenim fins que arrenca el següent.
 *
 * Assumeix que `segments` ve ordenat per `inici`, que és com el munta la canonada.
 */
export function indexSegmentActiu(segments: Segment[], temps: number): number {
  let actiu = -1;
  for (let i = 0; i < segments.length; i += 1) {
    if (segments[i].inici > temps) break;
    actiu = i;
  }
  return actiu;
}
