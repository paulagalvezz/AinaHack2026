"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { obteAudios, type AudiosParaula } from "@/lib/audio";

type Versio = "normal" | "lent";

type Estat =
  | { fase: "carregant" }
  | { fase: "llest"; audios: AudiosParaula }
  | { fase: "error"; missatge: string };

interface Props {
  paraula: string;
}

/**
 * A-9: escoltar la paraula, a velocitat normal i lenta.
 *
 * Demana els àudios pel seu compte, sense esperar l'explicació, i viceversa. Mai no
 * toca el vídeo: la targeta ja l'ha pausat i només el botó «Continua el vídeo» el
 * reprèn. Només sona una versió alhora.
 */
export function SoParaula({ paraula }: Props) {
  const [estat, setEstat] = useState<Estat>({ fase: "carregant" });
  const [intent, setIntent] = useState(0);
  const [sonant, setSonant] = useState<Versio | null>(null);
  const [fallada, setFallada] = useState<Versio | null>(null);
  const refNormal = useRef<HTMLAudioElement>(null);
  const refLent = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    let viu = true;
    obteAudios(paraula)
      .then((audios) => {
        if (viu) setEstat({ fase: "llest", audios });
      })
      .catch((error: unknown) => {
        if (viu) {
          setEstat({
            fase: "error",
            missatge: error instanceof Error ? error.message : "El so no està disponible ara mateix.",
          });
        }
      });
    return () => {
      viu = false;
    };
  }, [paraula, intent]);

  // En tancar la targeta (✕, Esc o «Continua») el so s'atura amb ella.
  useEffect(() => {
    const normal = refNormal.current;
    const lent = refLent.current;
    return () => {
      normal?.pause();
      lent?.pause();
    };
  }, []);

  const elementDe = (versio: Versio) => (versio === "normal" ? refNormal.current : refLent.current);

  const alternar = useCallback(
    (versio: Versio) => {
      const element = elementDe(versio);
      if (!element) return;
      setFallada(null);

      if (sonant === versio) {
        element.pause();
        element.currentTime = 0;
        setSonant(null);
        return;
      }

      const altre = elementDe(versio === "normal" ? "lent" : "normal");
      if (altre) {
        altre.pause();
        altre.currentTime = 0;
      }
      element.currentTime = 0;
      setSonant(versio);
      element.play().catch(() => {
        setSonant(null);
        setFallada(versio);
      });
    },
    [sonant],
  );

  const tornaHoAProvar = useCallback(() => {
    setEstat({ fase: "carregant" });
    setIntent((n) => n + 1);
  }, []);

  if (estat.fase === "error") {
    return (
      <div className="so-paraula so-paraula--error" role="status">
        <span className="so-paraula__missatge">{estat.missatge}</span>
        <button type="button" className="so-paraula__reintenta" onClick={tornaHoAProvar}>
          Torna a provar el so
        </button>
      </div>
    );
  }

  const llest = estat.fase === "llest";
  const audios = llest ? estat.audios : null;

  const boto = (versio: Versio, etiqueta: string, icona: string, url: string | null | undefined) => {
    const disponible = llest && Boolean(url);
    const sona = sonant === versio;
    return (
      <button
        type="button"
        className={`so-paraula__boto${sona ? " so-paraula__boto--sonant" : ""}`}
        disabled={!disponible}
        aria-pressed={sona}
        aria-label={
          !llest
            ? `Preparant el so de la versió ${etiqueta}`
            : !url
              ? `La versió ${etiqueta} de «${paraula}» no està disponible`
              : sona
                ? `Atura la versió ${etiqueta} de «${paraula}»`
                : `Escolta «${paraula}» a velocitat ${etiqueta}`
        }
        onClick={() => alternar(versio)}
        data-so={versio}
      >
        <span aria-hidden="true" className="so-paraula__icona">
          {sona ? "■" : icona}
        </span>
        <span>{etiqueta}</span>
      </button>
    );
  };

  return (
    <div className="so-paraula" aria-busy={!llest}>
      <span className="so-paraula__titol">Escolta</span>
      {boto("normal", "Normal", "🔊", audios?.normal_url)}
      {boto("lent", "Lenta", "🐢", audios?.lent_url)}

      {audios?.normal_url ? (
        <audio
          ref={refNormal}
          src={audios.normal_url}
          preload="auto"
          onEnded={() => setSonant((v) => (v === "normal" ? null : v))}
          onError={() => {
            setSonant(null);
            setFallada("normal");
          }}
        />
      ) : null}
      {audios?.lent_url ? (
        <audio
          ref={refLent}
          src={audios.lent_url}
          preload="auto"
          onEnded={() => setSonant((v) => (v === "lent" ? null : v))}
          onError={() => {
            setSonant(null);
            setFallada("lent");
          }}
        />
      ) : null}

      {fallada ? (
        <span className="so-paraula__missatge" role="alert">
          No s&apos;ha pogut reproduir aquest so.
        </span>
      ) : null}
      {llest && !audios?.normal_url && !audios?.lent_url ? (
        <span className="so-paraula__missatge">El so no està disponible.</span>
      ) : null}
    </div>
  );
}
