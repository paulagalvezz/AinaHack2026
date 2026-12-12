"use client";

import type { ReactNode } from "react";

import type { Reproductor as ControlReproductor } from "./useReproductor";

interface Props {
  control: ControlReproductor;
  fontMitja: string;
  nomesAudio?: boolean;
  /** El que va **dins** del marc del vídeo: avui, els subtítols superposats. */
  children?: ReactNode;
}

export function Reproductor({ control, fontMitja, nomesAudio = false, children }: Props) {
  const { refVideo, propietatsVideo, error } = control;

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
      {children}
      {error ? <p className="reproductor__error">{error}</p> : null}
    </div>
  );
}
