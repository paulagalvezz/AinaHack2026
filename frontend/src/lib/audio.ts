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

export async function obteAudios(paraula: string): Promise<AudiosParaula> {
  let resposta: Response;
  try {
    resposta = await fetch("/api/audio-paraula", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ paraula }),
    });
  } catch {
    throw new ErrorAudio("No s'ha pogut contactar amb el servidor.");
  }

  if (!resposta.ok) {
    let missatge = "El so no està disponible ara mateix.";
    try {
      const detall = (await resposta.json())?.detail;
      if (detall && typeof detall === "object" && typeof detall.missatge === "string") {
        missatge = detall.missatge;
      }
    } catch {
      /* resposta sense JSON: missatge genèric */
    }
    throw new ErrorAudio(missatge);
  }

  return (await resposta.json()) as AudiosParaula;
}
