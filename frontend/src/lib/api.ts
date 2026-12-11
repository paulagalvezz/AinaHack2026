// Client de l'API. Els tipus reflecteixen el contracte `Lliçó` de
// backend/app/contracte.py: si allà canvia alguna cosa, aquí també.

export type Origen = "cataleg" | "youtube" | "fitxer";

export interface Segment {
  inici: number;
  fi: number;
  text: string;
}

export interface Explicacio {
  terme: string;
  que_vol_dir: string;
  que_vol_dir_aqui: string;
  sinonim_facil: string | null;
  cita: string | null;
  audio_normal_url: string | null;
  audio_lent_url: string | null;
}

export interface Opcio {
  text: string;
  correcta: boolean;
}

export interface Pregunta {
  enunciat: string;
  opcions: Opcio[];
  segon_resposta: number | null;
}

export interface Llico {
  id: string;
  titol: string;
  origen: Origen;
  font_url: string | null;
  llicencia: string;
  durada: number;
  tematica: string;
  nivell: string;
  mitja_url: string;
  nomes_audio: boolean;
  portada_url: string | null;
  segments: Segment[];
  explicacions: Explicacio[];
  preguntes: Pregunta[];
}

export interface ResumLlico {
  id: string;
  titol: string;
  durada: number;
  tematica: string;
  nivell: string;
  portada_url: string | null;
  nomes_audio: boolean;
}

/** Progrés de l'usuari. De moment sempre «sense començar»: l'estat real és del bloc D. */
export type EstatLlico = "sense-comencar" | "comencat" | "completat";

export const ETIQUETA_ESTAT: Record<EstatLlico, string> = {
  "sense-comencar": "Sense començar",
  comencat: "Començat",
  completat: "Completat",
};

export class ErrorApi extends Error {
  constructor(
    message: string,
    readonly codi: number,
  ) {
    super(message);
    this.name = "ErrorApi";
  }
}

async function demana<T>(ruta: string): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(ruta, { headers: { Accept: "application/json" } });
  } catch {
    throw new ErrorApi("No s'ha pogut contactar amb el servidor. Comprova que el backend estigui engegat.", 0);
  }

  if (!resposta.ok) {
    // FastAPI retorna {detail: "..."}; si no hi arriba, posem un text genèric en català.
    let detall = `El servidor ha respost amb un error (${resposta.status}).`;
    try {
      const cos = await resposta.json();
      if (typeof cos?.detail === "string") detall = cos.detail;
    } catch {
      /* resposta sense JSON: ens quedem amb el text genèric */
    }
    throw new ErrorApi(detall, resposta.status);
  }

  return (await resposta.json()) as T;
}

export function obteCataleg(): Promise<ResumLlico[]> {
  return demana<ResumLlico[]>("/api/cataleg");
}

export function obteLlico(id: string): Promise<Llico> {
  return demana<Llico>(`/api/cataleg/${encodeURIComponent(id)}`);
}
