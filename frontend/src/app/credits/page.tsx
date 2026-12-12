"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { obteCredits, type Credit } from "@/lib/api";

const MODELS = [
  ["Whisper", "transcriu l'àudio dels vídeos"],
  ["ALIA", "explica les paraules i les frases dins del seu context"],
  ["SalamandraTA", "tradueix les explicacions"],
  ["Matxa", "llegeix en veu alta les paraules i les frases"],
];

export default function PaginaCredits() {
  const [credits, setCredits] = useState<Credit[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [intent, setIntent] = useState(0);

  useEffect(() => {
    let viu = true;
    obteCredits()
      .then((dades) => viu && setCredits(dades))
      .catch((e: Error) => viu && setError(e.message));
    return () => {
      viu = false;
    };
  }, [intent]);

  return (
    <>
      <Capcalera />
      <main className="contenidor pagina">
        <div className="encapcalament">
          <h1>Crèdits</h1>
          <p>
            Els vídeos del catàleg són de les persones i els mitjans que els van publicar. Aquí tens d&apos;on
            surt cadascun i amb quina llicència el fem servir.
          </p>
        </div>

        <section className="plafo credits__models">
          <h2 className="perfil__titol">Models d&apos;AINA</h2>
          <ul>
            {MODELS.map(([nom, que]) => (
              <li key={nom}>
                <strong>{nom}</strong> {que}.
              </li>
            ))}
          </ul>
        </section>

        <h2 className="perfil__titol">Vídeos</h2>
        {error ? (
          <div className="estat estat--error" role="alert">
            <h2>No s&apos;han pogut carregar els crèdits</h2>
            <p>{error}</p>
            <button
              type="button"
              className="boto boto--principal"
              onClick={() => {
                setError(null);
                setIntent((n) => n + 1);
              }}
            >
              Torna-ho a provar
            </button>
          </div>
        ) : !credits ? (
          <div className="esquelet" style={{ height: 240 }} aria-busy="true" aria-label="Carregant els crèdits" />
        ) : credits.length === 0 ? (
          <p className="perfil__buit">
            Encara no hi ha cap vídeo al catàleg. <Link href="/">Torna al catàleg</Link>
          </p>
        ) : (
          <ul className="credits">
            {credits.map((c) => (
              <li key={c.id} className="credits__video">
                <span className="credits__titol">{c.titol}</span>
                <span className="credits__autor">{c.autor ?? "Autor desconegut"}</span>
                <span className="credits__llicencia">{c.llicencia}</span>
                {c.font_url ? (
                  <a href={c.font_url} target="_blank" rel="noopener noreferrer">
                    Font original ↗
                  </a>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </main>
    </>
  );
}
