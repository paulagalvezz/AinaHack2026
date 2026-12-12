"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { ControlsDeProva } from "@/components/ControlsDeProva";
import { Reproductor } from "@/components/Reproductor";
import { TargetaExplicacio, type MenaExplicacio } from "@/components/TargetaExplicacio";
import { Transcripcio } from "@/components/Transcripcio";
import { useReproductor } from "@/components/useReproductor";
import { obteLlico, type Llico } from "@/lib/api";
import type { ParaulaClicada } from "@/lib/paraules";
import type { FraseExplicada } from "@/lib/segments";
import { formataTemps } from "@/lib/temps";

interface Resultat {
  id: string;
  llico?: Llico;
  error?: string;
}

/**
 * El que té la targeta oberta: una paraula (A-5) o una frase sencera (A-7).
 *
 * El `numero` força una targeta nova cada cop, i `idLlico` evita que canviar de lliçó
 * deixi oberta la targeta de l'anterior.
 */
interface Seleccio {
  mena: MenaExplicacio;
  /** La paraula clicada, o la frase sencera quan `mena` és «frase». */
  terme: string;
  frase: string;
  /** Identifica l'element clicat de la transcripció, per marcar-lo. */
  clau: string;
  /** Posició del segment: només per a les frases, que és qui en retalla l'àudio (A-10). */
  index?: number;
  numero: number;
  idLlico: string;
}

export default function PaginaLlico({ params }: PageProps<"/llico/[id]">) {
  const { id } = use(params);
  // Un sol estat amb l'id a dins: mentre el resultat sigui d'una altra lliçó, la
  // pantalla està carregant. Així no cal reiniciar l'estat dins de l'efecte.
  const [resultat, setResultat] = useState<Resultat | null>(null);
  const [alcadaReproductor, setAlcadaReproductor] = useState<number | undefined>(undefined);
  const [seleccioCrua, setSeleccio] = useState<Seleccio | null>(null);
  const seleccio = seleccioCrua?.idLlico === id ? seleccioCrua : null;
  const refComptadorSeleccio = useRef(0);
  const control = useReproductor();
  const { pausa, reprodueix } = control;

  // CLAUDE.md §4.2: pausar primer, explicar després. `pausa()` toca l'element <video>
  // directament, així que el vídeo s'atura abans que React torni a dibuixar res.
  const alClicarParaula = useCallback(
    (dades: ParaulaClicada) => {
      pausa();
      refComptadorSeleccio.current += 1;
      setSeleccio({
        mena: "paraula",
        terme: dades.paraula,
        frase: dades.frase,
        clau: dades.clau,
        numero: refComptadorSeleccio.current,
        idLlico: id,
      });
    },
    [pausa, id],
  );

  // A-7. Mateixa regla que la paraula: pausar primer, explicar després.
  const alExplicarFrase = useCallback(
    (dades: FraseExplicada) => {
      pausa();
      refComptadorSeleccio.current += 1;
      setSeleccio({
        mena: "frase",
        terme: dades.frase,
        frase: dades.frase,
        clau: dades.clau,
        index: dades.index,
        numero: refComptadorSeleccio.current,
        idLlico: id,
      });
    },
    [pausa, id],
  );

  const tancaTargeta = useCallback(() => setSeleccio(null), []);

  const continuaVideo = useCallback(() => {
    setSeleccio(null);
    reprodueix();
  }, [reprodueix]);

  // A escriptori la transcripció ha de fer la mateixa alçada que el vídeo. Com que
  // l'alçada del vídeo depèn de l'amplada de la columna, la mesurem en lloc de fixar-la.
  const refCaixaReproductor = useCallback((node: HTMLDivElement | null) => {
    if (!node) return;
    const observador = new ResizeObserver(([entrada]) => setAlcadaReproductor(entrada.contentRect.height));
    observador.observe(node);
    return () => observador.disconnect();
  }, []);

  useEffect(() => {
    let viu = true;
    obteLlico(id)
      .then((llico) => viu && setResultat({ id, llico }))
      .catch((e: Error) => viu && setResultat({ id, error: e.message }));
    return () => {
      viu = false;
    };
  }, [id]);

  const dades = resultat?.id === id ? resultat : null;
  const llico = dades?.llico ?? null;
  const error = dades?.error ?? null;

  if (error) {
    return (
      <>
        <Capcalera enrere />
        <main className="contenidor pagina">
          <div className="estat estat--error" role="alert">
            <h2>No s&apos;ha pogut obrir la lliçó</h2>
            <p>{error}</p>
          </div>
        </main>
      </>
    );
  }

  if (!llico) {
    return (
      <>
        <Capcalera enrere />
        <main className="contenidor pagina">
          <div className="llico" aria-busy="true" aria-label="Carregant la lliçó">
            <div className="llico__columna">
              <div className="esquelet" style={{ aspectRatio: "16 / 9" }} />
            </div>
            <div className="llico__columna">
              <div className="esquelet" style={{ height: 420 }} />
            </div>
          </div>
        </main>
      </>
    );
  }

  const esBastida = llico.titol.startsWith("[BASTIDA]");

  return (
    <>
      <Capcalera enrere />
      <main className="contenidor pagina">
        <div className="encapcalament">
          <h1>{llico.titol}</h1>
        </div>

        <div className="llico">
          <div className="llico__columna">
            <div ref={refCaixaReproductor}>
              <Reproductor control={control} fontMitja={llico.mitja_url} nomesAudio={llico.nomes_audio} />
            </div>
            <ControlsDeProva control={control} />
            {esBastida ? (
              <p className="avis-bastida">
                Aquesta lliçó és bastida de desenvolupament: els segments són text provisional, no
                una transcripció real. Se substituiran quan la canonada funcioni.
              </p>
            ) : null}
          </div>

          <div className="llico__columna">
            <Transcripcio
              segments={llico.segments}
              tempsActual={control.tempsActual}
              alSaltar={control.saltaA}
              alClicarParaula={alClicarParaula}
              alExplicarFrase={alExplicarFrase}
              clauParaulaActiva={seleccio?.mena === "paraula" ? seleccio.clau : null}
              clauFraseActiva={seleccio?.mena === "frase" ? seleccio.clau : null}
              alcada={alcadaReproductor}
            />

            <section className="plafo">
              <p className="plafo__titol">Fitxa</p>
              <div className="fitxa">
                <div className="fitxa__linia">
                  <span className="fitxa__clau">Durada</span>
                  <span className="fitxa__valor">{formataTemps(llico.durada)}</span>
                </div>
                <div className="fitxa__linia">
                  <span className="fitxa__clau">Temàtica</span>
                  <span className="fitxa__valor">{llico.tematica}</span>
                </div>
                <div className="fitxa__linia">
                  <span className="fitxa__clau">Nivell</span>
                  <span className="fitxa__valor">{llico.nivell}</span>
                </div>
                <div className="fitxa__linia">
                  <span className="fitxa__clau">Origen</span>
                  <span className="fitxa__valor">{llico.origen}</span>
                </div>
                <div className="fitxa__linia">
                  <span className="fitxa__clau">Llicència</span>
                  <span className="fitxa__valor">{llico.llicencia}</span>
                </div>
              </div>
            </section>
          </div>
        </div>
      </main>

      {/* Capa flotant: la targeta no pot desplaçar ni el vídeo ni la transcripció. */}
      {seleccio ? (
        <TargetaExplicacio
          key={seleccio.numero}
          mena={seleccio.mena}
          terme={seleccio.terme}
          frase={seleccio.frase}
          idLlico={llico.id}
          indexSegment={seleccio.index}
          alTancar={tancaTargeta}
          alContinuar={continuaVideo}
        />
      ) : null}
    </>
  );
}
