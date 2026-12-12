export const IDIOMA_PER_DEFECTE = "es";
export const VELOCITATS = [0.75, 1, 1.25] as const;
export const MIDES_TEXT = { petita: 0.85, normal: 1, gran: 1.25 } as const;

export type MidaText = keyof typeof MIDES_TEXT;

export interface Preferencies {
  idioma: string | null;
  velocitat: number;
  mida: MidaText;
}

const CLAUS = { idioma: "idioma", velocitat: "velocitat", mida: "mida-subtitols" } as const;
const PER_DEFECTE: Preferencies = { idioma: null, velocitat: 1, mida: "normal" };

let estat: Preferencies | null = null;
const oients = new Set<() => void>();

function llegeix(clau: string): string | null {
  try {
    return localStorage.getItem(clau);
  } catch {
    return null;
  }
}

export function triaIdioma(idiomaUsuari: string | null | undefined, desat: string | null): string {
  return idiomaUsuari || desat || IDIOMA_PER_DEFECTE;
}

export function suggereixIdioma(
  desat: string | null,
  llenguesNavegador: readonly string[],
  suportats: readonly string[],
): string {
  if (desat && suportats.includes(desat)) return desat;
  for (const llengua of llenguesNavegador) {
    const codi = llengua.toLowerCase();
    if (suportats.includes(codi)) return codi;
    const base = codi.split("-")[0];
    if (suportats.includes(base)) return base;
  }
  return IDIOMA_PER_DEFECTE;
}

export function preferencies(): Preferencies {
  if (estat) return estat;
  if (typeof window === "undefined") return PER_DEFECTE;
  const velocitat = Number(llegeix(CLAUS.velocitat));
  const mida = llegeix(CLAUS.mida);
  estat = {
    idioma: llegeix(CLAUS.idioma),
    velocitat: (VELOCITATS as readonly number[]).includes(velocitat) ? velocitat : 1,
    mida: mida && mida in MIDES_TEXT ? (mida as MidaText) : "normal",
  };
  return estat;
}

export function preferenciesServidor(): Preferencies {
  return PER_DEFECTE;
}

export function subscriuPreferencies(oient: () => void): () => void {
  oients.add(oient);
  return () => oients.delete(oient);
}

export function aplicaMidaText(mida: MidaText): void {
  document.documentElement.style.setProperty("--mida-subtitols", String(MIDES_TEXT[mida]));
}

export function desaPreferencia<K extends keyof Preferencies>(clau: K, valor: Preferencies[K]): void {
  estat = { ...preferencies(), [clau]: valor };
  try {
    localStorage.setItem(CLAUS[clau], String(valor));
  } catch {
    // Sense localStorage la preferència només dura aquesta visita.
  }
  if (clau === "mida") aplicaMidaText(valor as MidaText);
  oients.forEach((oient) => oient());
}
