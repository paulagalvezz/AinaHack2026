"use client";

import type { Reproductor } from "./useReproductor";
import { formataTemps } from "@/lib/temps";

/**
 * PROVISIONAL — bastida d'A-2. Demostra que el control programàtic del vídeo funciona
 * (reprodueix, pausa, salta). Desapareix quan A-3 i A-4 facin servir aquestes mateixes
 * operacions des de la transcripció.
 */
export function ControlsDeProva({ control }: { control: Reproductor }) {
  const { reproduint, preparat, tempsActual, durada, alterna, saltaA } = control;

  return (
    <section className="proves" aria-label="Controls de prova, provisionals">
      <p className="proves__titol">Controls de prova · provisional (A-2)</p>
      <div className="proves__fila">
        <button type="button" className="boto boto--principal" onClick={alterna} disabled={!preparat}>
          {reproduint ? "Pausa" : "Reprodueix"}
        </button>
        <button type="button" className="boto" onClick={() => saltaA(30)} disabled={!preparat}>
          Salta a 0:30
        </button>
        <button type="button" className="boto" onClick={() => saltaA(0)} disabled={!preparat}>
          Torna a l&apos;inici
        </button>
        <p className="marcador-temps">
          <strong>{formataTemps(tempsActual)}</strong> / {formataTemps(durada)}
        </p>
      </div>
    </section>
  );
}
