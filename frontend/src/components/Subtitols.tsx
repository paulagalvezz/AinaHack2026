"use client";

import { Fragment, useEffect, useMemo, useRef, useState } from "react";

import type { Segment } from "@/lib/api";
import { indexParaulaActiva, inicisDeParaula } from "@/lib/karaoke";
import { trossejaFrase, type ParaulaClicada } from "@/lib/paraules";
import { indexSegmentActiu, type FraseExplicada } from "@/lib/segments";

import type { Reproductor as ControlReproductor } from "./useReproductor";

interface Props {
  segments: Segment[];
  control: ControlReproductor;
  /** El mateix camí que el plafó (A-5): qui ho rep pausa **abans** de res més. */
  alClicarParaula: (dades: ParaulaClicada) => void;
  /** El mateix camí que «Explica-la» del plafó (A-7). També pausa abans de res més. */
  alExplicarFrase: (dades: FraseExplicada) => void;
  /** Clau de la paraula amb la targeta oberta, compartida amb el plafó lateral. */
  clauParaulaActiva?: string | null;
  /** Clau de la frase amb la targeta oberta, també compartida amb el plafó. */
  clauFraseActiva?: string | null;
}

interface Posicio {
  segment: number;
  paraula: number;
}

const FORA: Posicio = { segment: -1, paraula: -1 };

/**
 * La frase actual superposada al vídeo, amb les paraules il·luminant-se a mesura que
 * es diuen.
 *
 * Dues coses que no són evidents:
 *
 * 1. **El temps es llegeix amb `requestAnimationFrame`, no amb `onTimeUpdate`.** El
 *    navegador dispara `timeupdate` unes quatre vegades per segon: prou per saber quina
 *    frase sona, insuficient per saber quina paraula. El bucle només corre mentre es
 *    reprodueix i es cancel·la en pausa.
 * 2. **El bucle viu aquí i no a `useReproductor`.** Si `tempsActual` s'actualitzés 60
 *    cops per segon, es redibuixaria també la transcripció sencera del plafó, que són
 *    centenars de files. Aquí, a més, només es canvia d'estat quan canvia de paraula o
 *    de frase: entre mig, el bucle calcula i no toca res.
 *
 * El resaltat de paraula és una estimació (vegeu `lib/karaoke.ts`), no una mesura.
 */
export function Subtitols({
  segments,
  control,
  alClicarParaula,
  alExplicarFrase,
  clauParaulaActiva = null,
  clauFraseActiva = null,
}: Props) {
  const { refVideo, reproduint, tempsActual } = control;

  // Ni el trosseig ni el repartiment de temps depenen del rellotge: es fan un sol cop.
  const frases = useMemo(
    () =>
      segments.map((segment) => {
        let compta = 0;
        const peces = trossejaFrase(segment.text).map((peca) => {
          if (peca.paraula === null) return { ...peca, ordinal: -1 };
          const ordinal = compta;
          compta += 1;
          return { ...peca, ordinal };
        });
        const paraules = peces.filter((peca) => peca.ordinal >= 0).map((peca) => peca.text);
        return { peces, inicis: inicisDeParaula(segment, paraules) };
      }),
    [segments],
  );

  const [posicio, setPosicio] = useState<Posicio>(FORA);
  const refPosicio = useRef<Posicio>(FORA);

  useEffect(() => {
    const actualitza = () => {
      // `tempsActual` només fa de recanvi mentre l'element encara no hi és.
      const temps = refVideo.current?.currentTime ?? tempsActual;
      const segment = indexSegmentActiu(segments, temps);
      const paraula = segment < 0 ? -1 : indexParaulaActiva(frases[segment].inicis, temps);
      const anterior = refPosicio.current;
      if (anterior.segment === segment && anterior.paraula === paraula) return;
      refPosicio.current = { segment, paraula };
      setPosicio(refPosicio.current);
    };

    // Amb el vídeo aturat no hi ha bucle, però el subtítol s'ha de moure igual quan
    // algú salta a una frase o arrossega la barra del reproductor.
    actualitza();
    if (!reproduint) return;

    let frame = 0;
    const pas = () => {
      actualitza();
      frame = requestAnimationFrame(pas);
    };
    frame = requestAnimationFrame(pas);
    return () => cancelAnimationFrame(frame);
  }, [refVideo, reproduint, tempsActual, segments, frases]);

  const index = posicio.segment;
  // Abans de la primera frase no hi ha res a dir. Enmig, `indexSegmentActiu` manté
  // l'última frase començada, així que als silencis el subtítol no parpelleja.
  if (index < 0 || index >= segments.length) return null;

  const segment = segments[index];
  const { peces } = frases[index];
  // Exactament la mateixa clau i el mateix índex que fa servir «Explica-la» al plafó:
  // el que s'obre és la mateixa targeta de frase, amb els dos sons d'A-10.
  const clauFrase = `frase:${index}`;
  const explicaLaFrase = () =>
    alExplicarFrase({ frase: segment.text, clau: clauFrase, index });

  return (
    <div className="subtitols">
      <p className="subtitols__text">
        {peces.map((peca, iPeca) => {
          if (peca.paraula === null) return <Fragment key={iPeca}>{peca.text}</Fragment>;

          const paraula = peca.paraula;
          // Mateixa clau que al plafó: una sola paraula marcada a les dues bandes.
          const clau = `${index}:${iPeca}`;
          const activa = clau === clauParaulaActiva;
          const clica = () => alClicarParaula({ paraula, frase: segment.text, clau });

          const classes = ["subtitols__paraula"];
          if (peca.ordinal < posicio.paraula) classes.push("subtitols__paraula--dita");
          else if (peca.ordinal === posicio.paraula) classes.push("subtitols__paraula--actual");
          if (activa) classes.push("subtitols__paraula--activa");

          return (
            <span
              key={iPeca}
              data-paraula=""
              role="button"
              tabIndex={0}
              aria-pressed={activa ? true : undefined}
              className={classes.join(" ")}
              // `stopPropagation()` perquè el clic no arribi al vídeo de sota, que
              // alternaria la reproducció just després d'haver-lo pausat.
              onClick={(event) => {
                event.preventDefault();
                event.stopPropagation();
                clica();
              }}
              onKeyDown={(event) => {
                if (event.key !== "Enter" && event.key !== " ") return;
                event.preventDefault();
                event.stopPropagation();
                clica();
              }}
            >
              {peca.text}
            </span>
          );
        })}{" "}
        {/* Va **dins** del rètol i en línia amb el text: així no sura damunt dels
            controls natius del vídeo ni es menja cap clic de paraula. El contenidor
            segueix amb `pointer-events: none`; aquí es torna a encendre, com a les
            paraules. */}
        <button
          type="button"
          data-explica-frase=""
          className="subtitols__explica"
          aria-pressed={clauFrase === clauFraseActiva ? true : undefined}
          onClick={(event) => {
            event.preventDefault();
            event.stopPropagation();
            explicaLaFrase();
          }}
          onKeyDown={(event) => {
            if (event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault();
            event.stopPropagation();
            explicaLaFrase();
          }}
        >
          Explica la frase
        </button>
      </p>
    </div>
  );
}
