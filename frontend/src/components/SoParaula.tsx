"use client";

import { useCallback, useEffect, useState } from "react";

import { obteAudios, type AudiosParaula } from "@/lib/audio";

import { aturaSo, reprodueixDesDelComencament, useSoPrecarregat } from "./useSoPrecarregat";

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

  const audios = estat.fase === "llest" ? estat.audios : null;

  // Els bytes es baixen aquí, en arribar les URLs, no al primer clic. El hook també
  // atura el so i allibera el blob en tancar-se la targeta.
  const normal = useSoPrecarregat(audios?.normal_url, {
    alAcabar: () => setSonant((v) => (v === "normal" ? null : v)),
    alFallar: () => {
      setSonant(null);
      setFallada("normal");
    },
  });
  const lent = useSoPrecarregat(audios?.lent_url, {
    alAcabar: () => setSonant((v) => (v === "lent" ? null : v)),
    alFallar: () => {
      setSonant(null);
      setFallada("lent");
    },
  });

  const soDe = (versio: Versio) => (versio === "normal" ? normal : lent);
  const elementDe = (versio: Versio) => soDe(versio).element;

  const alternar = (versio: Versio) => {
      const element = elementDe(versio);
      if (!element) return;
      setFallada(null);

      if (sonant === versio) {
        aturaSo(element);
        setSonant(null);
        return;
      }

      aturaSo(elementDe(versio === "normal" ? "lent" : "normal"));
      setSonant(versio);
      reprodueixDesDelComencament(element).catch(() => {
        setSonant(null);
        setFallada(versio);
      });
  };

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

  const boto = (versio: Versio, etiqueta: string, icona: string, url: string | null | undefined) => {
    const so = soDe(versio);
    const sona = sonant === versio;
    // El botó no s'activa quan arriba la URL, sinó quan el so **ja pot sonar sencer**.
    // Si s'activés abans, el primer clic tornaria a caure sobre un so sense bytes.
    const disponible = llest && Boolean(url) && so.preparat;
    const preparant = llest && Boolean(url) && !so.preparat && !so.fallat;
    return (
      <button
        type="button"
        className={`so-paraula__boto${sona ? " so-paraula__boto--sonant" : ""}${
          preparant ? " so-paraula__boto--preparant" : ""
        }`}
        disabled={!disponible}
        aria-pressed={sona}
        aria-label={
          !llest || preparant
            ? `Preparant el so de la versió ${etiqueta}`
            : !url || so.fallat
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

  const preparantAlgun =
    !llest || (Boolean(audios?.normal_url) && !normal.preparat && !normal.fallat);

  return (
    <div className="so-paraula" aria-busy={preparantAlgun}>
      <span className="so-paraula__titol">Escolta</span>
      {boto("normal", "Normal", "🔊", audios?.normal_url)}
      {boto("lent", "Lenta", "🐢", audios?.lent_url)}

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
