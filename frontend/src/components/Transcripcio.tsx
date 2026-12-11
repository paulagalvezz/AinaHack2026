"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Segment } from "@/lib/api";
import { indexSegmentActiu } from "@/lib/segments";
import { formataTemps } from "@/lib/temps";

/** Temps que l'scroll automàtic deixa en pau l'usuari després que hagi desplaçat a mà. */
const PAUSA_SEGUIMENT_MS = 4000;

/** Marge en què considerem que els events de desplaçament encara són els nostres. */
const FINESTRA_PROGRAMATICA_MS = 800;

interface Props {
  segments: Segment[];
  tempsActual: number;
  /** Salta el vídeo sense tocar-ne l'estat de reproducció (A-4). */
  alSaltar: (segons: number) => void;
  /** Alçada del reproductor, per alinear-hi la columna a escriptori. */
  alcada?: number;
}

export function Transcripcio({ segments, tempsActual, alSaltar, alcada }: Props) {
  const indexActiu = indexSegmentActiu(segments, tempsActual);

  const refLlista = useRef<HTMLOListElement>(null);
  const refFiles = useRef<(HTMLLIElement | null)[]>([]);
  const refFinestraProgramatica = useRef(0);
  const refRellotge = useRef<number | null>(null);
  const [segueix, setSegueix] = useState(true);

  const reprenSeguiment = useCallback(() => {
    if (refRellotge.current !== null) window.clearTimeout(refRellotge.current);
    refRellotge.current = null;
    setSegueix(true);
  }, []);

  const marcaDesplacamentManual = useCallback(() => {
    if (refRellotge.current !== null) window.clearTimeout(refRellotge.current);
    refRellotge.current = window.setTimeout(() => {
      refRellotge.current = null;
      setSegueix(true);
    }, PAUSA_SEGUIMENT_MS);
    setSegueix(false);
  }, []);

  useEffect(
    () => () => {
      if (refRellotge.current !== null) window.clearTimeout(refRellotge.current);
    },
    [],
  );

  // Desplacem la llista, mai la finestra: `scrollIntoView` arrossegaria tota la pàgina.
  useEffect(() => {
    if (!segueix || indexActiu < 0) return;
    const llista = refLlista.current;
    const fila = refFiles.current[indexActiu];
    if (!llista || !fila) return;

    const centrat = fila.offsetTop - (llista.clientHeight - fila.offsetHeight) / 2;
    const desti = Math.max(0, Math.min(centrat, llista.scrollHeight - llista.clientHeight));
    if (Math.abs(llista.scrollTop - desti) < 4) return;

    refFinestraProgramatica.current = Date.now() + FINESTRA_PROGRAMATICA_MS;
    llista.scrollTo({ top: desti, behavior: "smooth" });
  }, [indexActiu, segueix]);

  // L'event `scroll` no diu qui l'ha provocat: el filtrem per la finestra que obrim
  // just abans de desplaçar nosaltres. La roda i el dit, en canvi, són sempre de
  // l'usuari i tallen el seguiment encara que l'animació nostra estigui en marxa.
  const alDesplacar = useCallback(() => {
    if (Date.now() < refFinestraProgramatica.current) return;
    marcaDesplacamentManual();
  }, [marcaDesplacamentManual]);

  const alInterferir = useCallback(() => {
    refFinestraProgramatica.current = 0;
    marcaDesplacamentManual();
  }, [marcaDesplacamentManual]);

  const saltaAlSegment = useCallback(
    (segment: Segment) => {
      reprenSeguiment();
      alSaltar(segment.inici);
    },
    [alSaltar, reprenSeguiment],
  );

  if (segments.length === 0) {
    return (
      <section className="plafo">
        <p className="plafo__titol">Transcripció</p>
        <div className="transcripcio-buida">
          <strong>Aquesta lliçó encara no té transcripció</strong>
          <span>Quan la canonada hagi processat el vídeo, les frases apareixeran aquí.</span>
        </div>
      </section>
    );
  }

  return (
    <section className="plafo plafo--transcripcio">
      <div className="transcripcio__capcalera">
        <p className="plafo__titol">Transcripció</p>
        {segueix ? (
          <span className="transcripcio__indicador">Segueix el vídeo</span>
        ) : (
          <button type="button" className="transcripcio__repren" onClick={reprenSeguiment}>
            Torna a seguir el vídeo
          </button>
        )}
      </div>

      <ol
        ref={refLlista}
        className="transcripcio__llista"
        style={alcada ? ({ "--alcada-reproductor": `${alcada}px` } as React.CSSProperties) : undefined}
        onScroll={alDesplacar}
        onWheel={alInterferir}
        onTouchMove={alInterferir}
      >
        {segments.map((segment, index) => {
          const actiu = index === indexActiu;
          return (
            <li
              key={`${segment.inici}-${index}`}
              ref={(node) => {
                refFiles.current[index] = node;
              }}
              // Un <button> no pot contenir altres elements interactius, i A-5 n'hi
              // posarà un per paraula. Per això la frase és un <li> activable.
              role="button"
              tabIndex={0}
              aria-current={actiu ? "true" : undefined}
              className={actiu ? "segment segment--actiu" : "segment"}
              // A-5 posarà paraules clicables dins de la frase: cridaran
              // `preventDefault()` o `stopPropagation()` i aquí ja no hi arribarà res.
              onClick={(event) => {
                if (event.defaultPrevented) return;
                saltaAlSegment(segment);
              }}
              onKeyDown={(event) => {
                if (event.defaultPrevented) return;
                if (event.key !== "Enter" && event.key !== " ") return;
                // L'espai, sense això, desplaçaria la llista.
                event.preventDefault();
                saltaAlSegment(segment);
              }}
            >
              <span className="segment__temps">{formataTemps(segment.inici)}</span>
              {/* A-5 substituirà aquest text pla per paraules clicables. */}
              <span className="segment__text">{segment.text}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
