"use client";

import { useState, type FormEvent } from "react";

import { enviaFitxer } from "@/lib/api";

/** Els mateixos formats que accepta la canonada (`backend/app/sources/fitxer_local.py`). */
const EXTENSIONS = [
  ".mp4",
  ".mkv",
  ".mov",
  ".webm",
  ".m4v",
  ".avi",
  ".mp3",
  ".m4a",
  ".wav",
  ".ogg",
  ".opus",
  ".flac",
];

const ACCEPT = [...EXTENSIONS, "video/*", "audio/*"].join(",");

function formataMida(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  if (mb < 1) return `${Math.max(1, Math.round(bytes / 1024))} kB`;
  return `${mb.toFixed(1).replace(".", ",")} MB`;
}

type Estat =
  | { fase: "repos" }
  | { fase: "enviant" }
  | { fase: "error"; missatge: string }
  | { fase: "enviat"; idFeina: string };

export function FormulariFitxer() {
  const [fitxer, setFitxer] = useState<File | null>(null);
  const [intentat, setIntentat] = useState(false);
  const [estat, setEstat] = useState<Estat>({ fase: "repos" });

  const enviant = estat.fase === "enviant";
  const mostraAjuda = intentat && fitxer === null;

  async function alEnviar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIntentat(true);
    if (!fitxer || enviant) return;

    setEstat({ fase: "enviant" });
    try {
      const feina = await enviaFitxer(fitxer);
      setEstat({ fase: "enviat", idFeina: feina.id_feina });
    } catch (error) {
      setEstat({
        fase: "error",
        missatge:
          error instanceof Error
            ? error.message
            : "No s'ha pogut enviar el fitxer. Torna-ho a provar.",
      });
    }
  }

  const descriptors = ["ajuda-fitxer", mostraAjuda ? "pista-fitxer" : null]
    .filter(Boolean)
    .join(" ");

  return (
    <section className="cami">
      <div className="cami__capcalera">
        <span className="cami__icona" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M12 16V4" strokeLinecap="round" />
            <path d="m7.5 8.5 4.5-4.5 4.5 4.5" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15" strokeLinecap="round" />
          </svg>
        </span>
        <div>
          <h2 className="cami__titol">Puja un fitxer</h2>
          <p className="cami__descripcio">
            Un vídeo o un àudio que ja tens al teu ordinador.
          </p>
        </div>
      </div>

      <form className="formulari" onSubmit={alEnviar} noValidate>
        <div className="formulari__grup">
          <label className="formulari__etiqueta" htmlFor="camp-fitxer">
            Fitxer de vídeo o àudio
          </label>
          {/* El control natiu escriu «Seleccionar archivo» en l'idioma del navegador i
              no hi ha manera de traduir-lo. L'amaguem —sense treure'l del tabulador, que
              segueix rebent el focus i obre el diàleg amb Enter o Espai— i el vestim amb
              l'etiqueta del costat, que sí que parla català (CLAUDE.md §8). */}
          <div className="camp-fitxer">
            <input
              id="camp-fitxer"
              name="fitxer"
              type="file"
              className="camp-fitxer__entrada"
              accept={ACCEPT}
              onChange={(e) => {
                setFitxer(e.target.files?.[0] ?? null);
                setIntentat(false);
                if (estat.fase !== "repos") setEstat({ fase: "repos" });
              }}
              disabled={enviant}
              aria-invalid={mostraAjuda || undefined}
              aria-describedby={descriptors}
            />
            <label className="camp-fitxer__boto" htmlFor="camp-fitxer">
              Tria un fitxer
            </label>
            {/* Amb fitxer triat, qui ho diu és la línia «Triat: …» de sota. */}
            {fitxer ? null : <span className="camp-fitxer__estat">Cap fitxer triat</span>}
          </div>
          <p className="formulari__pista" id="ajuda-fitxer">
            Vídeos de fins a <strong>5 minuts</strong> i 500 MB. Formats: MP4, MKV, MOV, WEBM,
            M4V, AVI, MP3, M4A, WAV, OGG, OPUS i FLAC.
          </p>
          {fitxer ? (
            <p className="formulari__triat">
              Triat: <strong>{fitxer.name}</strong> · {formataMida(fitxer.size)}
            </p>
          ) : null}
          {mostraAjuda ? (
            <p className="formulari__ajuda" id="pista-fitxer">
              Encara no has triat cap fitxer.
            </p>
          ) : null}
        </div>

        {/* Mateix truc que al camí de l'enllaç: clicar el botó apagat encén l'ajuda. */}
        <div className="formulari__accio" onPointerDown={() => setIntentat(true)}>
          <button type="submit" className="boto boto--principal" disabled={!fitxer || enviant}>
            {enviant ? "Enviant…" : "Converteix-lo en lliçó"}
          </button>
        </div>

        {estat.fase === "error" ? (
          <p className="formulari__avis" role="alert">
            {estat.missatge}
          </p>
        ) : null}

        {estat.fase === "enviat" ? (
          <p className="formulari__exit" role="status">
            Hem rebut el fitxer i ja s&apos;està preparant (feina <code>{estat.idFeina}</code>).
          </p>
        ) : null}
      </form>
    </section>
  );
}
