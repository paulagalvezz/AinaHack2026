"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Explicacio } from "@/lib/api";
import { obteExplicacio, obteExplicacioFrase } from "@/lib/explicacions";
import { tradueixText } from "@/lib/traduccio";
import { useIdioma } from "@/lib/useIdioma";

import { useIdiomes } from "./SelectorIdioma";

import { SoFrase } from "./SoFrase";
import { SoParaula } from "./SoParaula";

/** Què s'està explicant: una paraula (A-5) o la frase sencera (A-7). */
export type MenaExplicacio = "paraula" | "frase";

interface Props {
  mena: MenaExplicacio;
  /** La paraula clicada, o la frase sencera si `mena` és «frase». */
  terme: string;
  /** Frase sencera del segment: l'explicació s'hi ha de sustentar. */
  frase: string;
  idLlico: string;
  /** Posició del segment dins de la lliçó. Només hi és quan `mena` és «frase» (A-10). */
  indexSegment?: number;
  /** Tanca la targeta **sense** tocar el vídeo. */
  alTancar: () => void;
  /** Tanca i reprèn la reproducció. Només des del botó explícit. */
  alContinuar: () => void;
  alExplicar?: (explicacio: Explicacio, traduccio?: string) => void;
}

type EstatTraduccio =
  | { fase: "carregant"; idioma: string }
  | { fase: "llesta"; idioma: string; terme: string | null; text: string }
  | { fase: "error"; idioma: string; missatge: string };

type Estat =
  | { fase: "carregant" }
  | { fase: "llesta"; explicacio: Explicacio }
  | { fase: "error"; missatge: string };

/**
 * Els tres blocs del contracte `Explicacio` no canvien d'estructura entre A-5 i A-7,
 * però sí de sentit, i per això canvien d'etiqueta.
 *
 * Per a una frase, «què vol dir aquí» no vol dir res —la frase *és* el context—, així
 * que el segon bloc explica què la fa difícil, i el tercer, en comptes d'un sinònim,
 * assenyala la paraula que val la pena clicar després.
 */
const ETIQUETES: Record<MenaExplicacio, { capcalera: string; blocs: [string, string, string] }> = {
  paraula: {
    capcalera: "Paraula",
    blocs: ["Què vol dir", "Què vol dir aquí", "Sinònim fàcil"],
  },
  frase: {
    capcalera: "Frase",
    blocs: ["Què vol dir", "Què la fa difícil", "La paraula clau"],
  },
};

/**
 * La targeta d'A-5 i A-7. Arriba sempre amb esquelet i s'omple després (CLAUDE.md
 * §4.2): qui la munta ja ha pausat el vídeo abans de renderitzar-la.
 *
 * El pare la remunta amb una `key` nova a cada clic, així una resposta lenta d'una
 * petició vella no pot sobreescriure'n una de nova: quan arriba, el component que la
 * va demanar ja no existeix.
 */
export function TargetaExplicacio({
  mena,
  terme,
  frase,
  idLlico,
  indexSegment,
  alTancar,
  alContinuar,
  alExplicar,
}: Props) {
  const [estat, setEstat] = useState<Estat>({ fase: "carregant" });
  const [intent, setIntent] = useState(0);
  const refCaixa = useRef<HTMLDivElement>(null);
  const etiquetes = ETIQUETES[mena];
  const refAlExplicar = useRef(alExplicar);
  const idioma = useIdioma();
  const { idiomes } = useIdiomes();
  const [traduccio, setTraduccio] = useState<EstatTraduccio | null>(null);
  const nomIdioma = idiomes?.find((i) => i.codi === traduccio?.idioma)?.nom ?? traduccio?.idioma;

  useEffect(() => {
    refAlExplicar.current = alExplicar;
  }, [alExplicar]);

  const missatgeFallada = useMemo(
    () =>
      mena === "frase"
        ? "No s'ha pogut carregar l'explicació d'aquesta frase."
        : "No s'ha pogut carregar l'explicació d'aquesta paraula.",
    [mena],
  );

  useEffect(() => {
    let viu = true;

    const peticio =
      mena === "frase" ? obteExplicacioFrase(frase, idLlico) : obteExplicacio(terme, frase, idLlico);

    peticio
      .then((explicacio) => {
        if (!viu) return;
        setEstat({ fase: "llesta", explicacio });
        refAlExplicar.current?.(explicacio);
      })
      .catch(() => {
        if (viu) setEstat({ fase: "error", missatge: missatgeFallada });
      });

    return () => {
      viu = false;
    };
  }, [mena, terme, frase, idLlico, intent, missatgeFallada]);

  useEffect(() => {
    refCaixa.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    const alPremer = (event: KeyboardEvent) => {
      if (event.key === "Escape") alTancar();
    };
    // Clicar fora tanca, però no reprèn: només ho fa el botó «Continua el vídeo».
    // Ignorem els clics sobre una altra paraula o sobre un altre botó d'explicar la
    // frase, que els seus propis gestors ja recullen.
    const alApuntar = (event: PointerEvent) => {
      const diana = event.target;
      if (!(diana instanceof Node)) return;
      if (refCaixa.current?.contains(diana)) return;
      if (diana instanceof Element && diana.closest("[data-paraula], [data-explica-frase]")) return;
      alTancar();
    };

    document.addEventListener("keydown", alPremer);
    document.addEventListener("pointerdown", alApuntar);
    return () => {
      document.removeEventListener("keydown", alPremer);
      document.removeEventListener("pointerdown", alApuntar);
    };
  }, [alTancar]);

  // L'esquelet es torna a posar aquí, no dins de l'efecte: el component arrenca ja
  // en «carregant» i el pare el remunta amb una `key` nova a cada clic.
  const tornaHoAProvar = useCallback(() => {
    setEstat({ fase: "carregant" });
    setIntent((n) => n + 1);
  }, []);

  const tradueixExplicacio = useCallback(
    (explicacio: Explicacio) => {
      const desti = idioma;
      setTraduccio({ fase: "carregant", idioma: desti });
      const peticio =
        mena === "paraula"
          ? Promise.all([tradueixText(terme, desti), tradueixText(explicacio.que_vol_dir_aqui, desti)])
          : Promise.all([null, tradueixText(terme, desti)]);
      peticio
        .then(([traduitTerme, traduitText]) => {
          setTraduccio({ fase: "llesta", idioma: desti, terme: traduitTerme?.traduccio ?? null, text: traduitText.traduccio });
          if (traduitTerme) refAlExplicar.current?.(explicacio, traduitTerme.traduccio);
        })
        .catch((e: Error) => setTraduccio({ fase: "error", idioma: desti, missatge: e.message }));
    },
    [idioma, mena, terme],
  );

  return (
    <div
      ref={refCaixa}
      className="targeta-explicacio"
      role="dialog"
      aria-label={`Explicació de ${terme}`}
      tabIndex={-1}
    >
      <div className="targeta-explicacio__capcalera">
        <div className="targeta-explicacio__titol">
          <span className="targeta-explicacio__etiqueta">{etiquetes.capcalera}</span>
          <strong className={mena === "frase" ? "targeta-explicacio__terme--llarg" : undefined}>
            {terme}
          </strong>
        </div>
        <button
          type="button"
          className="targeta-explicacio__tanca"
          onClick={alTancar}
          aria-label="Tanca l'explicació"
        >
          ✕
        </button>
      </div>

      {/* El so va fora de l'estat de l'explicació: es demana a part i no l'espera. */}
      {mena === "paraula" ? <SoParaula paraula={terme} /> : null}
      {mena === "frase" && indexSegment !== undefined ? (
        <SoFrase idLlico={idLlico} indexSegment={indexSegment} />
      ) : null}

      <div className="targeta-explicacio__cos">
        {estat.fase === "carregant" ? <EsqueletExplicacio titols={etiquetes.blocs} /> : null}

        {estat.fase === "error" ? (
          <div className="targeta-explicacio__fallada" role="alert">
            <strong>{estat.missatge}</strong>
            <p>Pot ser cosa de la connexió o del servei. El vídeo segueix en pausa.</p>
            <button type="button" className="boto" onClick={tornaHoAProvar}>
              Torna-ho a provar
            </button>
          </div>
        ) : null}

        {estat.fase === "llesta" ? (
          <ContingutExplicacio explicacio={estat.explicacio} titols={etiquetes.blocs} />
        ) : null}

        {traduccio ? (
          <div className="explicacio__bloc targeta-explicacio__traduccio" aria-live="polite">
            <p className="explicacio__clau">Traducció ({nomIdioma})</p>
            {traduccio.fase === "carregant" ? (
              <div aria-busy="true" aria-label="Traduint">
                <div className="esquelet esquelet--linia" />
                <div className="esquelet esquelet--linia esquelet--curta" />
              </div>
            ) : null}
            {traduccio.fase === "llesta" ? (
              <>
                {traduccio.terme ? <p className="explicacio__valor explicacio__valor--destacat">{traduccio.terme}</p> : null}
                <p className="explicacio__valor">{traduccio.text}</p>
              </>
            ) : null}
            {traduccio.fase === "error" ? (
              <p className="explicacio__valor" role="alert">
                {traduccio.missatge}
              </p>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="targeta-explicacio__peu">
        {estat.fase === "llesta" &&
        (!traduccio || traduccio.fase === "error" || traduccio.idioma !== idioma) ? (
          <button type="button" className="boto" onClick={() => tradueixExplicacio(estat.explicacio)}>
            Tradueix
          </button>
        ) : null}
        <button type="button" className="boto boto--principal" onClick={alContinuar}>
          Continua el vídeo
        </button>
      </div>
    </div>
  );
}

function EsqueletExplicacio({ titols }: { titols: readonly string[] }) {
  return (
    <div className="explicacio" aria-busy="true" aria-label="Carregant l'explicació">
      {titols.map((titol, i) => (
        <div key={titol} className="explicacio__bloc">
          <p className="explicacio__clau">{titol}</p>
          <div className="esquelet esquelet--linia" />
          {i < 2 ? <div className="esquelet esquelet--linia esquelet--curta" /> : null}
        </div>
      ))}
    </div>
  );
}

function ContingutExplicacio({
  explicacio,
  titols,
}: {
  explicacio: Explicacio;
  titols: [string, string, string];
}) {
  return (
    <div className="explicacio">
      <div className="explicacio__bloc">
        <p className="explicacio__clau">{titols[0]}</p>
        <p className="explicacio__valor">{explicacio.que_vol_dir}</p>
      </div>

      <div className="explicacio__bloc">
        <p className="explicacio__clau">{titols[1]}</p>
        <p className="explicacio__valor">{explicacio.que_vol_dir_aqui}</p>
      </div>

      {/* `sinonim_facil` i `cita` poden no arribar: llavors el bloc no existeix. */}
      {explicacio.sinonim_facil ? (
        <div className="explicacio__bloc">
          <p className="explicacio__clau">{titols[2]}</p>
          <p className="explicacio__valor explicacio__valor--destacat">{explicacio.sinonim_facil}</p>
        </div>
      ) : null}

      {explicacio.cita ? (
        <blockquote className="explicacio__cita">{explicacio.cita}</blockquote>
      ) : null}
    </div>
  );
}
