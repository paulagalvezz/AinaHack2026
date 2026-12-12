"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { TargetaLlico } from "@/components/TargetaLlico";
import { obteCataleg, type ResumLlico } from "@/lib/api";
import { estatLlico } from "@/lib/progres";
import { useSessio } from "@/lib/sessio";
import { RequereixSessio } from "@/components/RequereixSessio";

function PaginaCataleg() {
  const [llicons, setLlicons] = useState<ResumLlico[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // estatLlico() llegeix fora de React: això torna a pintar la graella quan canvia la sessió o el resum.
  useSessio();

  useEffect(() => {
    let viu = true;
    obteCataleg()
      .then((dades) => viu && setLlicons(dades))
      .catch((e: Error) => viu && setError(e.message));
    return () => {
      viu = false;
    };
  }, []);

  return (
    <>
      <Capcalera />
      <main className="contenidor pagina">
        <div className="encapcalament encapcalament--amb-accio">
          <div>
            <h1>Catàleg</h1>
            <p>
              Tria un vídeo i mira&apos;l amb la transcripció al costat. Clica qualsevol paraula que no
              entenguis i t&apos;explicarem què vol dir just aquí.
            </p>
          </div>
          <div className="accions-cataleg">
            <Link href="/mapa" className="boto" prefetch={false}>
              Mapa del projecte
            </Link>
            <Link href="/el-teu-video" className="boto boto--principal">
              Porta el teu vídeo
            </Link>
          </div>
        </div>

        {error ? (
          <div className="estat estat--error" role="alert">
            <h2>No s&apos;ha pogut carregar el catàleg</h2>
            <p>{error}</p>
            <button type="button" className="boto boto--principal" onClick={() => window.location.reload()}>
              Torna-ho a provar
            </button>
          </div>
        ) : llicons === null ? (
          <div className="graella" aria-busy="true" aria-label="Carregant el catàleg">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="esquelet esquelet--targeta" />
            ))}
          </div>
        ) : llicons.length === 0 ? (
          <div className="estat">
            <h2>El catàleg encara és buit</h2>
            <p>Quan la canonada hagi processat els vídeos, apareixeran aquí.</p>
          </div>
        ) : (
          <div className="graella">
            {llicons.map((llico) => (
              <TargetaLlico key={llico.id} llico={llico} estat={estatLlico(llico.id)} />
            ))}
          </div>
        )}
      </main>
    </>
  );
}

export default function Pagina() {
  return (
    <RequereixSessio>
      <PaginaCataleg />
    </RequereixSessio>
  );
}
