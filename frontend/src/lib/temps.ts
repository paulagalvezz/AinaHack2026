/** Segons → «m:ss», o «h:mm:ss» si passa de l'hora. */
export function formataTemps(segons: number): string {
  if (!Number.isFinite(segons) || segons < 0) return "0:00";
  const total = Math.floor(segons);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const ss = String(s).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

/** Durada per a la targeta del catàleg: «2 min», «14 min». */
export function formataDurada(segons: number): string {
  if (!Number.isFinite(segons) || segons <= 0) return "—";
  const minuts = Math.max(1, Math.round(segons / 60));
  return `${minuts} min`;
}
