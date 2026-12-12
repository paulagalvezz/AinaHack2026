"use client";

import Link from "next/link";

interface Props {
  enrere?: boolean;
  /** A la pantalla del vídeo propi l'enllaç no hi pinta res: s'hi apaga. */
  videoPropi?: boolean;
}

export function Capcalera({ enrere, videoPropi = true }: Props) {
  return (
    <header className="capcalera">
      <div className="contenidor capcalera__interior">
        <Link href="/" className="marca">
          <span className="marca__punt" aria-hidden="true" />
          Aprèn català amb vídeos
        </Link>
        <div className="capcalera__separador" />
        {videoPropi ? (
          <Link href="/el-teu-video" className="enllac-discret enllac-discret--accent">
            El teu vídeo
          </Link>
        ) : null}
        {enrere ? (
          <Link href="/" className="enllac-discret">
            Tornar al catàleg
          </Link>
        ) : null}
      </div>
    </header>
  );
}
