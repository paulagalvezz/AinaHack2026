import type { Explicacio } from "./api";

/* ============================================================================
 * ⚠️  BASTIDA TEMPORAL — A-5a
 *
 * Això NO demana res a cap model. Retorna un text fals, visiblement fals, amb un
 * retard simulat, perquè A-5a pugui construir tota la interacció sense dependre
 * d'ALIA.
 *
 * **A-5b substituirà NOMÉS el cos d'`obteExplicacio` per una crida a
 * `/api/explicacio` (pel backend, mai des del navegador: CLAUDE.md §7).**
 *
 * Quan això passi, cap component ha de canviar: tot el que hi ha a sobre depèn
 * només d'aquesta funció i del tipus `Explicacio` de `lib/api.ts`. Si per
 * connectar ALIA cal tocar un component, és que alguna cosa s'ha filtrat on no
 * tocava.
 * ========================================================================= */

/** Retard simulat, perquè l'esquelet de càrrega de la targeta es vegi de debò. */
const RETARD_BASTIDA_MS = 700;

/**
 * Posa-ho a `true` per veure l'estat d'error de la targeta sense tocar res més.
 * Ha de quedar a `false` al repositori.
 */
const SIMULA_FALLADA = false;

export async function obteExplicacio(
  paraula: string,
  frase: string,
  idLlico: string,
): Promise<Explicacio> {
  await new Promise((resol) => setTimeout(resol, RETARD_BASTIDA_MS));

  if (SIMULA_FALLADA) {
    throw new Error("Bastida: fallada simulada per provar l'estat d'error.");
  }

  return {
    terme: paraula,
    que_vol_dir: `TEXT DE MENTIDA (bastida A-5a). Aquí hi anirà la definició de «${paraula}» que generi ALIA. Ara mateix ningú no ha preguntat res a cap model.`,
    que_vol_dir_aqui: `TEXT DE MENTIDA (bastida A-5a). Aquí hi anirà què vol dir «${paraula}» en aquesta frase concreta de la lliçó «${idLlico}».`,
    sinonim_facil: "TEXT DE MENTIDA (bastida A-5a)",
    cita: frase,
    // L'àudio del mot és A-9/A-10, no d'aquest apartat.
    audio_normal_url: null,
    audio_lent_url: null,
  };
}
