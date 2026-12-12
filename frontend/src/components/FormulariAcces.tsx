"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useSyncExternalStore, type FormEvent } from "react";

import { Capcalera } from "@/components/Capcalera";
import { SelectorIdioma, useIdiomes } from "@/components/SelectorIdioma";
import { preferencies, suggereixIdioma } from "@/lib/preferencies";
import { useSessio } from "@/lib/sessio";

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const MINIM_CONTRASENYA = 8;

function seguentSegur(): string {
  const seguent = new URLSearchParams(window.location.search).get("seguent");
  return seguent && seguent.startsWith("/") && !seguent.startsWith("//") ? seguent : "/";
}

const subscripcioBuida = () => () => undefined;

export function FormulariAcces({ mode }: { mode: "entra" | "registre" }) {
  const { entra, registra } = useSessio();
  const router = useRouter();
  const [nom, setNom] = useState("");
  const [email, setEmail] = useState("");
  const [contrasenya, setContrasenya] = useState("");
  const [idiomaTriat, setIdioma] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [enviant, setEnviant] = useState(false);
  const { idiomes, error: errorIdiomes } = useIdiomes();
  const idioma =
    idiomaTriat ??
    (idiomes
      ? suggereixIdioma(preferencies().idioma, navigator.languages, idiomes.map((i) => i.codi))
      : null);
  const seguent = useSyncExternalStore(subscripcioBuida, seguentSegur, () => "/");
  const cerca = seguent === "/" ? "" : `?seguent=${encodeURIComponent(seguent)}`;

  const registre = mode === "registre";

  function valida(): string | null {
    if (registre && !nom.trim()) return "Escriu el teu nom.";
    if (!EMAIL.test(email.trim())) return "Escriu un correu vàlid, com ara nom@exemple.cat.";
    if (contrasenya.length < MINIM_CONTRASENYA)
      return `La contrasenya ha de tenir almenys ${MINIM_CONTRASENYA} caràcters.`;
    if (registre && !idioma) return errorIdiomes ?? "Tria en quin idioma vols les traduccions.";
    return null;
  }

  async function alEnviar(event: FormEvent) {
    event.preventDefault();
    const invalid = valida();
    setError(invalid);
    if (invalid) return;
    setEnviant(true);
    try {
      if (registre) await registra(nom.trim(), email.trim(), contrasenya, idioma ?? "");
      else await entra(email.trim(), contrasenya);
      router.replace(seguent);
    } catch (e) {
      setError(e instanceof Error ? e.message : "No s'ha pogut completar. Torna-ho a provar.");
      setEnviant(false);
    }
  }

  return (
    <>
      <Capcalera />
      <main className="contenidor pagina pagina-acces">
        <div className="encapcalament">
          <h1>{registre ? "Crea un compte" : "Entra"}</h1>
          <p>
            {registre
              ? "Amb un compte guardem el teu progrés i les paraules que consultes."
              : "Entra per veure els vídeos i continuar on ho vas deixar."}
          </p>
        </div>

        <form className="formulari" onSubmit={alEnviar} noValidate>
          {registre ? (
            <div className="formulari__grup">
              <label className="formulari__etiqueta" htmlFor="camp-nom">
                Nom
              </label>
              <input
                id="camp-nom"
                className="camp"
                autoComplete="name"
                value={nom}
                onChange={(e) => setNom(e.target.value)}
              />
            </div>
          ) : null}
          <div className="formulari__grup">
            <label className="formulari__etiqueta" htmlFor="camp-email">
              Correu
            </label>
            <input
              id="camp-email"
              className="camp"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div className="formulari__grup">
            <label className="formulari__etiqueta" htmlFor="camp-contrasenya">
              Contrasenya
            </label>
            <input
              id="camp-contrasenya"
              className="camp"
              type="password"
              autoComplete={registre ? "new-password" : "current-password"}
              value={contrasenya}
              onChange={(e) => setContrasenya(e.target.value)}
            />
          </div>
          {registre ? (
            <div className="formulari__grup">
              <label className="formulari__etiqueta" htmlFor="camp-idioma">
                En quin idioma vols les traduccions?
              </label>
              <SelectorIdioma id="camp-idioma" idiomes={idiomes} valor={idioma} alCanviar={setIdioma} />
            </div>
          ) : null}

          {error ? (
            <p className="formulari__avis" role="alert">
              {error}
            </p>
          ) : null}

          <div className="formulari__accio">
            <button type="submit" className="boto boto--principal" disabled={enviant}>
              {enviant ? "Un moment…" : registre ? "Crea el compte" : "Entra"}
            </button>
          </div>
        </form>

        <p className="pagina-acces__canvi">
          {registre ? "Ja tens compte? " : "Encara no tens compte? "}
          <Link href={`${registre ? "/entra" : "/registre"}${cerca}`}>
            {registre ? "Entra" : "Crea'n un"}
          </Link>
        </p>
      </main>
    </>
  );
}
