"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Capcalera } from "@/components/Capcalera";
import { useSessio } from "@/lib/sessio";

export default function PaginaPerfil() {
  const { usuari, resum, carregant } = useSessio();
  const router = useRouter();

  useEffect(() => {
    if (!carregant && !usuari) router.replace("/entra?seguent=/perfil");
  }, [carregant, usuari, router]);

  if (!usuari || !resum) {
    return (
      <>
        <Capcalera />
        <main className="contenidor pagina">
          <div className="esquelet" style={{ height: 160 }} aria-busy="true" aria-label="Carregant el perfil" />
        </main>
      </>
    );
  }

  const completats = Object.values(resum.videos).filter((video) => video.estat === "completat").length;
  const xifres: [string, string | number][] = [
    ["XP", resum.xp],
    ["Nivell", resum.nivell],
    ["XP per al nivell següent", `${resum.xp} / ${resum.xp_seguent_nivell}`],
    ["Espurnes", resum.espurnes],
    ["Ratxa de dies", resum.ratxa],
    ["Paraules noves", resum.paraules_noves],
    ["Vídeos completats", completats],
  ];

  return (
    <>
      <Capcalera />
      <main className="contenidor pagina">
        <div className="encapcalament">
          <h1>Hola, {usuari.nom}</h1>
          <p>Aquest és el teu progrés fins ara.</p>
        </div>
        <section className="plafo">
          <div className="fitxa">
            {xifres.map(([clau, valor]) => (
              <div key={clau} className="fitxa__linia">
                <span className="fitxa__clau">{clau}</span>
                <span className="fitxa__valor">{valor}</span>
              </div>
            ))}
          </div>
        </section>
      </main>
    </>
  );
}
