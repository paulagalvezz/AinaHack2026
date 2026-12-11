"use client";

import Link from "next/link";

export function Capcalera({ enrere }: { enrere?: boolean }) {
  return (
    <header className="capcalera">
      <div className="contenidor capcalera__interior">
        <Link href="/" className="marca">
          <span className="marca__punt" aria-hidden="true" />
          Aprèn català amb vídeos
        </Link>
        <div className="capcalera__separador" />
        {enrere ? (
          <Link href="/" className="enllac-discret">
            Tornar al catàleg
          </Link>
        ) : null}
      </div>
    </header>
  );
}
