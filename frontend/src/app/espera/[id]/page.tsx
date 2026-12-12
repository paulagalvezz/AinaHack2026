"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useRef, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { ErrorApi, obteEstatFeina, type EstatFeina } from "@/lib/api";
import { formataTemps } from "@/lib/temps";
import { RequereixSessio } from "@/components/RequereixSessio";

/**
 * B-14 · preparació amb fases i transcripció real en curs.
 *
 * Sondeja l'estat de la feina cada dos segons i diu on som. Les tasques de fons
 * moren amb el procés, així que no hi ha res a escoltar: el sondeig és menys elegant
 * i no es trenca mai (CLAUDE.md §6, fricció 3).
 *
 * Des de B-15a la feina acaba amb la lliçó muntada, així que quan arriba `id_llico`
 * aquesta pantalla ja no és el final del camí: porta l'usuari a `/llico/<id>`, que és
 * on hi ha la transcripció sincronitzada i el clic a la paraula. Si la lliçó no s'ha
 * pogut fer, es queda aquí i ho diu, amb el vídeo reproduïble igualment.
 */
const INTERVAL_SONDEIG_MS = 2000;

const ACABATS = new Set(["enllestida", "fallada"]);
const FASES = [
  { id: "descarregant", titol: "Descarregant", detall: "Portem el vídeo fins aquí" },
  { id: "escoltant", titol: "Escoltant", detall: "La veu es converteix en text" },
  { id: "entenent", titol: "Entenent", detall: "Unim les frases i els seus temps" },
  { id: "preparant", titol: "Preparant", detall: "Deixem la lliçó a punt" },
];

function introduccio(feina: EstatFeina | null, errorXarxa: string | null): string {
  if (feina === null && errorXarxa !== null) {
    return "No hem pogut saber en quin punt és aquesta preparació.";
  }
  if (feina?.estat === "enllestida") {
    return feina.id_llico
      ? "Ja tenim la transcripció. T'obrim la lliçó."
      : "El mitjà ja és al servidor i es pot reproduir des d'aquí.";
  }
  if (feina?.estat === "fallada") {
    return "Aquesta vegada no ha anat bé. Tens els dos camins oberts per tornar-ho a provar.";
  }
  if (feina?.estat === "encuada") return "El teu vídeo espera el seu torn. Pots deixar aquesta pàgina oberta i veure com avança.";
  if (feina?.estat === "escoltant" || feina?.estat === "transcrivint") return "Estem escoltant el vídeo. Cada frase transcrita apareixerà aquí, amb el seu temps.";
  if (feina?.estat === "entenent") return "Estem unint les frases i els seus temps per preparar la transcripció sincronitzada.";
  if (feina?.estat === "preparant") return "La transcripció ja està escrita. Estem desant la lliçó perquè la puguis explorar.";
  return feina?.origen === "fitxer" ? "Estem rebent i comprovant el fitxer que has pujat." : "Estem anant a buscar el vídeo. Després n'escoltarem les frases.";
}

function PaginaEspera({ params }: PageProps<"/espera/[id]">) {
  const { id } = use(params);
  const encaminador = useRouter();
  const [feina, setFeina] = useState<EstatFeina | null>(null);
  const [errorXarxa, setErrorXarxa] = useState<string | null>(null);
  const [consultaAturada, setConsultaAturada] = useState(false);
  const llista = useRef<HTMLOListElement>(null);
  const segueixFinal = useRef(true);

  useEffect(() => {
    if (llista.current && segueixFinal.current) llista.current.scrollTop = llista.current.scrollHeight;
  }, [feina?.segments_parcials?.length]);

  useEffect(() => {
    // El següent sondeig es programa després de respondre: mai se solapen.
    let viu = true;
    const peticio = new AbortController();
    let acabat = false;
    let temporitzador: ReturnType<typeof setTimeout> | undefined;

    async function sondeja() {
      try {
        const resposta = await obteEstatFeina(id, peticio.signal);
        if (!viu) return;
        setErrorXarxa(null);
        setFeina(resposta);
        if (ACABATS.has(resposta.estat)) acabat = true;
      } catch (error) {
        if (!viu) return;
        // Una feina que no existeix no apareixerà per molt que hi insistim; un tall
        // de xarxa, en canvi, es pot arreglar sol i val la pena seguir provant-ho.
        if (error instanceof ErrorApi && error.codi === 404) {
          acabat = true;
          setConsultaAturada(true);
        }
        setErrorXarxa(
          error instanceof Error
            ? error.message
            : "No s'ha pogut consultar com va la preparació.",
        );
      } finally {
        if (viu && !acabat) temporitzador = setTimeout(sondeja, INTERVAL_SONDEIG_MS);
      }
    }

    temporitzador = setTimeout(sondeja, 0);

    return () => {
      viu = false;
      peticio.abort();
      clearTimeout(temporitzador);
    };
  }, [id]);

  // La lliçó és el producte: quan existeix, aquí no s'hi fa res més. `replace` i no
  // `push` perquè el botó d'enrere torni al formulari i no a una espera ja acabada.
  const idLlico = feina?.estat === "enllestida" ? feina.id_llico : null;
  useEffect(() => {
    if (idLlico) encaminador.replace(`/llico/${encodeURIComponent(idLlico)}`);
  }, [idLlico, encaminador]);

  const fallada = feina?.estat === "fallada";
  const enllestida = feina?.estat === "enllestida" && !idLlico;
  const obrint = idLlico !== null;
  const treballant = feina !== null && !fallada && !enllestida && !obrint;

  return (
    <>
      <Capcalera enrere videoPropi={false} />
      <main className="contenidor pagina pagina-espera">
        <div className="encapcalament">
          <h1>
            {enllestida || obrint
              ? "Ja el tenim"
              : fallada || (feina === null && errorXarxa !== null)
                ? "El teu vídeo"
                : "Preparant el teu vídeo"}
          </h1>
          <p>{introduccio(feina, errorXarxa)}</p>
        </div>

        {obrint && idLlico ? (
          <div className="espera">
            <p className="espera__pas">
              <span className="espera__punt" aria-hidden="true" />
              Obrint la lliçó…
            </p>
            {/* Si la navegació automàtica falla, l'enllaç hi és igualment. */}
            <p className="espera__accions">
              <Link
                href={`/llico/${encodeURIComponent(idLlico)}`}
                className="boto boto--principal"
              >
                Comença la lliçó
              </Link>
            </p>
          </div>
        ) : null}

        {feina === null && errorXarxa === null ? (
          <div className="espera">
            <p className="espera__pas">Consultant com va…</p>
          </div>
        ) : null}

        {errorXarxa !== null && feina === null ? (
          <div className="estat estat--error">
            <h2>No hem pogut consultar la preparació</h2>
            <p>{errorXarxa}</p>
            <p className="espera__accions">
              <Link href="/el-teu-video" className="boto">
                Torna-ho a provar
              </Link>
            </p>
          </div>
        ) : null}

        {(treballant || obrint) && feina !== null ? (
          <section className="espera espera--progres" aria-labelledby="estat-preparacio">
            <div className="espera__resum">
              <span className="espera__etiqueta">DEL TEU VÍDEO A UNA LLIÇÓ</span>
              <h2 className="espera__pas" id="estat-preparacio" role="status">
                <span className="espera__punt" aria-hidden="true" />
                {feina.pas}
              </h2>
              <p className="espera__detall">{feina.titol ?? feina.referencia}</p>
              {feina.estat === "encuada" ? <p className="espera__nota">Hi ha altres vídeos en preparació. El teu començarà quan hi hagi un lloc lliure.</p> : null}
              <ol className="espera__fases" aria-label="Fases de preparació">
                {FASES.map((fase, index) => {
                  const feta = feina.fases_completades?.includes(fase.id);
                  const actual = feina.estat === fase.id || (fase.id === "escoltant" && feina.estat === "transcrivint");
                  return <li key={fase.id} className={`espera__fase${feta ? " espera__fase--feta" : ""}${actual ? " espera__fase--actual" : ""}`} aria-current={actual ? "step" : undefined}>
                    <span className="espera__numero" aria-hidden="true">{feta ? "✓" : index + 1}</span>
                    <div><strong>{fase.id === "descarregant" && feina.origen === "fitxer" ? "Rebent el fitxer" : fase.titol}</strong><span>{feta ? "Completat" : fase.detall}</span></div>
                  </li>;
                })}
              </ol>
            </div>
            <section className="espera__transcripcio" aria-labelledby="titol-transcripcio">
              <div className="espera__transcripcio-cap"><h2 id="titol-transcripcio">Transcripció</h2><span>{feina.estat === "encuada" ? "PENDENT" : obrint ? "COMPLETADA" : "EN CURS"}</span></div>
              <p className="espera__nota" role="status">{feina.trossos_total > 0 ? `${feina.trossos_fets} de ${feina.trossos_total} fragments escoltats` : "Les frases apareixeran aquí a mesura que les escoltem."}</p>
              {feina.trossos_total > 0 ? <progress className="espera__progres" value={feina.trossos_fets} max={feina.trossos_total} aria-label="Fragments transcrits" /> : null}
              {(feina.segments_parcials?.length ?? 0) > 0 ? <ol ref={llista} onScroll={(event) => { const element = event.currentTarget; segueixFinal.current = element.scrollHeight - element.scrollTop - element.clientHeight < 48; }} className="espera__linies" aria-label="Transcripció parcial" aria-live="polite" aria-relevant="additions">
                {feina.segments_parcials.map((segment) => <li key={`${segment.inici}-${segment.fi}`}><time>{formataTemps(segment.inici)}</time><p>{segment.text}</p></li>)}
              </ol> : <div className="espera__buit"><span aria-hidden="true">“</span><p>{feina.estat === "encuada" ? "Cada vídeo té el seu torn." : "Primer escoltem. Després, podràs explorar cada paraula."}</p></div>}
              <p className="espera__nota">És una transcripció en curs; les frases es poden unir quan acabem.</p>
            </section>
            {errorXarxa ? <p className="espera__avis" role="alert">{errorXarxa} {consultaAturada ? "La consulta s’ha aturat. Torna al formulari per començar una altra preparació." : "Ho tornarem a consultar automàticament."}</p> : null}
            <p className="espera__accions espera__alternatives"><Link href="/el-teu-video" className="boto">Porta un enllaç o un fitxer</Link><Link href="/" className="boto">Explora el catàleg</Link></p>
          </section>
        ) : null}

        {fallada && feina !== null ? (
          <div className="estat estat--error">
            <h2>No ha pogut ser</h2>
            {/* El missatge ja ve en català del backend: aquí no se n'inventa cap. */}
            <p>{feina.error?.missatge ?? "No s'ha pogut preparar aquest vídeo."}</p>
            <p className="espera__accions">
              <Link href="/el-teu-video" className="boto boto--principal">
                Prova amb un altre o puja el fitxer
              </Link>
              <Link href="/" className="boto">
                Tornar al catàleg
              </Link>
            </p>
          </div>
        ) : null}

        {enllestida && feina !== null ? (
          <div className="espera espera--llesta">
            <p className="espera__pas espera__pas--llest">{feina.pas}</p>
            <p className="espera__detall">
              <strong>{feina.titol ?? feina.referencia}</strong>
              {feina.durada ? ` · ${formataTemps(feina.durada)}` : null}
            </p>
            {feina.mitja_url ? (
              <video
                className="espera__mitja"
                src={feina.mitja_url}
                controls
                preload="metadata"
              />
            ) : null}
            {/* Honestedat: el mitjà hi és, la lliçó no s'ha pogut fer. El motiu
                ja ve en català del backend, dins de `pas`. */}
            <p className="espera__nota">{feina.pas}</p>
            <p className="espera__accions">
              <Link href="/el-teu-video" className="boto">
                Portar-ne un altre
              </Link>
              <Link href="/" className="boto">
                Tornar al catàleg
              </Link>
            </p>
          </div>
        ) : null}
      </main>
    </>
  );
}

export default function Pagina(props: PageProps<"/espera/[id]">) {
  return (
    <RequereixSessio>
      <PaginaEspera {...props} />
    </RequereixSessio>
  );
}
