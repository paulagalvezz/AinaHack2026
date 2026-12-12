export interface IdiomaTraduccio {
  codi: string;
  nom: string;
}

export interface Traduccio {
  idioma: string;
  segments: { inici: number; fi: number; text: string }[];
  codi: "ok";
}

async function demana(ruta: string, cos?: Record<string, string>): Promise<unknown> {
  let resposta: Response;
  try {
    resposta = await fetch(ruta, cos ? {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(cos),
    } : { headers: { Accept: "application/json" } });
  } catch {
    throw new Error("No s'ha pogut contactar amb el servidor. Torna-ho a provar.");
  }
  const dades = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    throw new Error(typeof dades?.detail?.missatge === "string"
      ? dades.detail.missatge : "No s'ha pogut carregar la traducció. Torna-ho a provar.");
  }
  return dades;
}

export async function obteIdiomes(): Promise<IdiomaTraduccio[]> {
  const dades = await demana("/api/traduccio/idiomes");
  if (!Array.isArray(dades) || !dades.length || !dades.every((idioma) =>
    typeof idioma?.codi === "string" && idioma.codi && typeof idioma?.nom === "string" && idioma.nom)) {
    throw new Error("No s'ha pogut llegir la llista d'idiomes.");
  }
  return dades;
}

export async function obteTraduccio(idLlico: string, idioma: string): Promise<Traduccio> {
  const dades = await demana("/api/traduccio", { id_llico: idLlico, idioma }) as Partial<Traduccio> | null;
  if (dades?.codi !== "ok" || dades.idioma !== idioma || !Array.isArray(dades.segments) ||
      !dades.segments.length || !dades.segments.every((segment) =>
        Number.isFinite(segment?.inici) && Number.isFinite(segment?.fi) &&
        segment.fi >= segment.inici && typeof segment.text === "string" && segment.text.trim())) {
    throw new Error("No s'ha pogut llegir la traducció del servidor.");
  }
  return dades as Traduccio;
}

let ordenats: Promise<IdiomaTraduccio[]> | null = null;

export function obteIdiomesOrdenats(): Promise<IdiomaTraduccio[]> {
  ordenats ??= obteIdiomes()
    .then((idiomes) => [...idiomes].sort((a, b) => a.nom.localeCompare(b.nom, "ca")))
    .catch((error: unknown) => {
      ordenats = null;
      throw error;
    });
  return ordenats;
}

export async function tradueixText(text: string, idioma: string): Promise<{ traduccio: string; idioma: string }> {
  const dades = await demana("/api/traduccio/text", { text, idioma }) as { traduccio?: unknown; idioma?: unknown } | null;
  if (typeof dades?.traduccio !== "string" || dades.idioma !== idioma) {
    throw new Error("No s'ha pogut llegir la traducció del servidor.");
  }
  return { traduccio: dades.traduccio, idioma };
}
