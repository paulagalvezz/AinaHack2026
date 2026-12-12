/**
 * Temps per paraula dins d'una frase — **estimació, no mesura**.
 *
 * La canonada no ens dona temps per paraula i no ens els pot donar: Whisper torna la
 * transcripció sense cap marca de temps (CLAUDE.md §4, decisió 1), i per això tallem
 * l'àudio pels silencis. D'aquell tall en surt l'inici i el fi de **cada frase**, mai
 * el de cada mot.
 *
 * Perquè el karaoke tingui on agafar-se, aquí repartim la durada de la frase entre les
 * seves paraules **en proporció al nombre de lletres** de cada una. És una aproximació:
 * dins d'una frase la parla hi va força a prop, però el número no surt de cap mesura i
 * **no s'ha de fer servir per a res que hagi de ser exacte** — el retall d'àudio d'A-10
 * i el salt al segon de la resposta d'C-20 van sempre amb els temps del segment.
 *
 * El dia que la canonada porti temps per paraula de debò, aquest fitxer no s'ha de
 * reescriure: si el segment ja els porta (camp `paraules`), es fan servir aquells i
 * l'estimació no s'arriba a executar.
 */

/**
 * El que `inicisDeParaula` necessita d'un segment.
 *
 * `Segment` de `lib/api.ts` hi encaixa tal com és; `paraules` és el camp que avui no
 * existeix al contracte i que, si algun dia hi arriba, mana sobre l'estimació.
 */
export interface SegmentPerKaraoke {
  inici: number;
  fi: number;
  paraules?: { inici: number }[];
}

/** No conten per al repartiment: puntuació, apòstrofs, guionets i espais enganxats. */
const NO_COMPTA = /[^\p{L}\p{N}]/gu;

/**
 * Segon en què s'encén cada paraula, en el mateix ordre que `paraules`.
 *
 * Torna una llista buida quan no es pot repartir res (frase sense paraules, o sense
 * durada útil perquè `fi` i `inici` coincideixen o no són finits). Qui la rep ha de
 * saber ensenyar la frase sense resaltat: el subtítol s'ha de veure igualment.
 */
export function inicisDeParaula(segment: SegmentPerKaraoke, paraules: string[]): number[] {
  if (paraules.length === 0) return [];

  // Temps de debò, si algun dia n'hi ha: no els toquem.
  const reals = segment.paraules;
  if (reals && reals.length === paraules.length) return reals.map((paraula) => paraula.inici);

  const durada = segment.fi - segment.inici;
  if (!Number.isFinite(segment.inici) || !Number.isFinite(durada) || durada <= 0) return [];

  // Mínim d'1 perquè un mot que només siguin xifres o signes no es quedi sense tros i
  // es mengi el temps del següent.
  const pesos = paraules.map((paraula) => Math.max(1, paraula.replace(NO_COMPTA, "").length));
  const total = pesos.reduce((suma, pes) => suma + pes, 0);

  const inicis: number[] = [];
  let acumulat = 0;
  for (const pes of pesos) {
    inicis.push(segment.inici + (acumulat / total) * durada);
    acumulat += pes;
  }
  return inicis;
}

/**
 * Índex de la paraula que sona ara, o -1 si la frase encara no ha arrencat.
 *
 * Mateixa regla que `indexSegmentActiu`: es manté **l'última paraula que ja ha
 * començat**. Així el resaltat no desapareix mai enmig d'una frase, que és el que
 * passaria amb una comparació `inici <= t < fi`.
 */
export function indexParaulaActiva(inicis: number[], temps: number): number {
  let actiu = -1;
  for (let i = 0; i < inicis.length; i += 1) {
    if (inicis[i] > temps) break;
    actiu = i;
  }
  return actiu;
}
