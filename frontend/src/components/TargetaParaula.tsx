"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Explicacio } from "@/lib/api";
import { obteExplicacio } from "@/lib/explicacions";

interface Props {
  paraula: string;
  /** Frase sencera del segment: l'explicació s'hi ha de sustentar. */
  frase: string;
  idLlico: string;
  /** Tanca la targeta **sense** tocar el vídeo. */
  alTancar: () => void;
  /** Tanca i reprèn la reproducció. Només des del botó explícit. */
  alContinuar: () => void;
}

type Estat =
  | { fase: "carregant" }
  | { fase: "llesta"; explicacio: Explicacio }
  | { fase: "error"; missatge: string };

/**
 * La targeta d'A-5. Arriba sempre amb esquelet i s'omple després (CLAUDE.md §4.2):
 * qui la munta ja ha pausat el vídeo abans de renderitzar-la.
 *
 * El pare la remunta amb una `key` nova a cada paraula, així una resposta lenta
 * d'una petició vella no pot sobreescriure'n una de nova: quan arriba, el component
 * que la va demanar ja no existeix.
 */
export function TargetaParaula({ paraula, frase, idLlico, alTancar, alContinuar }: Props) {
  const [estat, setEstat] = useState<Estat>({ fase: "carregant" });
  const [intent, setIntent] = useState(0);
  const refCaixa = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let viu = true;

    obteExplicacio(paraula, frase, idLlico)
      .then((explicacio) => {
        if (viu) setEstat({ fase: "llesta", explicacio });
      })
      .catch(() => {
        if (viu) {
          setEstat({
            fase: "error",
            missatge: "No s'ha pogut carregar l'explicació d'aquesta paraula.",
          });
        }
      });

    return () => {
      viu = false;
    };
  }, [paraula, frase, idLlico, intent]);

  useEffect(() => {
    refCaixa.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    const alPremer = (event: KeyboardEvent) => {
      if (event.key === "Escape") alTancar();
    };
    // Clicar fora tanca, però no reprèn: només ho fa el botó «Continua el vídeo».
    // Ignorem els clics sobre una altra paraula, que el seu propi gestor ja recull.
    const alApuntar = (event: PointerEvent) => {
      const diana = event.target;
      if (!(diana instanceof Node)) return;
      if (refCaixa.current?.contains(diana)) return;
      if (diana instanceof Element && diana.closest("[data-paraula]")) return;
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
  // en «carregant» i el pare el remunta amb una `key` nova a cada paraula.
  const tornaHoAProvar = useCallback(() => {
    setEstat({ fase: "carregant" });
    setIntent((n) => n + 1);
  }, []);

  return (
    <div
      ref={refCaixa}
      className="targeta-paraula"
      role="dialog"
      aria-label={`Explicació de ${paraula}`}
      tabIndex={-1}
    >
      <div className="targeta-paraula__capcalera">
        <div className="targeta-paraula__titol">
          <span className="targeta-paraula__etiqueta">Paraula</span>
          <strong>{paraula}</strong>
        </div>
        <button
          type="button"
          className="targeta-paraula__tanca"
          onClick={alTancar}
          aria-label="Tanca l'explicació"
        >
          ✕
        </button>
      </div>

      <div className="targeta-paraula__cos">
        {estat.fase === "carregant" ? <EsqueletExplicacio /> : null}

        {estat.fase === "error" ? (
          <div className="targeta-paraula__fallada" role="alert">
            <strong>{estat.missatge}</strong>
            <p>Pot ser cosa de la connexió o del servei. El vídeo segueix en pausa.</p>
            <button type="button" className="boto" onClick={tornaHoAProvar}>
              Torna-ho a provar
            </button>
          </div>
        ) : null}

        {estat.fase === "llesta" ? <ContingutExplicacio explicacio={estat.explicacio} /> : null}
      </div>

      <div className="targeta-paraula__peu">
        <button type="button" className="boto boto--principal" onClick={alContinuar}>
          Continua el vídeo
        </button>
      </div>
    </div>
  );
}

function EsqueletExplicacio() {
  return (
    <div className="explicacio" aria-busy="true" aria-label="Carregant l'explicació">
      {["Què vol dir", "Què vol dir aquí", "Sinònim fàcil"].map((titol, i) => (
        <div key={titol} className="explicacio__bloc">
          <p className="explicacio__clau">{titol}</p>
          <div className="esquelet esquelet--linia" />
          {i < 2 ? <div className="esquelet esquelet--linia esquelet--curta" /> : null}
        </div>
      ))}
    </div>
  );
}

function ContingutExplicacio({ explicacio }: { explicacio: Explicacio }) {
  return (
    <div className="explicacio">
      <div className="explicacio__bloc">
        <p className="explicacio__clau">Què vol dir</p>
        <p className="explicacio__valor">{explicacio.que_vol_dir}</p>
      </div>

      <div className="explicacio__bloc">
        <p className="explicacio__clau">Què vol dir aquí</p>
        <p className="explicacio__valor">{explicacio.que_vol_dir_aqui}</p>
      </div>

      {/* `sinonim_facil` i `cita` poden no arribar: llavors el bloc no existeix. */}
      {explicacio.sinonim_facil ? (
        <div className="explicacio__bloc">
          <p className="explicacio__clau">Sinònim fàcil</p>
          <p className="explicacio__valor explicacio__valor--destacat">{explicacio.sinonim_facil}</p>
        </div>
      ) : null}

      {explicacio.cita ? (
        <blockquote className="explicacio__cita">{explicacio.cita}</blockquote>
      ) : null}
    </div>
  );
}
