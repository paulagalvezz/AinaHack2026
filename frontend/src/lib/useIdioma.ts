"use client";

import { useSyncExternalStore } from "react";

import { actualitzaJo } from "./api";
import { desaPreferencia, preferencies, preferenciesServidor, subscriuPreferencies, triaIdioma } from "./preferencies";
import { canviaSessio, estatSessio, estatSessioServidor, subscriuSessio } from "./sessioEstat";

export function usePreferencies() {
  return useSyncExternalStore(subscriuPreferencies, preferencies, preferenciesServidor);
}

export function useIdioma(): string {
  const { usuari } = useSyncExternalStore(subscriuSessio, estatSessio, estatSessioServidor);
  return triaIdioma(usuari?.idioma, usePreferencies().idioma);
}

export async function canviaIdioma(codi: string): Promise<void> {
  if (estatSessio().usuari) canviaSessio({ usuari: await actualitzaJo({ idioma: codi }) });
  else desaPreferencia("idioma", codi);
}
