"use client";

import { Capcalera } from "@/components/Capcalera";
import { FormulariFitxer } from "@/components/FormulariFitxer";
import { FormulariUrl } from "@/components/FormulariUrl";
import { RequereixSessio } from "@/components/RequereixSessio";

/**
 * B-11 · la pantalla per portar un vídeo propi.
 *
 * Els dos camins —enllaç i fitxer— es veuen alhora i al mateix nivell
 * (CLAUDE.md §4, decisió 4): la pujada de fitxer no és el pla B amagat, és
 * l'altra meitat de la pantalla.
 */
function PaginaElTeuVideo() {
  return (
    <>
      <Capcalera enrere videoPropi={false} />
      <main className="contenidor pagina">
        <div className="encapcalament">
          <h1>El teu vídeo</h1>
          <p>
            Porta qualsevol vídeo en català i te&apos;l convertim en una lliçó com les del
            catàleg: transcripció sincronitzada, explicació de cada paraula i qüestionari.
            Tries el camí que et vagi bé.
          </p>
        </div>

        <div className="camins">
          <FormulariUrl />
          <FormulariFitxer />
        </div>

        <p className="nota-camins">
          Els dos camins acaben igual. Si l&apos;enllaç no funciona —passa, i no sempre depèn
          de nosaltres—, puja el fitxer i continua.
        </p>
      </main>
    </>
  );
}

export default function Pagina() {
  return (
    <RequereixSessio>
      <PaginaElTeuVideo />
    </RequereixSessio>
  );
}
