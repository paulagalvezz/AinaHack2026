"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { enviaUrl } from "@/lib/api";

/**
 * Validació mínima i no agressiva: només mirem que allò sembli una adreça http(s).
 * **Cap llista de dominis**: quins llocs s'admeten ho sap el backend
 * (`backend/app/sources/downloader.py`) i ja ho diu en català.
 */
function semblaUrl(text: string): boolean {
  const net = text.trim();
  if (!/^https?:\/\//i.test(net)) return false;
  try {
    return new URL(net).hostname.length > 0;
  } catch {
    return false;
  }
}

type Estat =
  | { fase: "repos" }
  | { fase: "enviant" }
  | { fase: "error"; missatge: string }
  // B-12: enviat vol dir «ja anem cap a la pantalla d'espera». El formulari es
  // queda apagat fins que la navegacio es consuma, que no es instantania.
  | { fase: "enviat" };

export function FormulariUrl() {
  const encaminador = useRouter();
  const [valor, setValor] = useState("");
  // L'ajuda no surt mentre s'escriu, només quan l'usuari ja ha provat d'enviar
  // (clic al botó apagat) o ha deixat el camp amb alguna cosa que no serveix.
  const [intentat, setIntentat] = useState(false);
  const [estat, setEstat] = useState<Estat>({ fase: "repos" });

  const valid = semblaUrl(valor);
  const enviant = estat.fase === "enviant" || estat.fase === "enviat";
  const mostraAjuda = intentat && !valid;

  async function alEnviar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIntentat(true);
    if (!valid || enviant) return;

    setEstat({ fase: "enviant" });
    try {
      const feina = await enviaUrl(valor.trim());
      setEstat({ fase: "enviat" });
      encaminador.push(`/espera/${encodeURIComponent(feina.id_feina)}`);
    } catch (error) {
      setEstat({
        fase: "error",
        missatge:
          error instanceof Error
            ? error.message
            : "No s'ha pogut enviar l'enllaç. Torna-ho a provar.",
      });
    }
  }

  const descriptors = ["ajuda-url", mostraAjuda ? "pista-url" : null].filter(Boolean).join(" ");

  return (
    <section className="cami">
      <div className="cami__capcalera">
        <span className="cami__icona" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M10 13.5a4 4 0 0 0 5.7.2l2.8-2.8a4 4 0 0 0-5.7-5.7l-1.3 1.3" strokeLinecap="round" />
            <path d="M14 10.5a4 4 0 0 0-5.7-.2l-2.8 2.8a4 4 0 0 0 5.7 5.7l1.3-1.3" strokeLinecap="round" />
          </svg>
        </span>
        <div>
          <h2 className="cami__titol">Enganxa una URL</h2>
          <p className="cami__descripcio">
            L&apos;enllaç d&apos;un vídeo de YouTube o d&apos;un altre lloc públic.
          </p>
        </div>
      </div>

      <form className="formulari" onSubmit={alEnviar} noValidate>
        <div className="formulari__grup">
          <label className="formulari__etiqueta" htmlFor="camp-url">
            Enllaç del vídeo
          </label>
          <input
            id="camp-url"
            name="url"
            type="url"
            inputMode="url"
            className="camp"
            placeholder="https://www.youtube.com/watch?v=..."
            value={valor}
            onChange={(e) => {
              setValor(e.target.value);
              setIntentat(false);
              if (estat.fase !== "repos") setEstat({ fase: "repos" });
            }}
            onBlur={() => {
              if (valor.trim() !== "" && !valid) setIntentat(true);
            }}
            disabled={enviant}
            autoComplete="off"
            spellCheck={false}
            aria-invalid={mostraAjuda || undefined}
            aria-describedby={descriptors}
          />
          <p className="formulari__pista" id="ajuda-url">
            Vídeos de fins a <strong>5 minuts</strong>. Si el vídeo és més llarg, retalla&apos;l
            abans o puja el tros que vols treballar.
          </p>
          {mostraAjuda ? (
            <p className="formulari__ajuda" id="pista-url">
              {valor.trim() === "" ? (
                "Enganxa aquí l'enllaç del vídeo."
              ) : (
                <>
                  Això no sembla un enllaç. Ha de començar per <code>http://</code> o{" "}
                  <code>https://</code>.
                </>
              )}
            </p>
          ) : null}
        </div>

        {/* El botó apagat no rep clics (CSS), però el contenidor sí: així clicar-lo
            encén l'ajuda en lloc de no fer absolutament res. */}
        <div className="formulari__accio" onPointerDown={() => setIntentat(true)}>
          <button type="submit" className="boto boto--principal" disabled={!valid || enviant}>
            {enviant ? "Enviant…" : "Converteix-lo en lliçó"}
          </button>
        </div>

        {estat.fase === "error" ? (
          <p className="formulari__avis" role="alert">
            {estat.missatge}
          </p>
        ) : null}
      </form>
    </section>
  );
}
