"use client";

import { useCallback, useEffect, useState } from "react";

import { obteAudioFrase, type AudioFrase, type VersioFrase } from "@/lib/audio";

import { aturaSo, reprodueixDesDelComencament, useSoPrecarregat } from "./useSoPrecarregat";

type Estat =
  | { fase: "carregant" }
  | { fase: "llesta"; audio: AudioFrase }
  | { fase: "error"; missatge: string };

const VERSIONS: readonly VersioFrase[] = ["original", "clar"];

const ETIQUETES: Record<VersioFrase, { text: string; icona: string; descripcio: string }> = {
  original: { text: "Com ho diu ell", icona: "🎬", descripcio: "la veu del vídeo" },
  clar: { text: "Com sona clar", icona: "🔊", descripcio: "la veu clara" },
};

/** Cada versió es demana pel seu compte: la del vídeo no espera mai la de Matxa. */
function useVersio(idLlico: string, indexSegment: number, versio: VersioFrase) {
  const [estat, setEstat] = useState<Estat>({ fase: "carregant" });
  const [intent, setIntent] = useState(0);

  useEffect(() => {
    let viu = true;
    obteAudioFrase(idLlico, indexSegment, versio)
      .then((audio) => {
        if (viu) setEstat({ fase: "llesta", audio });
      })
      .catch((error: unknown) => {
        if (viu) {
          setEstat({
            fase: "error",
            missatge: error instanceof Error ? error.message : "Aquest so no està disponible.",
          });
        }
      });
    return () => {
      viu = false;
    };
  }, [idLlico, indexSegment, versio, intent]);

  // L'esquelet es torna a posar aquí, no dins de l'efecte: el component ja arrenca
  // en «carregant» i el pare remunta la targeta amb una `key` nova a cada clic.
  const tornaHoAProvar = useCallback(() => {
    setEstat({ fase: "carregant" });
    setIntent((n) => n + 1);
  }, []);
  return { estat, tornaHoAProvar };
}

interface Props {
  idLlico: string;
  /** Posició del segment dins de la lliçó: el backend en treu els temps i el text. */
  indexSegment: number;
}

/**
 * A-10: escoltar la frase tal com la diu la persona del vídeo i tal com sona llegida
 * clara. El valor és la comparació, i per això els dos botons van junts i tenen el
 * mateix aspecte que el so de la paraula (A-9).
 *
 * Mai no toca el vídeo: la targeta ja l'ha pausat i només «Continua el vídeo» el
 * reprèn. El so surt d'un `<audio>` a part, no de l'element del reproductor.
 */
export function SoFrase({ idLlico, indexSegment }: Props) {
  const original = useVersio(idLlico, indexSegment, "original");
  const clar = useVersio(idLlico, indexSegment, "clar");
  const [sonant, setSonant] = useState<VersioFrase | null>(null);
  const [fallada, setFallada] = useState<VersioFrase | null>(null);

  const versions: Record<VersioFrase, ReturnType<typeof useVersio>> = { original, clar };

  // Mateix tracte que A-9: els bytes es baixen en arribar la URL, no al primer clic,
  // i el hook atura el so i allibera el blob en tancar-se la targeta.
  const soOriginal = useSoPrecarregat(
    original.estat.fase === "llesta" ? original.estat.audio.url : null,
    {
      alAcabar: () => setSonant((v) => (v === "original" ? null : v)),
      alFallar: () => {
        setSonant(null);
        setFallada("original");
      },
    },
  );
  const soClar = useSoPrecarregat(clar.estat.fase === "llesta" ? clar.estat.audio.url : null, {
    alAcabar: () => setSonant((v) => (v === "clar" ? null : v)),
    alFallar: () => {
      setSonant(null);
      setFallada("clar");
    },
  });

  const soDe = (versio: VersioFrase) => (versio === "original" ? soOriginal : soClar);
  const elementDe = (versio: VersioFrase) => soDe(versio).element;

  // Només un so alhora: prémer l'altre atura el que sona.
  const alternar = (versio: VersioFrase) => {
      const element = elementDe(versio);
      if (!element) return;
      setFallada(null);

      if (sonant === versio) {
        aturaSo(element);
        setSonant(null);
        return;
      }

      aturaSo(elementDe(versio === "original" ? "clar" : "original"));
      setSonant(versio);
      reprodueixDesDelComencament(element).catch(() => {
        setSonant(null);
        setFallada(versio);
      });
  };

  const carregant = original.estat.fase === "carregant" || clar.estat.fase === "carregant";

  const missatgeDe = (versio: VersioFrase): string | null => {
    const { estat } = versions[versio];
    return estat.fase === "error" ? estat.missatge : null;
  };

  // Si cauen les dues versions amb el mateix text, el que ha caigut és un sol servei:
  // repetir-ho dos cops només és soroll. Amb missatges diferents, un avís per versió.
  const unicMissatge =
    missatgeDe("original") !== null && missatgeDe("original") === missatgeDe("clar")
      ? missatgeDe("original")
      : null;

  const reintentaTot = () => {
    original.tornaHoAProvar();
    clar.tornaHoAProvar();
  };

  const boto = (versio: VersioFrase) => {
    const { estat } = versions[versio];
    const { text, icona, descripcio } = ETIQUETES[versio];
    const so = soDe(versio);
    const llesta = estat.fase === "llesta" && so.preparat;
    const preparant = estat.fase === "carregant" || (estat.fase === "llesta" && !so.preparat && !so.fallat);
    const sona = sonant === versio;
    return (
      <button
        key={versio}
        type="button"
        className={`so-paraula__boto${sona ? " so-paraula__boto--sonant" : ""}${
          preparant ? " so-paraula__boto--preparant" : ""
        }`}
        disabled={!llesta}
        aria-pressed={sona}
        aria-label={
          preparant
            ? `Preparant ${descripcio}`
            : estat.fase === "error" || so.fallat
              ? `No es pot escoltar ${descripcio}`
              : sona
                ? `Atura ${descripcio}`
                : `Escolta la frase amb ${descripcio}`
        }
        onClick={() => alternar(versio)}
        data-so-frase={versio}
      >
        <span aria-hidden="true" className="so-paraula__icona">
          {sona ? "■" : icona}
        </span>
        <span>{text}</span>
      </button>
    );
  };

  return (
    <div className="so-paraula so-paraula--frase" aria-busy={carregant}>
      <span className="so-paraula__titol">Escolta la frase</span>

      {/* Els dos botons van a la mateixa fila i amb la mateixa amplada: comparar les
          dues veus és tot el sentit de l'apartat, i de costat es veu que són parella. */}
      <div className="so-paraula__parella">{VERSIONS.map(boto)}</div>

      {unicMissatge !== null ? (
        <span className="so-paraula__fila" role="alert">
          <span className="so-paraula__missatge">{unicMissatge}</span>
          <button type="button" className="so-paraula__reintenta" onClick={reintentaTot}>
            Torna a provar el so
          </button>
        </span>
      ) : (
        VERSIONS.map((versio) => {
          const { estat, tornaHoAProvar } = versions[versio];
          if (estat.fase !== "error") return null;
          return (
            <span key={`error-${versio}`} className="so-paraula__fila" role="alert">
              <span className="so-paraula__missatge">{estat.missatge}</span>
              <button type="button" className="so-paraula__reintenta" onClick={tornaHoAProvar}>
                Torna a provar {ETIQUETES[versio].text.toLowerCase()}
              </button>
            </span>
          );
        })
      )}

      {clar.estat.fase === "llesta" && clar.estat.audio.truncat ? (
        <span className="so-paraula__fila" role="status">
          <span className="so-paraula__missatge">
            La frase és molt llarga: la veu clara només en llegeix el començament.
          </span>
        </span>
      ) : null}

      {fallada ? (
        <span className="so-paraula__fila" role="alert">
          <span className="so-paraula__missatge">No s&apos;ha pogut reproduir aquest so.</span>
        </span>
      ) : null}
    </div>
  );
}
