"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { ErrorApi, obteEstatFeina, type EstatFeina } from "@/lib/api";
import { formataTemps } from "@/lib/temps";
import { RequereixSessio } from "@/components/RequereixSessio";

/**
 * B-12 · pantalla d'espera **mínima**.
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
  const que =
    feina?.origen === "fitxer"
      ? "Estem comprovant i convertint el fitxer que has pujat."
      : "Estem anant a buscar el vídeo i deixant-lo a punt.";
  return `${que} No cal que tanquis aquesta pàgina.`;
}

function PaginaEspera({ params }: PageProps<"/espera/[id]">) {
  const { id } = use(params);
  const encaminador = useRouter();
  const [feina, setFeina] = useState<EstatFeina | null>(null);
  const [errorXarxa, setErrorXarxa] = useState<string | null>(null);

  useEffect(() => {
    // React en desenvolupament munta dues vegades: la bandera i el `clearInterval`
    // fan que el sondeig de la primera passada no deixi rastre.
    let viu = true;
    let acabat = false;

    async function sondeja() {
      try {
        const resposta = await obteEstatFeina(id);
        if (!viu) return;
        setErrorXarxa(null);
        setFeina(resposta);
        if (ACABATS.has(resposta.estat)) acabat = true;
      } catch (error) {
        if (!viu) return;
        // Una feina que no existeix no apareixerà per molt que hi insistim; un tall
        // de xarxa, en canvi, es pot arreglar sol i val la pena seguir provant-ho.
        if (error instanceof ErrorApi && error.codi === 404) acabat = true;
        setErrorXarxa(
          error instanceof Error
            ? error.message
            : "No s'ha pogut consultar com va la preparació.",
        );
      }
    }

    void sondeja();
    const temporitzador = setInterval(() => {
      // Una feina acabada ja no canvia: deixem de preguntar-ho.
      if (acabat) {
        clearInterval(temporitzador);
        return;
      }
      void sondeja();
    }, INTERVAL_SONDEIG_MS);

    return () => {
      viu = false;
      clearInterval(temporitzador);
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
      <main className="contenidor pagina">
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

        {treballant && feina !== null ? (
          <div className="espera">
            <p className="espera__pas">
              <span className="espera__punt" aria-hidden="true" />
              {feina.pas}
            </p>
            <p className="espera__detall" role="status">
              {feina.referencia}
            </p>
          </div>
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
