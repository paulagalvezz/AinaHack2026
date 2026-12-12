import { desaProgres, ErrorApi, estatDesDelBackend, type EstatLlico } from "./api";
import { ambReintent, avisa, avisaFallada, canviaSessio, estatSessio, refrescaResum } from "./sessioEstat";

const CLAU = "progres";

type ProgresConvidat = Record<string, { segon: number; completat: boolean }>;

function llegeix(): ProgresConvidat {
  try {
    const cru = localStorage.getItem(CLAU);
    const dades: unknown = cru ? JSON.parse(cru) : {};
    return dades && typeof dades === "object" ? (dades as ProgresConvidat) : {};
  } catch {
    return {};
  }
}

function escriu(dades: ProgresConvidat): void {
  try {
    if (Object.keys(dades).length === 0) localStorage.removeItem(CLAU);
    else localStorage.setItem(CLAU, JSON.stringify(dades));
  } catch {
    /* sense localStorage (mode privat, quota): el progrés de convidat no es desa */
  }
}

export function estatLlico(id: string): EstatLlico {
  const { usuari, resum } = estatSessio();
  if (usuari) return estatDesDelBackend(resum?.videos[id]?.estat);
  const entrada = llegeix()[id];
  if (!entrada) return "sense-comencar";
  if (entrada.completat) return "completat";
  return entrada.segon > 0 ? "comencat" : "sense-comencar";
}

export function segonGuardat(id: string): number {
  const { usuari, resum } = estatSessio();
  if (usuari) return resum?.videos[id]?.segon ?? 0;
  return llegeix()[id]?.segon ?? 0;
}

async function envia(id: string, segon: number, completat: boolean): Promise<void> {
  const valid = Number.isFinite(segon) && segon > 0 ? segon : 0;
  const { segon: desat, completat: final, punts } = await ambReintent(() => desaProgres(id, valid, completat));
  const { resum } = estatSessio();
  if (resum) {
    canviaSessio({
      resum: {
        ...resum,
        videos: { ...resum.videos, [id]: { estat: final ? "completat" : "començat", segon: desat } },
      },
    });
  }
  if (punts.xp || punts.espurnes) {
    avisa(`+${punts.xp} XP · +${punts.espurnes} ✨`);
    await refrescaResum();
  }
}

function desaConvidat(id: string, segon: number, completat: boolean): void {
  const dades = llegeix();
  const abans = dades[id];
  dades[id] = { segon, completat: completat || Boolean(abans?.completat) };
  escriu(dades);
}

export function desaSegon(id: string, segon: number): void {
  if (estatSessio().usuari) void envia(id, segon, false).catch(avisaFallada);
  else desaConvidat(id, segon, false);
}

export function marcaCompletat(id: string, segon = 0): void {
  if (estatSessio().usuari) void envia(id, segon, true).catch(avisaFallada);
  else desaConvidat(id, segon, true);
}

export async function pujaProgresConvidat(): Promise<void> {
  const pendents = llegeix();
  await Promise.all(
    Object.entries(pendents).map(async ([id, { segon, completat }]) => {
      try {
        await desaProgres(id, segon, completat);
      } catch (error) {
        if (!(error instanceof ErrorApi && error.codi === 404)) return;
      }
      const ara = llegeix();
      delete ara[id];
      escriu(ara);
    }),
  );
}
