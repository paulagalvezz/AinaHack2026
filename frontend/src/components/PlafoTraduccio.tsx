"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { obteIdiomesOrdenats, obteTraduccio, type IdiomaTraduccio, type Traduccio } from "@/lib/traduccio";
import { canviaIdioma as desaIdioma, useIdioma } from "@/lib/useIdioma";
import estils from "./PlafoTraduccio.module.css";

type Idiomes =
  | { fase: "carregant" }
  | { fase: "error"; missatge: string }
  | { fase: "llest"; idiomes: IdiomaTraduccio[] };

type Resultat = { fase: "carregant" } | { fase: "error"; missatge: string } | { fase: "llest"; dades: Traduccio };

/** No es demana cap traducció fins a l'activació; les respostes queden separades per lliçó i idioma. */
export function useTraduccio(idLlico: string, actiu: boolean) {
  const [estat, setEstat] = useState<Idiomes>({ fase: "carregant" });
  const [resultats, setResultats] = useState<Record<string, Resultat>>({});
  const refIdiomesDemanats = useRef(false);
  const refTraduccionsDemanades = useRef(new Set<string>());
  const idioma = useIdioma();
  const clau = JSON.stringify([idLlico, idioma]);

  const carregaIdiomes = useCallback(() => {
    obteIdiomesOrdenats().then((idiomes) => {
      setEstat({ fase: "llest", idiomes });
    }).catch((error: Error) => setEstat({ fase: "error", missatge: error.message }));
  }, []);

  useEffect(() => {
    if (!actiu || refIdiomesDemanats.current) return;
    refIdiomesDemanats.current = true;
    carregaIdiomes();
  }, [actiu, carregaIdiomes]);

  const demana = useCallback((reintenta = false) => {
    if (!idioma || (!reintenta && refTraduccionsDemanades.current.has(clau))) return;
    refTraduccionsDemanades.current.add(clau);
    obteTraduccio(idLlico, idioma)
      .then((dades) => setResultats((actuals) => ({ ...actuals, [clau]: { fase: "llest", dades } })))
      .catch((error: Error) => setResultats((actuals) => ({ ...actuals, [clau]: { fase: "error", missatge: error.message } })));
  }, [idLlico, idioma, clau]);

  useEffect(() => {
    if (actiu) demana();
  }, [actiu, demana]);

  const resultat = resultats[clau] ?? { fase: "carregant" };
  return {
    estat,
    idioma,
    resultat,
    segments: actiu && resultat.fase === "llest" ? resultat.dades.segments : undefined,
    canviaIdioma: (nou: string) => {
      desaIdioma(nou).catch((error: Error) =>
        setResultats((actuals) => ({ ...actuals, [clau]: { fase: "error", missatge: error.message } })));
    },
    reintentaIdiomes: () => {
      setEstat({ fase: "carregant" });
      carregaIdiomes();
    },
    reintentaTraduccio: () => {
      setResultats((actuals) => ({ ...actuals, [clau]: { fase: "carregant" } }));
      demana(true);
    },
  };
}

export function PlafoTraduccio({ control }: { control: ReturnType<typeof useTraduccio> }) {
  const { estat, resultat, idioma, canviaIdioma, reintentaIdiomes, reintentaTraduccio } = control;
  return (
    <section className="plafo" aria-labelledby="titol-traduccio">
      <div className={estils.capcalera}>
        <h2 className="plafo__titol" id="titol-traduccio">Subtítols traduïts</h2>
        {estat.fase === "llest" ? (
          <label className={estils.selector}>
            Idioma de la traducció
            <select value={idioma} onChange={(event) => canviaIdioma(event.target.value)}>
              {estat.idiomes.map(({ codi, nom }) => <option key={codi} value={codi}>{nom}</option>)}
            </select>
          </label>
        ) : null}
      </div>
      {estat.fase === "carregant" ? <p role="status">Carregant els idiomes…</p> : null}
      {estat.fase === "error" ? <Fallada missatge={estat.missatge} alReintentar={reintentaIdiomes} /> : null}
      {estat.fase === "llest" ? <div aria-live="polite" aria-busy={resultat.fase === "carregant"}>
        {resultat.fase === "carregant" ? <p role="status">Traduint la transcripció completa… Pot trigar uns instants.</p> : null}
        {resultat.fase === "error" ? <Fallada missatge={resultat.missatge} alReintentar={reintentaTraduccio} /> : null}
        {resultat.fase === "llest" ? <p>La traducció es mostra dins del vídeo, sota el subtítol en català.</p> : null}
      </div> : null}
    </section>
  );
}

function Fallada({ missatge, alReintentar }: { missatge: string; alReintentar: () => void }) {
  return <div role="alert" className={estils.error}>
    <p>{missatge}</p>
    <button className="boto" type="button" onClick={alReintentar}>Torna-ho a provar</button>
  </div>;
}
