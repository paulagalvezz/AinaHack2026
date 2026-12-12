"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { SelectorIdioma, useIdiomes } from "@/components/SelectorIdioma";
import { aplicaMidaText, desaPreferencia, MIDES_TEXT, VELOCITATS, type MidaText } from "@/lib/preferencies";
import { useSessio } from "@/lib/sessio";
import { canviaIdioma as desaIdioma, useIdioma, usePreferencies } from "@/lib/useIdioma";

const ETIQUETES_MIDA: Record<MidaText, string> = { petita: "Petita", normal: "Normal", gran: "Gran" };

export function Configuracio() {
  const [obert, setObert] = useState(false);
  const refArrel = useRef<HTMLDivElement>(null);
  const refBoto = useRef<HTMLButtonElement>(null);
  const { mida } = usePreferencies();

  useEffect(() => aplicaMidaText(mida), [mida]);

  useEffect(() => {
    if (!obert) return;
    const alPremer = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setObert(false);
      refBoto.current?.focus();
    };
    const alApuntar = (event: PointerEvent) => {
      if (event.target instanceof Node && !refArrel.current?.contains(event.target)) setObert(false);
    };
    document.addEventListener("keydown", alPremer);
    document.addEventListener("pointerdown", alApuntar);
    return () => {
      document.removeEventListener("keydown", alPremer);
      document.removeEventListener("pointerdown", alApuntar);
    };
  }, [obert]);

  return (
    <div className="configuracio" ref={refArrel}>
      <button
        ref={refBoto}
        type="button"
        className="configuracio__boto"
        aria-label="Configuració"
        aria-expanded={obert}
        aria-controls="plafo-configuracio"
        onClick={() => setObert((actual) => !actual)}
      >
        <span aria-hidden="true">⚙️</span>
      </button>
      {obert ? <PlafoConfiguracio alTancar={() => setObert(false)} /> : null}
    </div>
  );
}

function PlafoConfiguracio({ alTancar }: { alTancar: () => void }) {
  const { usuari, actualitza, surt } = useSessio();
  const { velocitat, mida } = usePreferencies();
  const idioma = useIdioma();
  const { idiomes, error: errorIdiomes } = useIdiomes();
  const [nom, setNom] = useState(usuari?.nom ?? "");
  const [missatge, setMissatge] = useState<string | null>(null);
  const [desant, setDesant] = useState(false);
  const refPlafo = useRef<HTMLDivElement>(null);

  useEffect(() => {
    refPlafo.current?.querySelector<HTMLElement>("select, input, button, a")?.focus();
  }, []);

  async function desa(canvis: { nom?: string; idioma?: string }, fet: string) {
    setDesant(true);
    setMissatge(null);
    try {
      await actualitza(canvis);
      setMissatge(fet);
    } catch (e) {
      setMissatge(e instanceof Error ? e.message : "No s'ha pogut desar.");
    } finally {
      setDesant(false);
    }
  }

  function canviaIdioma(codi: string) {
    setDesant(true);
    setMissatge(null);
    desaIdioma(codi)
      .then(() => setMissatge(usuari ? "Idioma desat." : null))
      .catch((e: Error) => setMissatge(e.message))
      .finally(() => setDesant(false));
  }

  function desaNom(event: FormEvent) {
    event.preventDefault();
    if (!nom.trim()) {
      setMissatge("Cal escriure un nom.");
      return;
    }
    void desa({ nom: nom.trim() }, "Nom desat.");
  }

  return (
    <div id="plafo-configuracio" ref={refPlafo} className="configuracio__plafo" role="dialog" aria-label="Configuració">
      <div className="configuracio__grup">
        <label className="formulari__etiqueta" htmlFor="config-idioma">
          Idioma de les traduccions
        </label>
        <SelectorIdioma
          id="config-idioma"
          idiomes={idiomes}
          valor={idioma}
          alCanviar={canviaIdioma}
          desactivat={desant}
        />
        {errorIdiomes ? <p className="configuracio__nota">{errorIdiomes}</p> : null}
      </div>

      {usuari ? (
        <form className="configuracio__grup" onSubmit={desaNom}>
          <label className="formulari__etiqueta" htmlFor="config-nom">
            Nom
          </label>
          <div className="configuracio__fila">
            <input id="config-nom" className="camp" value={nom} onChange={(e) => setNom(e.target.value)} />
            <button type="submit" className="boto" disabled={desant || nom.trim() === usuari.nom}>
              Desa
            </button>
          </div>
        </form>
      ) : null}

      <fieldset className="configuracio__grup">
        <legend className="formulari__etiqueta">Velocitat del vídeo per defecte</legend>
        <div className="configuracio__opcions">
          {VELOCITATS.map((valor) => (
            <label key={valor} className="configuracio__opcio">
              <input
                type="radio"
                name="config-velocitat"
                checked={velocitat === valor}
                onChange={() => desaPreferencia("velocitat", valor)}
              />
              {String(valor).replace(".", ",")}×
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="configuracio__grup">
        <legend className="formulari__etiqueta">Mida del text dels subtítols</legend>
        <div className="configuracio__opcions">
          {(Object.keys(MIDES_TEXT) as MidaText[]).map((valor) => (
            <label key={valor} className="configuracio__opcio">
              <input
                type="radio"
                name="config-mida"
                checked={mida === valor}
                onChange={() => desaPreferencia("mida", valor)}
              />
              {ETIQUETES_MIDA[valor]}
            </label>
          ))}
        </div>
      </fieldset>

      {missatge ? (
        <p className="configuracio__nota" role="status">
          {missatge}
        </p>
      ) : null}

      <div className="configuracio__peu">
        {usuari ? (
          <button
            type="button"
            className="boto"
            onClick={() => {
              alTancar();
              void surt();
            }}
          >
            Tanca la sessió
          </button>
        ) : (
          <Link href="/entra" className="boto boto--principal" onClick={alTancar}>
            Entra
          </Link>
        )}
      </div>
    </div>
  );
}
