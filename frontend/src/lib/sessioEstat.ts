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
    else avisaDesenvolupament(error);
  }
}

function avisaDesenvolupament(error: unknown): void {
  if (process.env.NODE_ENV !== "production") console.warn(error);
}

export async function ambReintent<T>(peticio: () => Promise<T>): Promise<T> {
  try {
    return await peticio();
  } catch (error) {
    if (!(error instanceof ErrorApi && (error.codi === 0 || error.codi >= 500))) throw error;
    await new Promise((resol) => setTimeout(resol, 1000));
    return peticio();
  }
}

export function avisaFallada(error: unknown): void {
  avisaDesenvolupament(error);
  if (error instanceof ErrorApi && error.codi === 401) {
    canviaSessio({ usuari: null, resum: null });
    return;
  }
  if (estat.usuari) avisa("No s'han pogut desar els punts");
}

export function avisa(text: string): void {
  canviaSessio({ avis: { text, numero: (estat.avis?.numero ?? 0) + 1 } });
}
