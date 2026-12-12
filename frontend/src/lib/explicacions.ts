import type { Explicacio } from "./api";

/* ============================================================================
 * A-5b · L'explicació ve d'ALIA, pel backend.
 *
 * Cap crida als models surt del navegador (CLAUDE.md §7): aquí només es demana
 * `/api/explicacio`, que Next reescriu cap al backend, i el backend parla amb
 * ALIA amb la clau que mai no arriba fins aquí.
 *
 * Aquest fitxer és l'únic punt d'enganxada: cap component sap d'on surt
 * l'explicació i cap n'ha hagut de canviar.
 * ========================================================================= */

/**
 * Per què ha fallat. La targeta mostra el mateix missatge en tots els casos, però
 * el codi queda a l'error perquè es pugui distingir «no hi ha servei» de la resta
 * sense obrir la pestanya de xarxa.
 */
export type CodiErrorExplicacio =
  /** No s'ha pogut arribar ni al backend. */
  | "XARXA"
  /** El backend hi és, però el servei de models no respon. */
  | "SENSE_SERVEI"
  /** El servidor no té configurada la clau del servei de models. */
  | "SENSE_CLAU"
  | "DESCONEGUT";

export class ErrorExplicacio extends Error {
  readonly codi: CodiErrorExplicacio;

  constructor(message: string, codi: CodiErrorExplicacio) {
    super(message);
    this.codi = codi;
    this.name = "ErrorExplicacio";
  }
}

/** Què ha passat al backend. `resposta_illegible` ja porta la plantilla per defecte. */
type CodiResultat = "ok" | "paraula_buida" | "resposta_illegible" | "frase_copiada";

interface RespostaExplicacio {
  explicacio: Explicacio;
  codi: CodiResultat;
}

const CODIS_CONEGUTS: readonly string[] = ["XARXA", "SENSE_SERVEI", "SENSE_CLAU"];

function codiDe(valor: unknown): CodiErrorExplicacio {
  return typeof valor === "string" && CODIS_CONEGUTS.includes(valor)
    ? (valor as CodiErrorExplicacio)
    : "DESCONEGUT";
}

async function llegeixFallada(resposta: Response): Promise<ErrorExplicacio> {
  const generic = `El servidor ha respost amb un error (${resposta.status}).`;
  try {
    const cos = await resposta.json();
    const detall = cos?.detail;
    if (detall && typeof detall === "object") {
      return new ErrorExplicacio(
        typeof detall.missatge === "string" ? detall.missatge : generic,
        codiDe(detall.codi),
      );
    }
    if (typeof detall === "string") return new ErrorExplicacio(detall, "DESCONEGUT");
  } catch {
    /* resposta sense JSON: ens quedem amb el text genèric */
  }
  return new ErrorExplicacio(generic, "DESCONEGUT");
}

async function demana(ruta: string, cos: Record<string, string>): Promise<RespostaExplicacio> {
  let resposta: Response;
  try {
    resposta = await fetch(ruta, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(cos),
    });
  } catch {
    throw new ErrorExplicacio(
      "No s'ha pogut contactar amb el servidor. Comprova que el backend estigui engegat.",
      "XARXA",
    );
  }

  if (!resposta.ok) throw await llegeixFallada(resposta);

  return resposta.json();
}

// La targeta i B-15b comparteixen tant la petició en curs com el resultat.
const memoria = new Map<string, Promise<Explicacio>>();
const clau = (id: string, frase: string, mot?: string) => JSON.stringify([id, frase, mot]);

function consulta(id: string, frase: string, mot?: string): Promise<Explicacio> {
  const key = clau(id, frase, mot);
  const anterior = memoria.get(key);
  if (anterior) return anterior;

  const peticio = mot === undefined
    ? demana("/api/explicacio-frase", { id_llico: id, frase })
    : demana("/api/explicacio", { id_llico: id, paraula: mot, frase });
  const resultat = peticio.then(({ explicacio, codi }) => {
    if (codi === "resposta_illegible") memoria.delete(key);
    return explicacio;
  }).catch((error) => {
    memoria.delete(key);
    throw error;
  });
  memoria.set(key, resultat);
  if (memoria.size > 512) memoria.delete(memoria.keys().next().value!);
  return resultat;
}

let ocupat = false;
let properIntent = 0;

/** Un sol treball de fons per pestanya. Un clic mai passa per aquest límit. */
export async function anticipaExplicacio(
  id: string,
  candidats: Iterable<{ frase: string; mot?: string }>,
) {
  if (ocupat || Date.now() < properIntent) return;
  for (const { frase, mot } of candidats) {
    const key = clau(id, frase, mot);
    if (memoria.has(key)) continue;
    ocupat = true;
    properIntent = Date.now() + 2500;
    try {
      await consulta(id, frase, mot);
      if (!memoria.has(key)) properIntent = Date.now() + 30000;
    } catch {
      // Si falla el servei deixem marge al qüestionari i als clics manuals.
      properIntent = Date.now() + 30000;
    } finally {
      ocupat = false;
    }
    return;
  }
}

/** A-5b: què vol dir una paraula dins de la frase on apareix. */
export function obteExplicacio(
  paraula: string,
  frase: string,
  idLlico: string,
): Promise<Explicacio> {
  return consulta(idLlico, frase, paraula);
}

/**
 * A-7: què vol dir la frase sencera.
 *
 * Mateix contracte `Explicacio` que la paraula, però els tres blocs volen dir una
 * altra cosa i la targeta els etiqueta diferent: una frase *és* el context, així que
 * no té sentit preguntar-li «què vol dir aquí».
 */
export function obteExplicacioFrase(frase: string, idLlico: string): Promise<Explicacio> {
  return consulta(idLlico, frase);
}
