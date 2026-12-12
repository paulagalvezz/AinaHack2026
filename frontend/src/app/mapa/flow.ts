export const routes = {
  lesson: "Lección interactiva",
  upload: "Vídeo propio",
  scripts: "Scripts Python",
};
export type Route = keyof typeof routes;

export const models = {
  whisper: { name: "Whisper", id: "whisper-large-v3-ca", color: "#48d9ff" },
  alia: { name: "ALIA 40B", id: "alia-40b", color: "#bd98ff" },
  matxa: { name: "Matxa", id: "matxa-tts-ca", color: "#ffb461" },
  salamandra: { name: "SalamandraTA", id: "salamandra-ta-7b", color: "#ff88b9" },
};
export type Model = keyof typeof models;
export type Icon = Model | "video" | "audio" | "lesson" | "result" | "db";
export type Step = {
  title: string;
  subtitle: string;
  icon: Icon;
  description: string;
  source: string;
  model?: Model;
  calls: number;
  formula?: string;
};

// Snapshot of media/_treball/<id>/estat.json before filtering and fusion.
// The final catalog/*.json segments are not the number of Whisper requests.
export const lessons = [
  { title: "Notícies en català", chunks: 39, segments: 26 },
  { title: "Video 2 (provisional)", chunks: 5, segments: 3 },
];

export const defaults = {
  lesson: 0, words: 1, phrases: 1, filtered: 0, cached: false, prepared: false,
  windows: 5, segments: 12, definitions: 1, quiz: true, extras: false, stored: false,
};
export type Settings = typeof defaults;

export function units(n: number, singular: string) {
  return `${n} ${singular}${n === 1 ? "" : "s"}`;
}

function local(icon: Icon, title: string, subtitle: string, description: string, source: string): Step {
  return { icon, title, subtitle, description, source, calls: 0 };
}

function inference(model: Model, subtitle: string, calls: number, formula: string, description: string, source: string): Step {
  return { icon: model, model, title: models[model].name, subtitle, description, source, calls, formula };
}

// Each inner array represents work that can run concurrently.
export function buildFlow(route: Route, config: Settings): Step[][] {
  if (route === "scripts") return scripts(config);
  if (route === "upload") return [
    [local("video", "Entrada", "URL o archivo", "El formulario envía el vídeo a FastAPI. Un enlace y un archivo local entran por la misma ruta de trabajos.", "app/routers/feines.py")],
    [local("db", "Cola", "SQLite", "La huella del enlace o archivo permite recuperar un trabajo existente. SQLite guarda su progreso.", "app/services/feines.py")],
    [local("audio", "Preparación", "FFmpeg", "El servidor descarga o recibe el archivo, valida la duración y la pista de audio y adapta el formato cuando hace falta.", "app/services/normalise.py")],
    [local("lesson", "Publicación", "Carpeta media", "El servidor guarda el archivo reproducible y devuelve su URL. Esta ruta termina sin crear una lección transcrita.", "app/sources/fitxer_local.py")],
    [local("result", "Reproductor", "Vídeo listo", "La página de espera consulta el estado y muestra el reproductor. Preparar un vídeo propio todavía no activa Whisper, ALIA ni Matxa.", "frontend/src/app/espera/[id]/page.tsx")],
  ];

  const { words, phrases, filtered, cached, prepared } = config;
  const { chunks, segments } = lessons[config.lesson];
  const audioWords = words + filtered;
  return [
    [local("video", "Vídeo", "Archivo local", "El script de precálculo valida el vídeo o audio, lo prepara en media/ y reúne los datos de la lección. Al abrir el catálogo este trabajo ya está hecho.", "scripts/precalcula.py")],
    [local("audio", "Audio", "Corte por silencios", `FFmpeg extrae audio mono a 16 kHz. Los silencios delimitan ${chunks} fragmentos con tiempos de inicio y fin. El proceso guarda el progreso en disco.`, "app/pipeline/talls.py")],
    [inference("whisper", "Transcripción", prepared ? 0 : chunks,
      prepared ? "Transcripción guardada" : `${chunks} fragmentos × 1 llamada`,
      "Whisper convierte cada fragmento pendiente en texto catalán. El servidor guarda cada respuesta para poder reanudar el proceso. Abrir la lección ya preparada no vuelve a transcribirla.", "app/pipeline/transcripcio.py")],
    [local("lesson", "Lección", "Texto sincronizado", `Tras filtrar y unir los textos quedan ${segments} segmentos en el catálogo. Al seleccionar una palabra o frase, la interfaz pide en paralelo la explicación y el audio.`, "app/pipeline/muntatge.py")],
    [inference("alia", "Explicación", cached ? 0 : words + phrases,
      cached ? "Explicaciones guardadas" : `${units(words, "palabra")} + ${units(phrases, "frase")}`,
      "ALIA explica cada palabra en su contexto o reformula la frase seleccionada. El servidor filtra términos como «el» y «de», reutiliza explicaciones y puede repetir una petición si la respuesta no es válida.", "app/services/explicacions.py"),
    inference("matxa", "Síntesis de voz", cached ? 0 : 2 * audioWords + phrases,
      cached ? "Audios guardados" : `${units(audioWords, "palabra")} × 2 + ${units(phrases, "frase")} × 1`,
      "Matxa lee cada palabra a velocidad normal y lenta, incluso si ALIA la filtra. Para cada frase genera una lectura clara. El audio original se recorta con FFmpeg. Los archivos se reutilizan.", "app/services/audio_paraules.py · app/services/audio_frases.py")],
    [local("result", "Ficha", "Texto y voz", "La tarjeta muestra la explicación y permite escuchar la pronunciación. Cada parte aparece en cuanto está disponible. Si no hay consultas, la lección queda lista para reproducirse.", "frontend/src/components/TargetaExplicacio.tsx")],
  ];
}

function scripts({ windows, segments, definitions, quiz, extras, stored }: Settings): Step[][] {
  return [
    [local("video", "Vídeo", "Silero VAD", "En este ejemplo independiente del reproductor, Silero detecta la voz localmente para dividir el audio en ventanas. La base de datos permite reutilizar un vídeo ya procesado.", "scripts/transcripcion.py")],
    [inference("whisper", "Transcripción", stored ? 0 : windows + 1,
      stored ? "Vídeo en SQLite" : `${units(windows, "ventana")} + 1 audio completo`,
      "Se transcriben en paralelo las ventanas de voz y el audio completo. El texto completo aporta contexto y las ventanas aportan tiempos.", "scripts/bbdd.py")],
    [local("db", "SQLite", "Texto alineado", "El script divide las ventanas en segmentos cortos y relaciona palabras, frases y tiempos. Esta división no requiere otra transcripción.", "scripts/bbdd.py")],
    [inference("salamandra", "Traducción", segments, `${units(segments, "segmento")} × 1 llamada`,
      "SalamandraTA traduce al español cada segmento corto y conserva los tiempos. El número de segmentos puede diferir del de ventanas de voz.", "scripts/translate.py")],
    [inference("alia", "Comprensión", definitions + Number(quiz) + (extras ? 3 : 0),
      `${definitions === 1 ? "1 definición" : definitions + " definiciones"} + ${Number(quiz)} test + ${extras ? 3 : 0} análisis`,
      "ALIA define palabras en contexto y puede crear un test completo en una llamada. Los tres análisis opcionales simplifican una frase, detectan vocabulario difícil y analizan su gramática.", "scripts/definition.py · questions.py · altres_funcionalitats.py")],
    [inference("salamandra", "Definiciones", definitions, definitions === 1 ? "1 definición × 1 llamada" : `${definitions} definiciones × 1 llamada`,
      "Por cada definición no vacía de ALIA se traduce la explicación al español. Si el idioma de destino fuera el catalán, esta llamada se omitiría.", "scripts/definition.py")],
    [local("result", "Resultado", "Material didáctico", "Los scripts devuelven traducciones, definiciones y las actividades elegidas. La corrección del test se calcula en Python, sin pedir otra respuesta al modelo.", "scripts/questions.py")],
  ];
}

export const count = (steps: Step[]) => steps.reduce((total, step) => total + step.calls, 0);
export const color = (step: Step) => step.model ? models[step.model].color : step.icon === "result" ? "#56e9bb" : "#b2c8e3";
export const callsLabel = (n: number) => units(n, "llamada");

export function completedCalls(flow: Step[][], time: number) {
  const stage = Math.floor(time);
  if (stage < 0) return 0;
  const previous = count(flow.slice(0, stage).flat());
  return previous + (flow[stage] ?? []).reduce(
    (n, step) => n + Math.floor(step.calls * (time - stage)), 0
  );
}

