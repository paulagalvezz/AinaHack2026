"use client";

import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Segment } from "@/lib/api";
import { trossejaFrase, type ParaulaClicada } from "@/lib/paraules";
import type { FraseExplicada } from "@/lib/segments";
import { indexSegmentActiu } from "@/lib/segments";
import { formataTemps } from "@/lib/temps";

/**
 * Píxels de marge per donar per arribada l'animació de desplaçament.
 *
 * `scrollTop` és fraccionari quan la pàgina té zoom o la pantalla no és a 1x, així que
 * la igualtat exacta amb el destí no es pot fer servir.
 */
const TOLERANCIA_DESTI = 2;

/**
 * Frames seguits sense que `scrollTop` es mogui que donen l'animació per acabada.
 *
 * Xarxa de seguretat per si no arriba mai al destí (la llista s'escurça a mig camí, el
 * navegador la retalla): sense això el vigilant no s'aturaria.
 */
const FRAMES_QUIETS = 3;

interface Props {
  segments: Segment[];
  tempsActual: number;
  /** Salta el vídeo sense tocar-ne l'estat de reproducció (A-4). */
  alSaltar: (segons: number) => void;
  /** Clic a una paraula (A-5). Qui ho rep ha de pausar el vídeo **abans** de res més. */
  alClicarParaula: (dades: ParaulaClicada) => void;
  /** Clic a «Explica-la» (A-7). També ha de pausar el vídeo abans de res més. */
  alExplicarFrase: (dades: FraseExplicada) => void;
  /** Clau de la paraula que té la targeta oberta, per resaltar-la. */
  clauParaulaActiva?: string | null;
  /** Clau de la frase que té la targeta oberta, per marcar-ne el botó. */
  clauFraseActiva?: string | null;
  /** Alçada del reproductor, per alinear-hi la columna a escriptori. */
  alcada?: number;
}

/**
 * La transcripció sincronitzada (A-3), amb les paraules clicables d'A-5 i el botó
 * d'explicar la frase d'A-7.
 *
 * Regla del seguiment: mentre `segueix` és cert, el panell acompanya el vídeo i centra
 * la frase activa. **Qualsevol desplaçament manual l'atura i l'atura per sempre**; es
 * torna a seguir només per dos camins explícits, la pastilla «Torna a seguir el vídeo»
 * i clicar una frase per saltar-hi, que criden tots dos `reprenSeguiment`.
 */
export function Transcripcio({
  segments,
  tempsActual,
  alSaltar,
  alClicarParaula,
  alExplicarFrase,
  clauParaulaActiva = null,
  clauFraseActiva = null,
  alcada,
}: Props) {
  const indexActiu = indexSegmentActiu(segments, tempsActual);

  // El trosseig no depèn del temps: sense memòria es refaria a cada `timeupdate`.
  const frases = useMemo(() => segments.map((segment) => trossejaFrase(segment.text)), [segments]);

  const refLlista = useRef<HTMLOListElement>(null);
  const refFiles = useRef<(HTMLLIElement | null)[]>([]);
  /** Cert mentre l'animació de desplaçament que hem llançat nosaltres encara corre. */
  const refDesplacemNosaltres = useRef(false);
  const refFrame = useRef<number | null>(null);
  const [segueix, setSegueix] = useState(true);

  const aturaVigilant = useCallback(() => {
    if (refFrame.current !== null) cancelAnimationFrame(refFrame.current);
    refFrame.current = null;
    refDesplacemNosaltres.current = false;
  }, []);

  /**
   * Vigila l'animació fins que arriba al destí, en comptes de confiar en un termini.
   *
   * Sabem exactament on volem anar, així que l'arribada es pot comprovar: no cal
   * endevinar quant triga l'animació, que depèn de la distància i de la màquina. Un
   * termini fix sempre acaba sent massa curt per a una llista llarga, i llavors el
   * panell pren el seu propi desplaçament per un de manual i es talla el seguiment.
   */
  const vigilaDesplacament = useCallback((llista: HTMLElement, desti: number) => {
    if (refFrame.current !== null) cancelAnimationFrame(refFrame.current);
    refDesplacemNosaltres.current = true;

    let anterior = llista.scrollTop;
    let haMogut = false;
    let quiets = 0;

    const pas = () => {
      const ara = llista.scrollTop;
      if (ara !== anterior) haMogut = true;
      quiets = ara === anterior ? quiets + 1 : 0;
      anterior = ara;

      if (Math.abs(ara - desti) <= TOLERANCIA_DESTI || (haMogut && quiets >= FRAMES_QUIETS)) {
        // Un frame més abans de tornar a escoltar: l'últim event `scroll` de l'animació
        // encara pot estar en camí i el prendríem per manual.
        refFrame.current = requestAnimationFrame(() => {
          refFrame.current = null;
          refDesplacemNosaltres.current = false;
        });
        return;
      }

      refFrame.current = requestAnimationFrame(pas);
    };

    refFrame.current = requestAnimationFrame(pas);
  }, []);

  const reprenSeguiment = useCallback(() => setSegueix(true), []);

  /**
   * Qui desplaça a mà mana fins que digui el contrari: aquí no hi ha cap rellotge que
   * torni a engegar el seguiment sol.
   *
   * Abans se'n tornava als 4 segons, i el resultat era el pitjor dels dos mons: el
   * panell t'arrencava d'on llegies i, com que l'estirada automàtica es comptava com un
   * desplaçament més, tot seguit tornava a aturar-se. Qui aprèn una llengua llegeix
   * endarrere a propòsit. Es torna a seguir només per la pastilla o clicant una frase.
   */
  const marcaDesplacamentManual = useCallback(() => setSegueix(false), []);

  useEffect(
    () => () => {
      if (refFrame.current !== null) cancelAnimationFrame(refFrame.current);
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

    vigilaDesplacament(llista, desti);
    llista.scrollTo({ top: desti, behavior: "smooth" });
  }, [indexActiu, segueix, vigilaDesplacament]);

  // L'event `scroll` no diu qui l'ha provocat: l'ignorem mentre corre l'animació
  // nostra. La roda i el dit, en canvi, són sempre de l'usuari i tallen el seguiment
  // a l'instant, encara que l'animació nostra estigui a mig camí.
  const alDesplacar = useCallback(() => {
    if (refDesplacemNosaltres.current) return;
    marcaDesplacamentManual();
  }, [marcaDesplacamentManual]);

  const alInterferir = useCallback(() => {
    aturaVigilant();
    marcaDesplacamentManual();
  }, [aturaVigilant, marcaDesplacamentManual]);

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
              <span className="segment__text">
                {frases[index].map((peca, iPeca) => {
                  if (peca.paraula === null) return <Fragment key={iPeca}>{peca.text}</Fragment>;

                  const paraula = peca.paraula;
                  const clau = `${index}:${iPeca}`;
                  const activa = clau === clauParaulaActiva;
                  const clica = () => alClicarParaula({ paraula, frase: segment.text, clau });

                  return (
                    <span
                      key={iPeca}
                      data-paraula=""
                      role="button"
                      tabIndex={0}
                      aria-pressed={activa ? true : undefined}
                      className={activa ? "paraula paraula--activa" : "paraula"}
                      // `preventDefault()` atura el salt de la frase: el <li> de dalt
                      // comprova `defaultPrevented` i es desentén.
                      onClick={(event) => {
                        event.preventDefault();
                        clica();
                      }}
                      onKeyDown={(event) => {
                        if (event.key !== "Enter" && event.key !== " ") return;
                        event.preventDefault();
                        clica();
                      }}
                    >
                      {peca.text}
                    </span>
                  );
                })}
              </span>
              <button
                type="button"
                data-explica-frase=""
                className="segment__explica"
                aria-label={`Explica la frase del segon ${formataTemps(segment.inici)}`}
                aria-pressed={`frase:${index}` === clauFraseActiva ? true : undefined}
                // Com les paraules: `preventDefault()` atura el salt de la fila, que
                // comprova `defaultPrevented`. `stopPropagation()` perquè el <li> no
                // vegi ni tan sols el clic.
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  alExplicarFrase({ frase: segment.text, clau: `frase:${index}`, index });
                }}
                onKeyDown={(event) => {
                  if (event.key !== "Enter" && event.key !== " ") return;
                  event.preventDefault();
                  event.stopPropagation();
                  alExplicarFrase({ frase: segment.text, clau: `frase:${index}`, index });
                }}
              >
                Explica-la
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
