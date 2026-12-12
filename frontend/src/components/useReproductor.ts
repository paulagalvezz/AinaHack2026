"use client";

import { useCallback, useRef, useState } from "react";
import { coberturaCompleta, desaCobertura, fusionaCobertura, recuperaCobertura, type RangVist } from "@/lib/cobertura";

import { preferencies } from "@/lib/preferencies";

/**
 * Control programàtic del vídeo. És la base d'A-3, A-4 i A-5: clicar una frase crida
 * `saltaA`, clicar una paraula crida `pausa` abans de demanar res, i la tornada al
 * segon de la resposta fallada torna a ser `saltaA`.
 *
 * La pausa ha de ser instantània (CLAUDE.md §4.2): aquestes funcions toquen l'element
 * directament i no esperen cap estat de React.
 */
export interface Reproductor {
  refVideo: React.RefObject<HTMLVideoElement | null>;
  tempsActual: number;
  durada: number;
  reproduint: boolean;
  preparat: boolean;
  vistSencer: boolean;
  error: string | null;
  reprodueix: () => void;
  pausa: () => void;
  alterna: () => void;
  saltaA: (segons: number) => void;
  /** Gestors que el component <Reproductor> escampa sobre l'element <video>. */
  propietatsVideo: {
    onTimeUpdate: () => void;
    onLoadedMetadata: () => void;
    onPlay: () => void;
    onPause: () => void;
    onSeeked: () => void;
    onEnded?: () => void;
    onError: () => void;
  };
}

export interface OpcionsReproductor {
  alAcabar?: () => void;
  clauCobertura?: string;
}

export function useReproductor({ alAcabar, clauCobertura = "" }: OpcionsReproductor = {}): Reproductor {
  const refVideo = useRef<HTMLVideoElement | null>(null);
  const [tempsActual, setTempsActual] = useState(0);
  const [durada, setDurada] = useState(0);
  const [reproduint, setReproduint] = useState(false);
  const [preparat, setPreparat] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cobertura, setCobertura] = useState({ clau: "", completa: false });
  const refCobertura = useRef<{ clau: string; durada: number; rangs: RangVist[] } | null>(null);

  const actualitzaCobertura = useCallback(() => {
    const video = refVideo.current;
    if (!video || !Number.isFinite(video.duration) || video.duration <= 0) return false;
    let registre = refCobertura.current;
    if (!registre || registre.clau !== clauCobertura || registre.durada !== video.duration) {
      registre = { clau: clauCobertura, durada: video.duration,
        rangs: recuperaCobertura(clauCobertura, video.duration) };
    }
    registre.rangs = fusionaCobertura(registre.rangs, video.played, video.duration);
    refCobertura.current = registre;
    desaCobertura(clauCobertura, video.duration, registre.rangs);
    const completa = coberturaCompleta(registre.rangs, video.duration);
    setCobertura((actual) => actual.clau === clauCobertura && actual.completa === completa
      ? actual : { clau: clauCobertura, completa });
    return completa;
  }, [clauCobertura]);

  const reprodueix = useCallback(() => {
    // El navegador pot rebutjar la reproducció automàtica; no és un error de l'aplicació.
    void refVideo.current?.play().catch(() => undefined);
  }, []);

  const pausa = useCallback(() => {
    refVideo.current?.pause();
  }, []);

  const alterna = useCallback(() => {
    const video = refVideo.current;
    if (!video) return;
    if (video.paused) void video.play().catch(() => undefined);
    else video.pause();
  }, []);

  const saltaA = useCallback((segons: number) => {
    const video = refVideo.current;
    if (!video) return;
    const limit = Number.isFinite(video.duration) && video.duration > 0 ? video.duration - 0.05 : segons;
    video.currentTime = Math.max(0, Math.min(segons, limit));
    setTempsActual(video.currentTime);
  }, []);

  const propietatsVideo = {
    onTimeUpdate: useCallback(() => {
      setTempsActual(refVideo.current?.currentTime ?? 0);
      actualitzaCobertura();
    }, [actualitzaCobertura]),
    onLoadedMetadata: useCallback(() => {
      const video = refVideo.current;
      if (!video) return;
      video.defaultPlaybackRate = video.playbackRate = preferencies().velocitat;
      setDurada(Number.isFinite(video.duration) ? video.duration : 0);
      setPreparat(true);
      setError(null);
      actualitzaCobertura();
    }, [actualitzaCobertura]),
    onPlay: useCallback(() => setReproduint(true), []),
    onPause: useCallback(() => {
      setReproduint(false);
      actualitzaCobertura();
    }, [actualitzaCobertura]),
    onSeeked: useCallback(() => {
      setTempsActual(refVideo.current?.currentTime ?? 0);
      actualitzaCobertura();
    }, [actualitzaCobertura]),
    // C-17: el senyal de fi arriba de l'element, no de comparar temps amb durada.
    // Amb `timeupdate` l'últim avís pot quedar-se a mig segon del final i el
    // qüestionari no s'obriria mai.
    onEnded: useCallback(() => {
      if (actualitzaCobertura()) alAcabar?.();
    }, [actualitzaCobertura, alAcabar]),
    onError: useCallback(() => {
      setPreparat(false);
      setError("No s'ha pogut carregar el vídeo. Comprova que el fitxer existeixi a la carpeta «media».");
    }, []),
  };

  return {
    refVideo,
    tempsActual,
    durada,
    reproduint,
    preparat,
    vistSencer: cobertura.clau === clauCobertura && cobertura.completa,
    error,
    reprodueix,
    pausa,
    alterna,
    saltaA,
    propietatsVideo,
  };
}
