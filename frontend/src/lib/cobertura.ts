export type RangVist = [inici: number, fi: number];

const TOLERANCIA = 0.05;

/** `played` només inclou reproducció real: moure el cursor no omple els buits. */
export function fusionaCobertura(rangs: RangVist[], reproduits: TimeRanges, durada: number): RangVist[] {
  if (!Number.isFinite(durada) || durada <= 0) return [];
  const tots = [...rangs];
  for (let i = 0; i < reproduits.length; i++) tots.push([reproduits.start(i), reproduits.end(i)]);
  const ordenats = tots
    .filter(([inici, fi]) => Number.isFinite(inici) && Number.isFinite(fi) && fi > inici)
    .map(([inici, fi]): RangVist => [Math.max(0, inici), Math.min(durada, fi)])
    .filter(([inici, fi]) => fi > inici)
    .sort((a, b) => a[0] - b[0]);
  const resultat: RangVist[] = [];
  for (const [inici, fi] of ordenats) {
    const ultim = resultat.at(-1);
    if (ultim && inici <= ultim[1] + TOLERANCIA) ultim[1] = Math.max(ultim[1], fi);
    else resultat.push([inici, fi]);
  }
  return resultat;
}

export function coberturaCompleta(rangs: RangVist[], durada: number): boolean {
  return Number.isFinite(durada) && durada > 0 && rangs.length === 1 &&
    rangs[0][0] <= TOLERANCIA && rangs[0][1] >= durada - TOLERANCIA;
}

/** Persistència de pestanya, separada per usuari i lliçó; no hereta l'antic `completat`. */
export function recuperaCobertura(clau: string, durada: number): RangVist[] {
  try {
    const dades = JSON.parse(sessionStorage.getItem(`cobertura-v1:${clau}`) ?? "null");
    if (!dades || dades.durada !== durada || !Array.isArray(dades.rangs)) return [];
    return dades.rangs.filter((rang: unknown): rang is RangVist =>
      Array.isArray(rang) && rang.length === 2 && rang.every((valor) => typeof valor === "number"));
  } catch {
    return [];
  }
}

export function desaCobertura(clau: string, durada: number, rangs: RangVist[]): void {
  try {
    sessionStorage.setItem(`cobertura-v1:${clau}`, JSON.stringify({ durada, rangs }));
  } catch {
    // Sense emmagatzematge disponible, la cobertura es conserva en memòria.
  }
}
