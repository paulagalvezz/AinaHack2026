/* ============================================================================
 * R-1 · El resum de la lliçó ve d'ALIA, pel backend.
 *
 * Cap crida als models surt del navegador (CLAUDE.md §7): aquí només es demana
 * `/api/resum`, que Next reescriu cap al backend.
 *
 * El tractament d'errors és el mateix de `explicacions.ts`: classe d'error pròpia
 * amb el codi, lectura del `detail` del backend i un missatge en català quan ni
 * tan sols s'hi arriba.
 * ========================================================================= */

/** Per què ha fallat. El plafó ensenya el missatge; el codi queda a l'error. */
export type CodiErrorResum =
  /** No s'ha pogut arribar ni al backend. */
  | "XARXA"
  /** El backend hi és, però el servei de models no respon. */
  | "SENSE_SERVEI"
  | "TEMPS_EXHAURIT"
  | "RESPOSTA_ILLEGIBLE"
  /** El servidor no té configurada la clau del servei de models. */
  | "SENSE_CLAU"
  /** No existeix cap lliçó amb aquell identificador (404). */
  | "SENSE_LLICO"
  /** La lliçó hi és, però encara no té transcripció (422). */
  | "SENSE_TRANSCRIPCIO"
  | "DESCONEGUT";

export class ErrorResum extends Error {
  readonly codi: CodiErrorResum;

  constructor(message: string, codi: CodiErrorResum) {
    super(message);
    this.name = "ErrorResum";
    this.codi = codi;
  }
}

export interface Resum {
  resum: string;
  punts: string[];
  codi: "ok";
}

const CODIS_CONEGUTS: readonly string[] = [
  "XARXA",
  "SENSE_SERVEI",
  "TEMPS_EXHAURIT",
  "SENSE_CLAU",
  "SENSE_LLICO",
  "SENSE_TRANSCRIPCIO",
];

function codiDe(valor: unknown): CodiErrorResum {
  return typeof valor === "string" && CODIS_CONEGUTS.includes(valor)
    ? (valor as CodiErrorResum)
    : "DESCONEGUT";
}

async function llegeixFallada(resposta: Response): Promise<ErrorResum> {
  const generic = `El servidor ha respost amb un error (${resposta.status}).`;
  try {
    const cos = await resposta.json();
    const detall = cos?.detail;
    if (detall && typeof detall === "object") {
      return new ErrorResum(
        typeof detall.missatge === "string" ? detall.missatge : generic,
        codiDe(detall.codi),
      );
    }
    if (typeof detall === "string") return new ErrorResum(detall, "DESCONEGUT");
  } catch {
    /* resposta sense JSON: ens quedem amb el text genèric */
  }
  return new ErrorResum(generic, "DESCONEGUT");
}

/** R-1: de què va la lliçó, a partir de la seva transcripció. */
export async function obteResum(idLlico: string): Promise<Resum> {
  let resposta: Response;
  try {
    resposta = await fetch("/api/resum", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ id_llico: idLlico }),
    });
  } catch {
    throw new ErrorResum(
      "No s'ha pogut contactar amb el servidor. Comprova que el backend estigui engegat.",
      "XARXA",
    );
  }

  if (!resposta.ok) throw await llegeixFallada(resposta);

  // El servidor també torna HTTP 200 quan ha exhaurit els intents amb ALIA.
  // La plantilla és un avís recuperable i no s'ha de desar com a resum.
  const cos = await resposta.json().catch(() => null);
  if (cos?.codi === "resposta_illegible" && typeof cos.resum === "string" && cos.resum.trim()) {
    throw new ErrorResum(cos.resum, "RESPOSTA_ILLEGIBLE");
  }
  if (
    cos?.codi !== "ok" ||
    typeof cos.resum !== "string" ||
    !cos.resum.trim() ||
    !Array.isArray(cos.punts) ||
    !cos.punts.every((punt: unknown) => typeof punt === "string")
  ) {
    throw new ErrorResum("No s'ha pogut llegir la resposta del servidor.", "RESPOSTA_ILLEGIBLE");
  }
  return cos;
}
