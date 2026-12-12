"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { obteResum, type Resum } from "@/lib/resum";

interface Props {
  idLlico: string;
  /**
   * Si el plafó està obert. El resum **no es demana fins que val la pena**: mentre
   * això sigui fals, aquí no es paga cap crida.
   *
   * El component no es desmunta en tancar-se (el contenidor porta `hidden`), així que
   * tornar-lo a obrir ensenya el mateix text sense tornar a demanar res.
   */
  actiu: boolean;
}

type Estat =
  | { fase: "carregant" }
  | { fase: "llest"; resum: Resum }
  | { fase: "error"; missatge: string };

const FALLADA = "No s'ha pogut carregar el resum d'aquesta lliçó.";

/** R-1: de què va la lliçó, en text, a partir de la transcripció. */
export function PlafoResum({ idLlico, actiu }: Props) {
  const [estat, setEstat] = useState<Estat>({ fase: "carregant" });
  const refDemanat = useRef(false);

  const demana = useCallback(() => {
    obteResum(idLlico)
      .then((resum) => setEstat({ fase: "llest", resum }))
      .catch((error: Error) => {
        setEstat({ fase: "error", missatge: error.message || FALLADA });
      });
  }, [idLlico]);

  // La pàgina crea una instància per lliçó. Tancar el plafó conserva la petició.
  useEffect(() => {
    if (!actiu || refDemanat.current) return;
    refDemanat.current = true;
    demana();
  }, [actiu, demana]);

  function tornaHoAProvar() {
    setEstat({ fase: "carregant" });
    demana();
  }

  return (
    <section className="plafo resum" aria-labelledby="titol-resum">
      <div>
        <h2 className="plafo__titol" id="titol-resum">Resum</h2>

        {actiu && estat.fase === "carregant" ? <EsqueletResum /> : null}

        {estat.fase === "error" ? (
          <div className="resum__fallada" role="alert">
            <strong>{estat.missatge}</strong>
            <button type="button" className="boto" onClick={tornaHoAProvar}>
              Torna-ho a provar
            </button>
          </div>
        ) : null}

        <div aria-live="polite">
          {estat.fase === "llest" ? <p className="resum__text">{estat.resum.resum}</p> : null}
        </div>
      </div>

      {estat.fase === "llest" && estat.resum.punts.length > 0 ? (
        <div className="resum__idees">
          <h3 className="plafo__titol">Idees clau</h3>
          <ul className="resum__punts">
            {estat.resum.punts.map((punt) => <li key={punt}>{punt}</li>)}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function EsqueletResum() {
  return (
    <div className="resum__esquelet" aria-busy="true" aria-label="Carregant el resum">
      <div className="esquelet esquelet--linia" />
      <div className="esquelet esquelet--linia" />
      <div className="esquelet esquelet--linia esquelet--curta" />
    </div>
  );
}
