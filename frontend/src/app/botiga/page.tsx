"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { bescanvia, obteBescanvis, obteBotiga, type Bescanvi, type Recompensa } from "@/lib/api";
import { useSessio } from "@/lib/sessio";

interface Dades {
  recompenses: Recompensa[];
  espurnes: number | null;
  historial: Bescanvi[];
}

function DialegBescanvi({
  recompensa,
  alTancar,
  alBescanviat,
}: {
  recompensa: Recompensa;
  alTancar: () => void;
  alBescanviat: () => void;
}) {
  const refDialeg = useRef<HTMLDivElement>(null);
  const [estat, setEstat] = useState<{ fase: "confirma" | "enviant" | "fet" | "error"; text?: string }>({
    fase: "confirma",
  });

  useEffect(() => {
    const anterior = document.activeElement as HTMLElement | null;
    refDialeg.current?.querySelector<HTMLElement>("button")?.focus();
    const alPremer = (event: KeyboardEvent) => {
      if (event.key === "Escape") alTancar();
      if (event.key !== "Tab" || !refDialeg.current) return;
      const focusables = [...refDialeg.current.querySelectorAll<HTMLElement>("button:not(:disabled), a")];
      const primer = focusables[0];
      const darrer = focusables[focusables.length - 1];
      if (event.shiftKey && document.activeElement === primer) {
        event.preventDefault();
        darrer?.focus();
      } else if (!event.shiftKey && document.activeElement === darrer) {
        event.preventDefault();
        primer?.focus();
      }
    };
    document.addEventListener("keydown", alPremer);
    return () => {
      document.removeEventListener("keydown", alPremer);
      anterior?.focus();
    };
  }, [alTancar]);

  useEffect(() => {
    if (estat.fase === "fet" || estat.fase === "error") refDialeg.current?.querySelector<HTMLElement>("button")?.focus();
  }, [estat.fase]);

  async function confirma() {
    setEstat({ fase: "enviant" });
    try {
      const { missatge } = await bescanvia(recompensa.id);
      setEstat({ fase: "fet", text: missatge });
      alBescanviat();
    } catch (e) {
      setEstat({ fase: "error", text: e instanceof Error ? e.message : "No s'ha pogut bescanviar." });
    }
  }

  return (
    <div className="carta-oberta__vel" onClick={alTancar}>
      <div
        ref={refDialeg}
        className="carta-oberta dialeg-botiga"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dialeg-botiga-titol"
        onClick={(e) => e.stopPropagation()}
      >
        <span className="recompensa__icona" aria-hidden="true">
          {recompensa.icona}
        </span>
        <h2 id="dialeg-botiga-titol">{recompensa.titol}</h2>
        {estat.fase === "fet" ? (
          <>
            <p className="dialeg-botiga__exit" role="status">
              {estat.text}
            </p>
            <button type="button" className="boto boto--principal" onClick={alTancar}>
              D&apos;acord
            </button>
          </>
        ) : (
          <>
            <p>
              Bescanviaràs <strong>{recompensa.cost} ✨</strong> per aquesta recompensa. El teu nivell i
              la teva XP no canvien.
            </p>
            {estat.fase === "error" ? (
              <p className="formulari__avis" role="alert">
                {estat.text}
              </p>
            ) : null}
            <div className="dialeg-botiga__accions">
              <button type="button" className="boto" onClick={alTancar}>
                Cancel·la
              </button>
              {estat.fase !== "error" ? (
                <button
                  type="button"
                  className="boto boto--principal"
                  onClick={confirma}
                  disabled={estat.fase === "enviant"}
                >
                  {estat.fase === "enviant" ? "Bescanviant…" : `Bescanvia per ${recompensa.cost} ✨`}
                </button>
              ) : null}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default function PaginaBotiga() {
  const { usuari, carregant, refresca } = useSessio();
  const [dades, setDades] = useState<Dades | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [intent, setIntent] = useState(0);
  const [triada, setTriada] = useState<Recompensa | null>(null);

  useEffect(() => {
    if (carregant) return;
    let viu = true;
    Promise.all([obteBotiga(), usuari ? obteBescanvis() : Promise.resolve([])])
      .then(([botiga, historial]) => viu && setDades({ ...botiga, historial }))
      .catch((e: Error) => viu && setError(e.message));
    return () => {
      viu = false;
    };
  }, [carregant, usuari, intent]);

  const recarrega = useCallback(() => {
    setError(null);
    setIntent((n) => n + 1);
  }, []);

  const alBescanviat = useCallback(() => {
    void refresca();
    setIntent((n) => n + 1);
  }, [refresca]);

  const tanca = useCallback(() => setTriada(null), []);

  return (
    <>
      <Capcalera enrere />
      <main className="contenidor pagina">
        <div className="encapcalament encapcalament--amb-accio">
          <div>
            <h1>La Botiga</h1>
            <p>
              Aprèn català, guanya espurnes i gasta-les en cultura en català. Com més en gaudeixis, més
              català necessitaràs.
            </p>
          </div>
          {dades?.espurnes !== null && dades?.espurnes !== undefined ? (
            <p className="botiga__saldo" aria-label={`Tens ${dades.espurnes} espurnes`}>
              ✨ {dades.espurnes}
            </p>
          ) : null}
        </div>

        {error ? (
          <div className="estat estat--error" role="alert">
            <h2>No s&apos;ha pogut carregar La Botiga</h2>
            <p>{error}</p>
            <button type="button" className="boto boto--principal" onClick={recarrega}>
              Torna-ho a provar
            </button>
          </div>
        ) : !dades ? (
          <div className="graella" aria-busy="true" aria-label="Carregant La Botiga">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="esquelet" style={{ height: 210 }} />
            ))}
          </div>
        ) : (
          <>
            <div className="graella">
              {dades.recompenses.map((r) => {
                const falten = dades.espurnes === null ? 0 : r.cost - dades.espurnes;
                return (
                  <article key={r.id} className="recompensa">
                    <span className="recompensa__icona" aria-hidden="true">
                      {r.icona}
                    </span>
                    <span className="etiqueta">{r.categoria}</span>
                    <h2 className="recompensa__titol">{r.titol}</h2>
                    <p className="recompensa__descripcio">{r.descripcio}</p>
                    <p className="recompensa__preu">{r.cost} ✨</p>
                    {!usuari ? (
                      <Link href="/entra?seguent=/botiga" className="boto">
                        Entra per bescanviar
                      </Link>
                    ) : r.pot_bescanviar ? (
                      <button type="button" className="boto boto--principal" onClick={() => setTriada(r)}>
                        Bescanvia
                      </button>
                    ) : (
                      <button type="button" className="boto" disabled>
                        Et falten {falten} ✨
                      </button>
                    )}
                  </article>
                );
              })}
            </div>

            {usuari ? (
              <section className="botiga__historial">
                <h2 className="perfil__titol">Els teus bescanvis</h2>
                {dades.historial.length ? (
                  <ul className="historial">
                    {dades.historial.map((b) => (
                      <li key={b.id}>
                        <span aria-hidden="true">{b.icona}</span>
                        <span className="historial__titol">{b.titol}</span>
                        <span className="historial__cost">−{b.cost} ✨</span>
                        <span className="historial__data">{b.data.slice(0, 10)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="perfil__buit">
                    Encara no has bescanviat res. <Link href="/">Guanya espurnes al catàleg</Link>
                  </p>
                )}
              </section>
            ) : null}
          </>
        )}
      </main>
      {triada ? <DialegBescanvi recompensa={triada} alTancar={tanca} alBescanviat={alBescanviat} /> : null}
    </>
  );
}
