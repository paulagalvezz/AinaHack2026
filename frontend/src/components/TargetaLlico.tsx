"use client";

import Link from "next/link";

import { ETIQUETA_ESTAT, type EstatLlico, type ResumLlico } from "@/lib/api";
import { formataDurada } from "@/lib/temps";

/** Sense portada, el color surt de la temàtica: dues lliçons del mateix tema es veuen iguals. */
function colorsTematica(tematica: string): { a: string; b: string } {
  let suma = 0;
  for (const caracter of tematica) suma = (suma * 31 + caracter.codePointAt(0)!) % 360;
  return {
    a: `hsl(${suma} 32% 26%)`,
    b: `hsl(${(suma + 40) % 360} 34% 15%)`,
  };
}

interface Props {
  llico: ResumLlico;
  estat?: EstatLlico;
}

export function TargetaLlico({ llico, estat = "sense-comencar" }: Props) {
  const colors = colorsTematica(llico.tematica);

  return (
    <Link href={`/llico/${encodeURIComponent(llico.id)}`} className="targeta">
      <div
        className="targeta__portada"
        style={{ ["--portada-a" as string]: colors.a, ["--portada-b" as string]: colors.b }}
      >
        {llico.portada_url ? (
          // eslint-disable-next-line @next/next/no-img-element -- portada servida pel backend, sense optimització
          <img src={llico.portada_url} alt="" />
        ) : (
          <span className="targeta__inicial" aria-hidden="true">
            {llico.tematica.slice(0, 2).toUpperCase()}
          </span>
        )}
        <span className="etiqueta etiqueta--flotant">{formataDurada(llico.durada)}</span>
      </div>

      <div className="targeta__cos">
        <h2 className="targeta__titol">{llico.titol}</h2>
        <div className="targeta__meta">
          <span className="etiqueta">{llico.tematica}</span>
          <span className="etiqueta etiqueta--nivell">{llico.nivell}</span>
          {llico.nomes_audio ? <span className="etiqueta">Només àudio</span> : null}
          <span className={
            estat === "completat" ? "etiqueta etiqueta--completat"
              : estat === "comencat" ? "etiqueta etiqueta--accent" : "etiqueta"
          }>
            {ETIQUETA_ESTAT[estat]}
          </span>
        </div>
      </div>
    </Link>
  );
}
