import { desaParaula, ErrorApi, type Explicacio, type ParaulaPerDesar } from "./api";
import { ambReintent, avisa, avisaFallada, estatSessio, refrescaResum } from "./sessioEstat";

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
  traduccio,
}: {
  id_llico: string;
  segment: number;
  paraula: string;
  explicacio: Explicacio;
  traduccio?: string;
}): Promise<void> {
  const entrada: ParaulaPerDesar = {
    id_llico,
    segment,
    paraula,
    traduccio: traduccio ?? null,
    definicio: explicacio.que_vol_dir,
    sinonim: explicacio.sinonim_facil,
  };

  if (!estatSessio().usuari) {
    const dades = llegeix();
    const desada = dades.find((d) => mateixa(d, entrada));
    if (!desada) escriu([...dades, { ...entrada, data: new Date().toISOString() }]);
    else if (traduccio) escriu(dades.map((d) => (d === desada ? { ...d, traduccio } : d)));
    return;
  }

  try {
    const { nova, punts } = await ambReintent(() => desaParaula(entrada));
    if (!nova) return;
    if (punts.xp) avisa(`+${punts.xp} XP`);
    await refrescaResum();
  } catch (error) {
    avisaFallada(error);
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
