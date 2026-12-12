"use client";

import Link from "next/link";

import { useSessio } from "@/lib/sessio";

interface Props {
  enrere?: boolean;
  /** A la pantalla del vídeo propi l'enllaç no hi pinta res: s'hi apaga. */
  videoPropi?: boolean;
}

export function Capcalera({ enrere, videoPropi = true }: Props) {
  const { usuari, resum, carregant, surt } = useSessio();

  return (
    <header className="capcalera">
      <div className="contenidor capcalera__interior">
        <Link href="/" className="marca">
          <span className="marca__punt" aria-hidden="true" />
          <span className="marca__text">Aprèn català amb vídeos</span>
        </Link>
        <div className="capcalera__separador" />
        {videoPropi ? (
          <Link href="/el-teu-video" className="enllac-discret enllac-discret--accent">
            El teu vídeo
          </Link>
        ) : null}
        <Link href="/botiga" className="enllac-discret capcalera__botiga">
          La Botiga
        </Link>
        {enrere ? (
          <Link href="/" className="enllac-discret capcalera__enrere">
            Tornar al catàleg
          </Link>
        ) : null}
        {carregant ? null : usuari ? (
          <div className="capcalera__usuari">
            <span className="capcalera__nom">{usuari.nom}</span>
            <span title="Ratxa de dies" aria-label={`Ratxa de ${resum?.ratxa ?? 0} dies`}>
              🔥 {resum?.ratxa ?? 0}
            </span>
            <Link href="/botiga" className="capcalera__espurnes" title="Espurnes: gasta-les a La Botiga" aria-label={`${resum?.espurnes ?? 0} espurnes`}>
              ✨ {resum?.espurnes ?? 0}
            </Link>
            <span className="capcalera__nivell">Nivell {resum?.nivell ?? 1}</span>
            <Link href="/perfil" className="enllac-discret">
              Perfil
            </Link>
            <button type="button" className="enllac-discret capcalera__surt" onClick={() => void surt()}>
              Surt
            </button>
          </div>
        ) : (
          <Link href="/entra" className="enllac-discret">
            Entra
          </Link>
        )}
      </div>
    </header>
  );
}
