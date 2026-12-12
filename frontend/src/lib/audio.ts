/* ============================================================================
 * A-9 · El so de la paraula ve de Matxa, pel backend.
 *
 * Cap crida als models surt del navegador (CLAUDE.md §7): aquí només es demana
 * `/api/audio-paraula`, que respon amb les **URLs** de dos fitxers de `/media`
 * (normal i lent). El navegador els baixa amb el servidor de fitxers estàtics.
 *
 * Va a part de `explicacions.ts` a propòsit: si el so triga o falla, l'explicació
 * ja s'ha vist.
 * ========================================================================= */

export interface AudiosParaula {
  normal_url: string | null;
  lent_url: string | null;
}

export class ErrorAudio extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ErrorAudio";
  }
}

/** El missatge en català que ve del backend, o el que es passi per defecte. */
async function missatgeDeLError(resposta: Response, perDefecte: string): Promise<string> {
  try {
    const detall = (await resposta.json())?.detail;
    if (detall && typeof detall === "object" && typeof detall.missatge === "string") {
      return detall.missatge;
    }
  } catch {
    /* resposta sense JSON: missatge genèric */
  }
  return perDefecte;
}

async function demana(ruta: string, cos: unknown, perDefecte: string): Promise<unknown> {
  let resposta: Response;
  try {
    resposta = await fetch(ruta, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(cos),
    });
  } catch {
    throw new ErrorAudio("No s'ha pogut contactar amb el servidor.");
  }

  if (!resposta.ok) throw new ErrorAudio(await missatgeDeLError(resposta, perDefecte));
  return resposta.json();
}

export async function obteAudios(paraula: string): Promise<AudiosParaula> {
  const dades = await demana("/api/audio-paraula", { paraula }, "El so no està disponible ara mateix.");
  return dades as AudiosParaula;
}

/* ============================================================================
 * A-10 · Les dues versions de la frase: «com ho diu ell» i «com sona clar».
 *
 * Una crida per versió a propòsit: el retall del vídeo és immediat i Matxa pot
 * trigar segons. Si es demanessin juntes, la ràpida esperaria la lenta.
 * ========================================================================= */

export type VersioFrase = "original" | "clar";

export interface AudioFrase {
  url: string;
  /** Cert si Matxa no ha llegit la frase sencera perquè era desmesurada. */
  truncat: boolean;
}

export async function obteAudioFrase(
  idLlico: string,
  indexSegment: number,
  versio: VersioFrase,
): Promise<AudioFrase> {
  const dades = await demana(
    "/api/audio-frase",
    { id_llico: idLlico, index_segment: indexSegment, versio },
    versio === "original"
      ? "No s'ha pogut preparar l'àudio del vídeo."
      : "La veu clara no està disponible ara mateix.",
  );
  return dades as AudioFrase;
}
