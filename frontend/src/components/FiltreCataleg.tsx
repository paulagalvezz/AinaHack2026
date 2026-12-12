"use client";

import { useState } from "react";

import { TargetaLlico } from "@/components/TargetaLlico";
import type { ResumLlico } from "@/lib/api";
import { estatLlico } from "@/lib/progres";
import estils from "./FiltreCataleg.module.css";

function normalitza(text: string): string {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("ca");
}

export function FiltreCataleg({ llicons }: { llicons: ResumLlico[] }) {
  const [tematica, setTematica] = useState("");
  const [cerca, setCerca] = useState("");
  const tematiques = [...new Set(llicons.map((llico) => llico.tematica).filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, "ca"));
  const consulta = normalitza(cerca.trim());
  const visibles = llicons.filter((llico) =>
    (!tematica || llico.tematica === tematica) && normalitza(llico.titol).includes(consulta),
  );
  const hiHaFiltres = Boolean(tematica || cerca);

  function netejaFiltres() {
    setTematica("");
    setCerca("");
  }

  return (
    <>
      <section className={estils.filtres} aria-label="Filtra el catàleg">
        <div className={estils.camps}>
          <label className={estils.camp} htmlFor="cataleg-tematica">
            <span>Temàtica</span>
            <select id="cataleg-tematica" value={tematica} onChange={(e) => setTematica(e.target.value)}>
              <option value="">Totes les temàtiques</option>
              {tematiques.map((tema) => <option key={tema} value={tema}>{tema}</option>)}
            </select>
          </label>
          <label className={`${estils.camp} ${estils.cerca}`} htmlFor="cataleg-cerca">
            <span>Cerca per títol</span>
            <input id="cataleg-cerca" type="search" value={cerca} placeholder="Què et ve de gust mirar?"
              onChange={(e) => setCerca(e.target.value)} />
          </label>
          {hiHaFiltres && (
            <button type="button" className={`boto ${estils.neteja}`} onClick={netejaFiltres}>
              Neteja els filtres
            </button>
          )}
        </div>
        <p className={estils.recompte} role="status" aria-live="polite" aria-atomic="true">
          {visibles.length} {visibles.length === 1 ? "lliçó" : "lliçons"} de {llicons.length}
        </p>
      </section>
      {visibles.length > 0 ? (
        <div className="graella">
          {visibles.map((llico) => (
            <TargetaLlico key={llico.id} llico={llico} estat={estatLlico(llico.id)} />
          ))}
        </div>
      ) : (
        <div className="estat">
          <h2>No hi ha lliçons amb aquests filtres</h2>
          <p>Prova un altre títol o torna a veure tot el catàleg.</p>
          <button type="button" className="boto boto--principal" onClick={netejaFiltres}>
            Mostra totes les lliçons
          </button>
        </div>
      )}
    </>
  );
}
