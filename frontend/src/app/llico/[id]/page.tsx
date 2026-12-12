"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { PlafoResum } from "@/components/PlafoResum";
import { Questionari, type MotiuQuestionari } from "@/components/Questionari";
import { Reproductor } from "@/components/Reproductor";
import { Subtitols } from "@/components/Subtitols";
import { TargetaExplicacio, type MenaExplicacio } from "@/components/TargetaExplicacio";
import { Transcripcio } from "@/components/Transcripcio";
import { useReproductor } from "@/components/useReproductor";
import { obteLlico, type Explicacio, type Llico } from "@/lib/api";
import { desaParaulaConsultada } from "@/lib/colleccio";
import { anticipaExplicacio } from "@/lib/explicacions";
import { candidatsExplicacio, preparaSegment, type ParaulaClicada } from "@/lib/paraules";
import { desaSegon, marcaCompletat, segonGuardat } from "@/lib/progres";
import { precarregaQuestionari } from "@/lib/questionari";
import type { FraseExplicada } from "@/lib/segments";
import { useSessio } from "@/lib/sessio";
import { formataTemps } from "@/lib/temps";
import { RequereixSessio } from "@/components/RequereixSessio";

interface Resultat {
  id: string;
  llico?: Llico;
  error?: string;
}

/**
 * Quin dels plafons de sota el vídeo és obert.
 *
 * **Només un alhora, i cap per defecte.** La pantalla ha de ser el vídeo amb el seu
 * subtítol; si es poguessin obrir a la vegada, el vídeo quedaria enterrat sota uns
 * quants blocs i deixaria de ser-ho.
 */
type PlafoObert = "transcripcio" | "fitxa" | "resum" | null;

/** C-17: d'on surt el qüestionari obert. El titular no diu el mateix en els dos casos. */
interface QuestionariObert {
  idLlico: string;
  motiu: MotiuQuestionari;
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

function PaginaLlico({ params }: PageProps<"/llico/[id]">) {
  const { id } = use(params);
  // Un sol estat amb l'id a dins: mentre el resultat sigui d'una altra lliçó, la
  // pantalla està carregant. Així no cal reiniciar l'estat dins de l'efecte.
  const [resultat, setResultat] = useState<Resultat | null>(null);
  const [plafoObert, setPlafoObert] = useState<PlafoObert>(null);
  const [seleccioCrua, setSeleccio] = useState<Seleccio | null>(null);
  // C-17: quin qüestionari és obert. Es desa l'identificador de la lliçó i no un
  // booleà, com a `seleccio`: així canviar de lliçó el tanca tot sol, sense cap efecte.
  // I es desa d'on ve, perquè el titular no pot dir que has acabat el vídeo si l'has
  // obert amb el botó sense mirar-te'l.
  const [questionari, setQuestionari] = useState<QuestionariObert | null>(null);
  const questionariObert = questionari?.idLlico === id ? questionari : null;
  const refPrecarregat = useRef<string | null>(null);
  const seleccio = seleccioCrua?.idLlico === id ? seleccioCrua : null;
  const refComptadorSeleccio = useRef(0);
  // El qüestionari té prioritat sobre les explicacions i els plafons inferiors.
  // El resum es conserva muntat perquè es pugui recuperar després sense cap crida.
  const obreQuestionari = useCallback(
    (motiu: MotiuQuestionari) => {
      setSeleccio(null);
      setPlafoObert(null);
      setQuestionari({ idLlico: id, motiu });
    },
    [id],
  );

  // El vídeo ha acabat. Ve com a avís del reproductor i no com a estat, perquè
  // tancar el qüestionari no l'hagi de «desfer» perquè no es torni a obrir.
  const alAcabarElVideo = useCallback(() => obreQuestionari("final"), [obreQuestionari]);
  const control = useReproductor({ alAcabar: alAcabarElVideo });
  const { pausa, reprodueix, saltaA, preparat, reproduint, tempsActual, durada, refVideo } = control;
  const { carregant: carregantSessio } = useSessio();
  const refRepresa = useRef<string | null>(null);
  const refUltimDesat = useRef(0);
  const refReproduia = useRef(false);

  const tancaQuestionari = useCallback(() => setQuestionari(null), []);

  // CLAUDE.md §4.2: pausar primer, explicar després. `pausa()` toca l'element <video>
  // directament, així que el vídeo s'atura abans que React torni a dibuixar res.
  const alClicarParaula = useCallback(
    (dades: ParaulaClicada) => {
      if (questionariObert) return;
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
    [pausa, id, questionariObert],
  );

  // A-7. Mateixa regla que la paraula: pausar primer, explicar després.
  const alExplicarFrase = useCallback(
    (dades: FraseExplicada) => {
      if (questionariObert) return;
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
    [pausa, id, questionariObert],
  );

  const tancaTargeta = useCallback(() => setSeleccio(null), []);

  const continuaVideo = useCallback(() => {
    setSeleccio(null);
    reprodueix();
  }, [reprodueix]);

  const alternaPlafo = useCallback(
    (quin: Exclude<PlafoObert, null>) => {
      if (questionariObert) return;
      setPlafoObert((actual) => (actual === quin ? null : quin));
    },
    [questionariObert],
  );

  // C-17, desitjable: demanar les preguntes quan el vídeo passa de la meitat, perquè
  // en acabar ja hi siguin (generar-les triga). **Mai bloqueja la reproducció**: no
  // s'espera, i si falla no es diu res aquí; el qüestionari ho tornarà a provar.
  useEffect(() => {
    if (refPrecarregat.current === id) return;
    if (durada <= 0 || tempsActual < durada / 2) return;
    refPrecarregat.current = id;
    precarregaQuestionari(id);
  }, [id, tempsActual, durada]);

  useEffect(() => {
    let viu = true;
    obteLlico(id)
      .then((llico) => viu && setResultat({ id, llico }))
      .catch((e: Error) => viu && setResultat({ id, error: e.message }));
    return () => {
      viu = false;
    };
  }, [id]);

  const duradaLlico = resultat?.llico?.durada ?? 0;

  useEffect(() => {
    if (!preparat || carregantSessio || refRepresa.current === id) return;
    refRepresa.current = id;
    const demanat = new URLSearchParams(window.location.search).get("t");
    const t = demanat === null ? Number.NaN : Number(demanat);
    if (Number.isFinite(t) && t >= 0) {
      saltaA(t);
      return;
    }
    const segon = segonGuardat(id);
    const final = refVideo.current?.duration || duradaLlico;
    if (segon > 0 && segon < final - 5) saltaA(segon);
  }, [preparat, carregantSessio, id, duradaLlico, saltaA, refVideo]);

  useEffect(() => {
    if (reproduint && !refReproduia.current) refUltimDesat.current = Date.now();
    if (!reproduint && refReproduia.current) desaSegon(id, refVideo.current?.currentTime ?? 0);
    refReproduia.current = reproduint;
  }, [reproduint, id, refVideo]);

  useEffect(() => {
    if (!reproduint || Date.now() - refUltimDesat.current < 5000) return;
    refUltimDesat.current = Date.now();
    desaSegon(id, tempsActual);
  }, [tempsActual, reproduint, id]);

  const teLlico = Boolean(resultat?.llico);
  useEffect(() => {
    const video = refVideo.current;
    if (!teLlico || !video) return;
    const alAcabar = () => marcaCompletat(id, video.duration);
    video.addEventListener("ended", alAcabar);
    return () => video.removeEventListener("ended", alAcabar);
  }, [teLlico, id, refVideo]);

  const alExplicarParaula = useCallback(
    (explicacio: Explicacio) => {
      if (seleccio?.mena !== "paraula") return;
      void desaParaulaConsultada({
        id_llico: id,
        segment: Number.parseInt(seleccio.clau, 10) || 0,
        paraula: seleccio.terme,
        explicacio,
      });
    },
    [seleccio, id],
  );

  const dades = resultat?.id === id ? resultat : null;
  const llico = dades?.llico ?? null;
  const error = dades?.error ?? null;

  // B-15b. Cada actualització del vídeo parteix de la posició real, sense
  // deixar cap cua pendent quan es pausa, es canvia de lliçó o es fa un salt.
  const segments = useMemo(
    () => llico && llico.origen !== "cataleg" ? llico.segments.map(preparaSegment) : [],
    [llico],
  );
  const { refVideo, reproduint } = control;
  useEffect(() => {
    const video = refVideo.current;
    if (!segments.length || !reproduint || !video || video.paused || video.seeking ||
        document.hidden || seleccio || questionariObert) return;
    void anticipaExplicacio(id, candidatsExplicacio(segments, tempsActual));
  }, [id, segments, tempsActual, reproduint, refVideo, seleccio, questionariObert]);

  if (error) {
    return (
      <>
        <Capcalera enrere />
        <main className="contenidor pagina">
          <div className="estat estat--error" role="alert">
            <h2>No s&apos;ha pogut obrir la lliçó</h2>
            <p>{error}</p>
            <div className="estat__accions">
              <button type="button" className="boto" onClick={() => window.location.reload()}>
                Torna-ho a provar
              </button>
              <Link href="/" className="boto boto--principal">
                Torna al catàleg
              </Link>
            </div>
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
            <div className="esquelet" style={{ aspectRatio: "16 / 9" }} />
            <div className="esquelet" style={{ height: 42 }} />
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
          <Reproductor control={control} fontMitja={llico.mitja_url} nomesAudio={llico.nomes_audio}>
            <Subtitols
              segments={llico.segments}
              control={control}
              alClicarParaula={alClicarParaula}
              alExplicarFrase={alExplicarFrase}
              clauParaulaActiva={seleccio?.mena === "paraula" ? seleccio.clau : null}
              clauFraseActiva={seleccio?.mena === "frase" ? seleccio.clau : null}
            />
          </Reproductor>

          {esBastida ? (
            <p className="avis-bastida">
              Aquesta lliçó és bastida de desenvolupament: els segments són text provisional, no
              una transcripció real. Se substituiran quan la canonada funcioni.
            </p>
          ) : null}

          <div className="accions-llico">
            <button
              type="button"
              className="boto boto--secundari"
              aria-expanded={plafoObert === "transcripcio"}
              aria-controls="plafo-transcripcio"
              onClick={() => alternaPlafo("transcripcio")}
            >
              {plafoObert === "transcripcio" ? "Amaga la transcripció" : "Mostra la transcripció"}
            </button>
            <button
              type="button"
              className="boto boto--secundari"
              aria-expanded={plafoObert === "fitxa"}
              aria-controls="plafo-fitxa"
              onClick={() => alternaPlafo("fitxa")}
            >
              {plafoObert === "fitxa" ? "Amaga la fitxa" : "Mostra la fitxa"}
            </button>
            {/* C-17. En acabar el vídeo s'obre sol; el botó hi és per poder-hi
                arribar sense esperar-se, que és el que cal a la demo. */}
            <button
              type="button"
              className="boto boto--secundari"
              onClick={() => {
                pausa();
                obreQuestionari("boto");
              }}
            >
              Fes el qüestionari
            </button>
            <button
              type="button"
              className="boto boto--secundari"
              aria-expanded={plafoObert === "resum"}
              aria-controls="plafo-resum"
              onClick={() => alternaPlafo("resum")}
            >
              {plafoObert === "resum" ? "Amaga el resum" : "Mostra el resum"}
            </button>
          </div>

          {/* El contenidor hi és sempre perquè `aria-controls` apunti a alguna cosa;
              la transcripció, en canvi, es desmunta en tancar-se. En tornar-la a obrir
              es munta de nou amb el seguiment encès i A-3 la porta sola a la frase que
              sona ara, en comptes de quedar-se al principi. */}
          <div id="plafo-transcripcio" hidden={plafoObert !== "transcripcio"}>
            {plafoObert === "transcripcio" ? (
              <Transcripcio
                segments={llico.segments}
                tempsActual={control.tempsActual}
                alSaltar={control.saltaA}
                alClicarParaula={alClicarParaula}
                alExplicarFrase={alExplicarFrase}
                clauParaulaActiva={seleccio?.mena === "paraula" ? seleccio.clau : null}
                clauFraseActiva={seleccio?.mena === "frase" ? seleccio.clau : null}
              />
            ) : null}
          </div>

          <div id="plafo-fitxa" hidden={plafoObert !== "fitxa"}>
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

          {/* R-1. A diferència de la transcripció, el plafó del resum **no es desmunta**
              en tancar-se: si es desmuntés, tancar-lo i tornar-lo a obrir perdria el
              text i pagaria una altra crida a ALIA. Queda muntat i només se li diu si
              està obert; ell no demana res fins a la primera obertura. La `key` amb
              l'identificador el descarta en canviar de lliçó. */}
          <div id="plafo-resum" hidden={plafoObert !== "resum"}>
            <PlafoResum key={llico.id} idLlico={llico.id} actiu={plafoObert === "resum"} />
          </div>
        </div>
      </main>

      {/* Capa flotant: la targeta no pot desplaçar ni el vídeo ni la transcripció. */}
      {seleccio && !questionariObert ? (
        <TargetaExplicacio
          key={seleccio.numero}
          mena={seleccio.mena}
          terme={seleccio.terme}
          frase={seleccio.frase}
          idLlico={llico.id}
          indexSegment={seleccio.index}
          alTancar={tancaTargeta}
          alContinuar={continuaVideo}
          alExplicar={alExplicarParaula}
        />
      ) : null}

      {/* C-17: les 3 preguntes del final. Capa flotant, com la targeta. */}
      {questionariObert ? (
        <Questionari
          idLlico={llico.id}
          motiu={questionariObert.motiu}
          alTancar={tancaQuestionari}
        />
      ) : null}
    </>
  );
}

export default function Pagina(props: PageProps<"/llico/[id]">) {
  return (
    <RequereixSessio>
      <PaginaLlico {...props} />
    </RequereixSessio>
  );
}
