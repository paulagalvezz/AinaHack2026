"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import type { ParaulaColleccio, Raresa } from "@/lib/api";

export const ETIQUETA_RARESA: Record<Raresa, string> = {
  comuna: "Comuna",
  "poc-comuna": "Poc comuna",
  rara: "Rara",
};

function enllacVideo(paraula: ParaulaColleccio): string {
  const base = `/llico/${encodeURIComponent(paraula.id_llico)}`;
  return paraula.segon === null ? base : `${base}?t=${Math.floor(paraula.segon)}`;
}

export function ColleccioParaules({ paraules }: { paraules: ParaulaColleccio[] }) {
  const [raresa, setRaresa] = useState<Raresa | "">("");
  const [idLlico, setIdLlico] = useState("");
  const [oberta, setOberta] = useState<ParaulaColleccio | null>(null);

  const llicons = useMemo(() => {
    const titols = new Map<string, string>();
    for (const p of paraules) titols.set(p.id_llico, p.titol_llico ?? p.id_llico);
    return [...titols.entries()];
  }, [paraules]);

  const visibles = paraules.filter(
    (p) => (!raresa || p.raresa === raresa) && (!idLlico || p.id_llico === idLlico),
  );

  useEffect(() => {
    if (!oberta) return;
    const alPremer = (event: KeyboardEvent) => event.key === "Escape" && setOberta(null);
    document.addEventListener("keydown", alPremer);
    return () => document.removeEventListener("keydown", alPremer);
  }, [oberta]);

  return (
    <>
      <div className="colleccio__filtres">
        <div className="xips" role="group" aria-label="Filtra per raresa">
          {(["", "comuna", "poc-comuna", "rara"] as const).map((valor) => (
            <button
              key={valor || "totes"}
              type="button"
              className="xip"
              aria-pressed={raresa === valor}
              onClick={() => setRaresa(valor)}
            >
              {valor ? ETIQUETA_RARESA[valor] : "Totes"}
            </button>
          ))}
        </div>
        <select
          className="camp colleccio__llico"
          aria-label="Filtra per lliçó"
          value={idLlico}
          onChange={(e) => setIdLlico(e.target.value)}
        >
          <option value="">Totes les lliçons</option>
          {llicons.map(([id, titol]) => (
            <option key={id} value={id}>
              {titol}
            </option>
          ))}
        </select>
      </div>

      {visibles.length === 0 ? (
        <p className="perfil__buit">Cap paraula amb aquests filtres.</p>
      ) : (
        <div className="colleccio">
          {visibles.map((p) => (
            <button
              key={`${p.id_llico}:${p.paraula}`}
              type="button"
              className={`carta carta--${p.raresa}`}
              onClick={() => setOberta(p)}
            >
              <span className="carta__raresa">{ETIQUETA_RARESA[p.raresa]}</span>
              <span className="carta__paraula">{p.paraula}</span>
              {p.traduccio ? <span className="carta__traduccio">{p.traduccio}</span> : null}
            </button>
          ))}
        </div>
      )}

      {oberta ? (
        <div className="carta-oberta__vel" onClick={() => setOberta(null)}>
          <div
            className={`carta-oberta carta--${oberta.raresa}`}
            role="dialog"
            aria-modal="true"
            aria-label={`Paraula ${oberta.paraula}`}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="carta-oberta__capcalera">
              <span className="carta__raresa">{ETIQUETA_RARESA[oberta.raresa]}</span>
              <button type="button" className="targeta-explicacio__tanca" aria-label="Tanca" onClick={() => setOberta(null)} autoFocus>
                ✕
              </button>
            </div>
            <h3 className="carta-oberta__paraula">{oberta.paraula}</h3>
            <dl className="fitxa">
              {(
                [
                  ["Tipus", oberta.tipus],
                  ["Traducció", oberta.traduccio],
                  ["Definició", oberta.definicio],
                  ["Sinònim", oberta.sinonim],
                  ["Lliçó", oberta.titol_llico],
                ] as const
              ).map(([clau, valor]) =>
                valor ? (
                  <div key={clau} className="fitxa__linia">
                    <dt className="fitxa__clau">{clau}</dt>
                    <dd className="fitxa__valor">{valor}</dd>
                  </div>
                ) : null,
              )}
            </dl>
            <Link href={enllacVideo(oberta)} className="boto boto--principal">
              Veure-la al vídeo
            </Link>
          </div>
        </div>
      ) : null}
    </>
  );
}
