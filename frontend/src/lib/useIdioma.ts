"use client";

import { useSyncExternalStore } from "react";

import { preferencies, preferenciesServidor, subscriuPreferencies, triaIdioma } from "./preferencies";
import { estatSessio, estatSessioServidor, subscriuSessio } from "./sessioEstat";

export function usePreferencies() {
  return useSyncExternalStore(subscriuPreferencies, preferencies, preferenciesServidor);
}

export function useIdioma(): string {
  const { usuari } = useSyncExternalStore(subscriuSessio, estatSessio, estatSessioServidor);
  return triaIdioma(usuari?.idioma, usePreferencies().idioma);
}
