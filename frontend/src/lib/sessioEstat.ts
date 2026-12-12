import { ErrorApi, obteResum, type Resum, type Usuari } from "./api";

export interface EstatSessio {
  usuari: Usuari | null;
  resum: Resum | null;
  carregant: boolean;
  avis: { text: string; numero: number } | null;
}

const INICIAL: EstatSessio = { usuari: null, resum: null, carregant: true, avis: null };

let estat = INICIAL;
const oients = new Set<() => void>();

export function estatSessio(): EstatSessio {
  return estat;
}

export function estatSessioServidor(): EstatSessio {
  return INICIAL;
}

export function subscriuSessio(oient: () => void): () => void {
  oients.add(oient);
  return () => oients.delete(oient);
}

export function canviaSessio(canvis: Partial<EstatSessio>): void {
  estat = { ...estat, ...canvis };
  oients.forEach((oient) => oient());
}

export async function refrescaResum(): Promise<void> {
  try {
    canviaSessio({ resum: await obteResum() });
  } catch (error) {
    if (error instanceof ErrorApi && error.codi === 401) canviaSessio({ usuari: null, resum: null });
  }
}

export function avisa(text: string): void {
  canviaSessio({ avis: { text, numero: (estat.avis?.numero ?? 0) + 1 } });
}
