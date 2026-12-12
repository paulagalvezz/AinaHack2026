import Link from "next/link";

import { Capcalera } from "@/components/Capcalera";

export default function NoTrobada() {
  return (
    <>
      <Capcalera />
      <main className="contenidor pagina">
        <div className="estat">
          <h2>Aquesta pàgina no existeix</h2>
          <p>Potser l&apos;enllaç és antic o hi ha una errada a l&apos;adreça.</p>
          <Link href="/" className="boto boto--principal">
            Torna al catàleg
          </Link>
        </div>
      </main>
    </>
  );
}
