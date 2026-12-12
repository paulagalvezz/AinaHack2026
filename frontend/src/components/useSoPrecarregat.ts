"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Un so que ja és a memòria abans que l'usuari el premi (A-9 i A-10).
 *
 * El problema que resol: amb `<audio preload="auto">` el navegador decideix ell quan
 * baixa, i a la pràctica encara no havia baixat res quan l'usuari prem. La primera
 * reproducció s'aturava a l'atac uns 80 ms —un `waiting` just després del `play()`—, i
 * en una paraula de 0,75 s això se sent com un tall. No es perdia contingut: començava
 * a 0 i acabava sencera, però sonava trencada.
 *
 * Aquí els bytes es baixen amb `fetch`, es guarden en un blob i l'element surt d'aquell
 * blob, no de la xarxa. Quan el botó s'activa, el so ja no pot aturar-se per esperar
 * dades.
 *
 * L'element el fa el hook i no el JSX a propòsit: abans l'`<audio>` només es muntava
 * quan arribaven les URLs, i qui premia aquell mateix instant trobava una referència
 * buida i no sonava res.
 */
export interface SoPrecarregat {
  /** L'element, amb els bytes ja a dins. `null` mentre no hi ha res a sonar. */
  element: HTMLAudioElement | null;
  /** Cert només quan pot sonar sencer sense aturar-se. És el que mana al botó. */
  preparat: boolean;
  fallat: boolean;
}

interface Avisos {
  alAcabar?: () => void;
  alFallar?: () => void;
}

/** L'estat porta a dins de quina URL és, per no haver de reiniciar-lo quan canvia. */
interface Intern {
  url: string | null | undefined;
  element: HTMLAudioElement | null;
  preparat: boolean;
  fallat: boolean;
}

const BUIT: Intern = { url: null, element: null, preparat: false, fallat: false };

export function useSoPrecarregat(url: string | null | undefined, avisos: Avisos = {}): SoPrecarregat {
  const [intern, setIntern] = useState<Intern>(BUIT);

  // Els avisos canvien d'identitat a cada dibuix; si fossin dependències de l'efecte,
  // tornaríem a baixar el fitxer cada cop.
  const refAvisos = useRef(avisos);
  useEffect(() => {
    refAvisos.current = avisos;
  });

  useEffect(() => {
    if (!url) return;

    let viu = true;
    let fontBlob: string | null = null;
    let audio: HTMLAudioElement | null = null;

    fetch(url)
      .then((resposta) => {
        if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
        return resposta.blob();
      })
      .then((blob) => {
        if (!viu) return;
        fontBlob = URL.createObjectURL(blob);
        audio = new Audio();
        audio.preload = "auto";
        audio.src = fontBlob;
        audio.addEventListener(
          "canplaythrough",
          () => {
            if (viu) setIntern((actual) => (actual.url === url ? { ...actual, preparat: true } : actual));
          },
          { once: true },
        );
        audio.addEventListener("ended", () => {
          // Rebobinem aquí, acabat de sonar, i no a la premuda següent. El salt buida
          // el descodificador vulgui o no; fent-lo ara, el silenci cau on no hi ha
          // ningú escoltant i la premuda següent ja troba el cap a zero i no salta.
          if (audio && audio.currentTime > 0) audio.currentTime = 0;
          refAvisos.current.alAcabar?.();
        });
        audio.addEventListener("error", () => refAvisos.current.alFallar?.());
        audio.load();
        setIntern({ url, element: audio, preparat: false, fallat: false });
      })
      .catch(() => {
        if (viu) setIntern({ url, element: null, preparat: false, fallat: true });
      });

    // En tancar la targeta (✕, Esc o «Continua») el so s'atura amb ella, i el blob
    // s'allibera: sense això ens deixaríem un fitxer a memòria per cada paraula.
    return () => {
      viu = false;
      audio?.pause();
      if (fontBlob) URL.revokeObjectURL(fontBlob);
    };
  }, [url]);

  // Mentre l'estat encara és el de la URL anterior, aquest so no existeix: així el
  // botó no es pot activar amb el fitxer de la paraula de fa un moment.
  const vigent = intern.url === url && Boolean(url);
  return {
    element: vigent ? intern.element : null,
    preparat: vigent && intern.preparat,
    fallat: vigent && intern.fallat,
  };
}

/**
 * Posa un so a sonar des del principi.
 *
 * `currentTime = 0` **només si cal**: quan ja és 0, aquest salt no mou res i en canvi
 * buida el descodificador, que ha de tornar a omplir-se. Eren uns 40 ms de silenci
 * regalats a cada reproducció, també amb el fitxer sencer al buffer.
 */
export function reprodueixDesDelComencament(element: HTMLAudioElement): Promise<void> {
  if (element.currentTime > 0) element.currentTime = 0;
  return element.play();
}

/** Atura un so i el deixa a punt per sonar un altre cop, sense tocar el descodificador. */
export function aturaSo(element: HTMLAudioElement | null) {
  if (!element) return;
  element.pause();
  if (element.currentTime > 0) element.currentTime = 0;
}
