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
  constructor(
    message: string,
    readonly codi: CodiErrorExplicacio,
  ) {
    super(message);
    this.name = "ErrorExplicacio";
  }
}

/** Què ha passat al backend. `resposta_illegible` ja porta la plantilla per defecte. */
type CodiResultat = "ok" | "paraula_buida" | "resposta_illegible";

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

async function demana(ruta: string, cos: Record<string, string>): Promise<Explicacio> {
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

  const dades = (await resposta.json()) as RespostaExplicacio;
  // `resposta_illegible` no es llença: el backend hi posa la plantilla per defecte,
  // que diu honestament que no s'ha pogut generar l'explicació (CLAUDE.md §7).
  return dades.explicacio;
}

/** A-5b: què vol dir una paraula dins de la frase on apareix. */
export function obteExplicacio(
  paraula: string,
  frase: string,
  idLlico: string,
): Promise<Explicacio> {
  return demana("/api/explicacio", { id_llico: idLlico, paraula, frase });
}

/**
 * A-7: què vol dir la frase sencera.
 *
 * Mateix contracte `Explicacio` que la paraula, però els tres blocs volen dir una
 * altra cosa i la targeta els etiqueta diferent: una frase *és* el context, així que
 * no té sentit preguntar-li «què vol dir aquí».
 */
export function obteExplicacioFrase(frase: string, idLlico: string): Promise<Explicacio> {
  return demana("/api/explicacio-frase", { id_llico: idLlico, frase });
}
