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

interface OpcionsPeticio {
  method?: "GET" | "POST" | "PUT" | "PATCH";
  cos?: unknown;
}

function missatgeDelDetall(cos: unknown): string | null {
  const detall = (cos as { detail?: unknown } | null)?.detail;
  if (typeof detall === "string") return detall;
  const missatge = (detall as { missatge?: unknown } | null)?.missatge;
  return typeof missatge === "string" ? missatge : null;
}

async function demana<T>(ruta: string, { method = "GET", cos }: OpcionsPeticio = {}): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(ruta, {
      method,
      headers:
        cos === undefined
          ? { Accept: "application/json" }
          : { Accept: "application/json", "Content-Type": "application/json" },
      body: cos === undefined ? undefined : JSON.stringify(cos),
    });
  } catch {
    throw new ErrorApi("No s'ha pogut contactar amb el servidor. Comprova que el backend estigui engegat.", 0);
  }

  if (!resposta.ok) {
    let detall = `El servidor ha respost amb un error (${resposta.status}).`;
    try {
      detall = missatgeDelDetall(await resposta.json()) ?? detall;
    } catch {
      /* resposta sense JSON: ens quedem amb el text genèric */
    }
    throw new ErrorApi(detall, resposta.status);
  }

  if (resposta.status === 204) return undefined as T;
  return (await resposta.json()) as T;
}

export function obteCataleg(): Promise<ResumLlico[]> {
  return demana<ResumLlico[]>("/api/cataleg");
}

export function obteLlico(id: string): Promise<Llico> {
  return demana<Llico>(`/api/cataleg/${encodeURIComponent(id)}`);
}

export interface Usuari {
  id: number;
  nom: string;
  email: string;
  idioma: string;
}

export interface Idioma {
  codi: string;
  nom: string;
}

export interface Punts {
  xp: number;
  espurnes: number;
}

export interface Resum {
  xp: number;
  nivell: number;
  xp_seguent_nivell: number;
  espurnes: number;
  ratxa: number;
  paraules_noves: number;
  videos: Record<string, { estat: "començat" | "completat"; segon: number }>;
}

export interface ParaulaPerDesar {
  id_llico: string;
  segment: number;
  paraula: string;
  tipus?: string | null;
  traduccio?: string | null;
  definicio?: string | null;
  sinonim?: string | null;
}

export function estatDesDelBackend(estat: "començat" | "completat" | undefined): EstatLlico {
  if (estat === "completat") return "completat";
  return estat === "començat" ? "comencat" : "sense-comencar";
}

export function registra(nom: string, email: string, contrasenya: string, idioma: string): Promise<Usuari> {
  return demana<Usuari>("/api/auth/registre", { method: "POST", cos: { nom, email, contrasenya, idioma } });
}

export function actualitzaJo(canvis: { nom?: string; idioma?: string }): Promise<Usuari> {
  return demana<Usuari>("/api/auth/jo", { method: "PATCH", cos: canvis });
}

let idiomes: Promise<Idioma[]> | null = null;

export function obteIdiomes(): Promise<Idioma[]> {
  idiomes ??= demana<Idioma[]>("/api/idiomes")
    .then((llista) => [...llista].sort((a, b) => a.nom.localeCompare(b.nom, "ca")))
    .catch((error: unknown) => {
      idiomes = null;
      throw error;
    });
  return idiomes;
}

export function tradueix(text: string, idioma: string): Promise<{ traduccio: string; idioma: string }> {
  return demana("/api/traduccio", { method: "POST", cos: { text, idioma } });
}

export function entra(email: string, contrasenya: string): Promise<Usuari> {
  return demana<Usuari>("/api/auth/login", { method: "POST", cos: { email, contrasenya } });
}

export function surt(): Promise<void> {
  return demana<void>("/api/auth/logout", { method: "POST" });
}

export function obteJo(): Promise<Usuari> {
  return demana<Usuari>("/api/auth/jo");
}

export function desaProgres(
  idLlico: string,
  segon: number,
  completat: boolean,
): Promise<{ segon: number; completat: boolean; punts: Punts }> {
  return demana(`/api/progres/${encodeURIComponent(idLlico)}`, {
    method: "PUT",
    cos: { segon, completat },
  });
}

export function desaParaula(paraula: ParaulaPerDesar): Promise<{ nova: boolean; punts: Punts }> {
  return demana("/api/paraules", { method: "POST", cos: paraula });
}

export function desaResultatQuiz(
  idLlico: string,
  encerts: number,
  total: number,
): Promise<{ primer_intent: boolean; punts: Punts }> {
  return demana("/api/questionari/resultat", {
    method: "POST",
    cos: { id_llico: idLlico, encerts, total },
  });
}

export function obteResum(): Promise<Resum> {
  return demana<Resum>("/api/jo/resum");
}

export interface Estadistiques {
  paraules_noves: number;
  minuts: number;
  videos_completats: number;
  videos_comencats: number;
  quiz: { fets: number; encerts: number; total: number };
  activitat_7_dies: { data: string; xp: number }[];
}

export type Raresa = "comuna" | "poc-comuna" | "rara";

export interface ParaulaColleccio {
  paraula: string;
  id_llico: string;
  titol_llico: string | null;
  segment: number | null;
  segon: number | null;
  tipus: string | null;
  traduccio: string | null;
  definicio: string | null;
  sinonim: string | null;
  raresa: Raresa;
  data: string;
}

export interface MevaLlico {
  id: string;
  titol: string;
  tematica: string;
  durada: number;
  estat: "començat" | "completat";
  segon: number;
  actualitzat: string;
  quiz: { encerts: number; total: number } | null;
}

export interface MevesLlicons {
  meves: MevaLlico[];
  pendents: ResumLlico[];
}

export function obteEstadistiques(): Promise<Estadistiques> {
  return demana<Estadistiques>("/api/jo/estadistiques");
}

export function obteParaules(filtres: { raresa?: Raresa; id_llico?: string } = {}): Promise<ParaulaColleccio[]> {
  const cerca = new URLSearchParams();
  if (filtres.raresa) cerca.set("raresa", filtres.raresa);
  if (filtres.id_llico) cerca.set("id_llico", filtres.id_llico);
  const text = cerca.toString();
  return demana<ParaulaColleccio[]>(`/api/jo/paraules${text ? `?${text}` : ""}`);
}

export function obteMevesLlicons(): Promise<MevesLlicons> {
  return demana<MevesLlicons>("/api/jo/llicons");
}

export interface Recompensa {
  id: string;
  titol: string;
  descripcio: string;
  cost: number;
  categoria: string;
  icona: string;
  pot_bescanviar: boolean;
}

export interface Bescanvi {
  id: number;
  recompensa_id: string;
  titol: string;
  icona: string;
  cost: number;
  data: string;
}

export interface Credit {
  id: string;
  titol: string;
  autor: string | null;
  llicencia: string;
  font_url: string | null;
  origen: Origen;
}

export function obteBotiga(): Promise<{ recompenses: Recompensa[]; espurnes: number | null }> {
  return demana("/api/botiga");
}

export function bescanvia(id: string): Promise<{ missatge: string; espurnes: number }> {
  return demana(`/api/botiga/${encodeURIComponent(id)}/bescanvia`, { method: "POST" });
}

export function obteBescanvis(): Promise<Bescanvi[]> {
  return demana<Bescanvi[]>("/api/botiga/bescanvis");
}

export function obteCredits(): Promise<Credit[]> {
  return demana<Credit[]>("/api/credits");
}

/* ============================================================================
 * B-11 i B-12 · portar un vídeo propi.
 *
 * Els dos camins (enllaç i fitxer) acaben al mateix lloc: `POST /api/feines`,
 * que respon amb l'identificador de la feina. A partir d'aquí la pantalla
 * d'espera sondeja `GET /api/feines/{id}` cada dos segons.
 * ========================================================================= */

export interface RespostaFeina {
  id_feina: string;
}

/** Si l'endpoint desapareix (backend vell), el 404/405 arriba en anglès. */
const SERVEI_ABSENT =
  "Encara no podem preparar vídeos nous: el servei que els converteix en lliçons no respon. " +
  "Torna-ho a provar d'aquí una estona; mentrestant tens tot el catàleg a punt.";

async function enviaFeina(cos: BodyInit, capcaleres: HeadersInit = {}): Promise<RespostaFeina> {
  let resposta: Response;
  try {
    resposta = await fetch("/api/feines", {
      method: "POST",
      headers: { Accept: "application/json", ...capcaleres },
      body: cos,
    });
  } catch {
    throw new ErrorApi(
      "No s'ha pogut contactar amb el servidor. Comprova que el backend estigui engegat.",
      0,
    );
  }

  if (!resposta.ok) {
    const absent = resposta.status === 404 || resposta.status === 405;
    let detall = absent ? SERVEI_ABSENT : `El servidor ha respost amb un error (${resposta.status}).`;
    if (!absent) {
      try {
        const cosError = await resposta.json();
        if (typeof cosError?.detail === "string") detall = cosError.detail;
      } catch {
        /* resposta sense JSON: ens quedem amb el text genèric */
      }
    }
    throw new ErrorApi(detall, resposta.status);
  }

  return (await resposta.json()) as RespostaFeina;
}

export function enviaUrl(url: string): Promise<RespostaFeina> {
  return enviaFeina(JSON.stringify({ url }), { "Content-Type": "application/json" });
}

export function enviaFitxer(fitxer: File): Promise<RespostaFeina> {
  const dades = new FormData();
  dades.append("fitxer", fitxer);
  // Sense `Content-Type`: el navegador hi ha de posar la frontera del multipart.
  return enviaFeina(dades);
}

/**
 * Els estats que coneix el backend ara mateix. **No és una llista tancada**: se
 * n'hi poden afegir i la pantalla d'espera no es pot trencar per això, perquè el
 * text que es veu surt sempre de `pas`, que el posa el backend.
 */
export type FaseFeina =
  | "encuada"
  | "descarregant"
  | "preparant"
  | "transcrivint"
  | "enllestida"
  | "fallada";

export interface ErrorFeina {
  codi: string;
  missatge: string;
}

export interface EstatFeina {
  id_feina: string;
  /** Un dels valors de `FaseFeina`, o un de nou que hi afegeixi B-14. */
  estat: string;
  pas: string;
  origen: "enllac" | "fitxer";
  referencia: string;
  titol: string | null;
  /** Identificador del mitjà ja copiat a `media/`. */
  id_mitja: string | null;
  /** Identificador de la lliçó ja muntada; buit si no s'ha pogut fer. */
  id_llico: string | null;
  mitja_url: string | null;
  durada: number | null;
  nomes_audio: boolean | null;
  error: ErrorFeina | null;
  creada_el: string;
  actualitzada_el: string;
}

export function obteEstatFeina(idFeina: string): Promise<EstatFeina> {
  return demana<EstatFeina>(`/api/feines/${encodeURIComponent(idFeina)}`);
}
