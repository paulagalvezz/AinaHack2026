"use client";

import type { Reproductor as ControlReproductor } from "./useReproductor";

interface Props {
  control: ControlReproductor;
  fontMitja: string;
  nomesAudio?: boolean;
}

export function Reproductor({ control, fontMitja, nomesAudio = false }: Props) {
  const { refVideo, propietatsVideo, tempsActual, durada, error } = control;
  const progres = durada > 0 ? Math.min(100, (tempsActual / durada) * 100) : 0;

  return (
    <div className={nomesAudio ? "reproductor reproductor--audio" : "reproductor"}>
      {/* `controls` natius de moment: els controls propis no són part d'A-2. */}
      <video
        ref={refVideo}
        src={fontMitja}
        controls
        preload="metadata"
        playsInline
        {...propietatsVideo}
      />
      <div className="barra-temps" aria-hidden="true">
        <div className="barra-temps__progres" style={{ width: `${progres}%` }} />
      </div>
      {error ? <p className="reproductor__error">{error}</p> : null}
    </div>
  );
}
