import { desaParaula, ErrorApi, type Explicacio, type ParaulaPerDesar } from "./api";
import { avisa, estatSessio, refrescaResum } from "./sessioEstat";

const CLAU = "paraules";

type ParaulaConvidat = ParaulaPerDesar & { data: string };

function llegeix(): ParaulaConvidat[] {
  try {
    const dades: unknown = JSON.parse(localStorage.getItem(CLAU) ?? "[]");
    return Array.isArray(dades) ? (dades as ParaulaConvidat[]) : [];
  } catch {
    return [];
  }
}

function escriu(dades: ParaulaConvidat[]): void {
  try {
    if (dades.length === 0) localStorage.removeItem(CLAU);
    else localStorage.setItem(CLAU, JSON.stringify(dades));
  } catch {
    /* sense localStorage: la col·lecció de convidat no es desa */
  }
}

const mateixa = (a: ParaulaPerDesar, b: ParaulaPerDesar) =>
  a.id_llico === b.id_llico && a.paraula.toLowerCase() === b.paraula.toLowerCase();

export async function desaParaulaConsultada({
  id_llico,
  segment,
  paraula,
  explicacio,
}: {
  id_llico: string;
  segment: number;
  paraula: string;
  explicacio: Explicacio;
}): Promise<void> {
  const entrada: ParaulaPerDesar = {
    id_llico,
    segment,
    paraula,
    definicio: explicacio.que_vol_dir,
    sinonim: explicacio.sinonim_facil,
  };

  if (!estatSessio().usuari) {
    const dades = llegeix();
    if (!dades.some((desada) => mateixa(desada, entrada))) {
      escriu([...dades, { ...entrada, data: new Date().toISOString() }]);
    }
    return;
  }

  try {
    const { nova, punts } = await desaParaula(entrada);
    if (!nova) return;
    if (punts.xp) avisa(`+${punts.xp} XP`);
    await refrescaResum();
  } catch {
    /* desar la paraula no pot trencar la targeta */
  }
}

export async function pujaParaulesConvidat(): Promise<void> {
  const pendents = llegeix();
  await Promise.all(
    pendents.map(async (paraula) => {
      try {
        await desaParaula(paraula);
      } catch (error) {
        if (!(error instanceof ErrorApi && (error.codi === 404 || error.codi === 422))) return;
      }
      escriu(llegeix().filter((desada) => !mateixa(desada, paraula)));
    }),
  );
}
