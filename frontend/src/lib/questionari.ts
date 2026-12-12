import type { Pregunta } from "./api";

/* ============================================================================
 * C-17 · El qüestionari final.
 *
 * Cap crida als models surt del navegador (CLAUDE.md §7): aquí només es demana
 * `/api/questionari`, que Next reescriu cap al backend.
 *
 * Les dues preguntes d'opció múltiple arriben amb `correcta` posat i es
 * corregeixen **aquí, a l'instant, sense cap crida**. L'única que torna al
 * servidor és la de resposta oberta, que avalua CatDecide.
 * ========================================================================= */

/** `plantilla` vol dir que ALIA no ha pogut generar les 3 preguntes. */
export type CodiQuestionari = "ok" | "plantilla";

export interface Questionari {
  preguntes: Pregunta[];
  codi: CodiQuestionari;
}

export interface Avaluacio {
  bona: boolean;
  /** Si el model n'estava segur. Quan és fals i `bona` és cert, és el dubte donat a favor. */
  segur: boolean;
  missatge: string;
  /** Només quan la resposta falla: el segon del vídeo on hi ha la resposta (C-18). */
  segon_resposta: number | null;
}

export type CodiErrorQuestionari =
  /** No s'ha pogut arribar ni al backend. */
  | "XARXA"
  /** El backend hi és, però el servei de models no respon. */
  | "SENSE_SERVEI"
  /** El servidor no té configurada la clau del servei de models. */
  | "SENSE_CLAU"
  /** La lliçó no existeix o encara no té transcripció. */
  | "SENSE_LLICO"
  | "SENSE_TRANSCRIPCIO"
  | "DESCONEGUT";

export class ErrorQuestionari extends Error {
  readonly codi: CodiErrorQuestionari;

  constructor(message: string, codi: CodiErrorQuestionari) {
    super(message);
    this.codi = codi;
    this.name = "ErrorQuestionari";
  }
}

const CODIS_CONEGUTS: readonly string[] = [
  "XARXA",
  "SENSE_SERVEI",
  "SENSE_CLAU",
  "SENSE_LLICO",
  "SENSE_TRANSCRIPCIO",
];

function codiDe(valor: unknown): CodiErrorQuestionari {
  return typeof valor === "string" && CODIS_CONEGUTS.includes(valor)
    ? (valor as CodiErrorQuestionari)
    : "DESCONEGUT";
}

async function llegeixFallada(resposta: Response): Promise<ErrorQuestionari> {
  const generic = `El servidor ha respost amb un error (${resposta.status}).`;
  try {
    const cos = await resposta.json();
    const detall = cos?.detail;
    if (detall && typeof detall === "object") {
      return new ErrorQuestionari(
        typeof detall.missatge === "string" ? detall.missatge : generic,
        codiDe(detall.codi),
      );
    }
    if (typeof detall === "string") return new ErrorQuestionari(detall, "DESCONEGUT");
  } catch {
    /* resposta sense JSON: ens quedem amb el text genèric */
  }
  return new ErrorQuestionari(generic, "DESCONEGUT");
}

async function demana<T>(ruta: string, cos: Record<string, string>): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(ruta, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(cos),
    });
  } catch {
    throw new ErrorQuestionari(
      "No s'ha pogut contactar amb el servidor. Comprova que el backend estigui engegat.",
      "XARXA",
    );
  }

  if (!resposta.ok) throw await llegeixFallada(resposta);
  return (await resposta.json()) as T;
}

/**
 * Les preguntes que ja s'han demanat en aquesta pestanya.
 *
 * Hi són perquè la precàrrega (demanar-les quan el vídeo passa de la meitat) i la
 * pantalla del qüestionari comparteixin **la mateixa petició**: si no, en acabar el
 * vídeo se'n faria una altra i la precàrrega no hauria servit de res. El backend
 * també té la seva memòria cau; aquesta estalvia fins i tot el viatge.
 *
 * Una petició que falla se'n va del mapa: així «Torna-ho a provar» prova de debò.
 */
const memoria = new Map<string, Promise<Questionari>>();

/** C-17: les 3 preguntes de la lliçó. */
export function obteQuestionari(idLlico: string): Promise<Questionari> {
  const desada = memoria.get(idLlico);
  if (desada) return desada;

  const peticio = demana<Questionari>("/api/questionari", { id_llico: idLlico }).then(
    (dades) => {
      // Si la precàrrega ha preparat els tres exercicis, aprofitem-los també al final.
      if (dades.preguntes.length !== 3) memoria.delete(idLlico);
      return dades;
    },
    (error: unknown) => {
      memoria.delete(idLlico);
      throw error;
    },
  );
  memoria.set(idLlico, peticio);
  return peticio;
}

/**
 * Demana el qüestionari sense esperar-lo ni ensenyar cap error.
 *
 * La pàgina ho fa quan el vídeo passa de la meitat: generar les preguntes triga
 * (mesurat contra l'API: 8-17 s), i així en acabar ja hi són. **No pot bloquejar la
 * reproducció mai**, i per això aquí qualsevol fallada es queda en silenci: si
 * l'usuari arriba al final, el qüestionari la tornarà a demanar i llavors sí que
 * ensenyarà l'error.
 */
export function precarregaQuestionari(idLlico: string): void {
  void obteQuestionari(idLlico).catch(() => undefined);
}

/** C-17: la resposta oberta, jutjada per CatDecide al backend. */
export function avaluaResposta(
  idLlico: string,
  enunciat: string,
  resposta: string,
): Promise<Avaluacio> {
  return demana<Avaluacio>("/api/questionari/avalua", {
    id_llico: idLlico,
    enunciat,
    resposta,
  });
}
