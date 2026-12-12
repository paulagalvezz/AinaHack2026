"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Capcalera } from "@/components/Capcalera";
import { ColleccioParaules } from "@/components/ColleccioParaules";
import { GraficActivitat } from "@/components/GraficActivitat";
import { RequereixSessio } from "@/components/RequereixSessio";
import { TargetaLlico } from "@/components/TargetaLlico";
import {
  obteEstadistiques,
  obteMevesLlicons,
  obteParaules,
  type Estadistiques,
  type MevesLlicons,
  type ParaulaColleccio,
} from "@/lib/api";
import { useSessio } from "@/lib/sessio";
import { formataTemps } from "@/lib/temps";

interface Dades {
  estadistiques: Estadistiques;
  paraules: ParaulaColleccio[];
  llicons: MevesLlicons;
}

function formataMinuts(minuts: number): string {
  const hores = Math.floor(minuts / 60);
  return hores ? `${hores} h ${minuts % 60} min` : `${minuts} min`;
}

function Buit({ text }: { text: string }) {
  return (
    <p className="perfil__buit">
      {text} <Link href="/">Ves al catàleg</Link>
    </p>
  );
}

function Perfil() {
  const { usuari, resum } = useSessio();
  const [dades, setDades] = useState<Dades | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [intent, setIntent] = useState(0);

  useEffect(() => {
    let viu = true;
    Promise.all([obteEstadistiques(), obteParaules(), obteMevesLlicons()])
      .then(([estadistiques, paraules, llicons]) => viu && setDades({ estadistiques, paraules, llicons }))
      .catch((e: Error) => viu && setError(e.message));
    return () => {
      viu = false;
    };
  }, [intent, resum]);

  const tornaHoAProvar = () => {
    setError(null);
    setDades(null);
    setIntent((n) => n + 1);
  };

  if (error) {
    return (
      <div className="estat estat--error" role="alert">
        <h2>No s&apos;ha pogut carregar el perfil</h2>
        <p>{error}</p>
        <button type="button" className="boto boto--principal" onClick={tornaHoAProvar}>
          Torna-ho a provar
        </button>
      </div>
    );
  }

  if (!dades || !resum) {
    return (
      <div className="perfil" aria-busy="true" aria-label="Carregant el perfil">
        <div className="esquelet" style={{ height: 180 }} />
        <div className="esquelet" style={{ height: 220 }} />
        <div className="esquelet" style={{ height: 260 }} />
      </div>
    );
  }

  const { estadistiques: e, paraules, llicons } = dades;
  const percentNivell = Math.min(100, ((resum.xp % 100) / 100) * 100);

  return (
    <div className="perfil">
      <section className="perfil__heroi">
        <p className="perfil__salutacio">Hola, {usuari?.nom}</p>
        <p className="perfil__metrica">
          <strong>{e.paraules_noves}</strong> paraules noves · <strong>{formataMinuts(e.minuts)}</strong> de català
        </p>
        <div className="perfil__xifres">
          <span className="perfil__xifra">🔥 {resum.ratxa} {resum.ratxa === 1 ? "dia" : "dies"}</span>
          <span className="perfil__xifra">✨ {resum.espurnes} espurnes</span>
          <div className="perfil__nivell">
            <div className="perfil__nivell-text">
              <span>Nivell {resum.nivell}</span>
              <span>
                {resum.xp} / {resum.xp_seguent_nivell} XP
              </span>
            </div>
            <div
              className="barra"
              role="progressbar"
              aria-label={`Progrés cap al nivell ${resum.nivell + 1}`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(percentNivell)}
            >
              <span style={{ width: `${percentNivell}%` }} />
            </div>
          </div>
        </div>
      </section>

      <section className="plafo perfil__estadistiques">
        <div className="perfil__comptadors">
          <div>
            <strong>{e.videos_completats}</strong> completats
          </div>
          <div>
            <strong>{e.videos_comencats}</strong> començats
          </div>
          <div>
            <strong>{e.quiz.total ? `${e.quiz.encerts}/${e.quiz.total}` : "—"}</strong> qüestionaris
          </div>
        </div>
        <GraficActivitat dies={e.activitat_7_dies} />
      </section>

      <section>
        <h2 className="perfil__titol">La teva col·lecció</h2>
        {paraules.length ? (
          <ColleccioParaules paraules={paraules} />
        ) : (
          <Buit text="Encara no has consultat cap paraula." />
        )}
      </section>

      <section>
        <h2 className="perfil__titol">Les teves lliçons</h2>
        {llicons.meves.length ? (
          <ul className="meves">
            {llicons.meves.map((l) => (
              <li key={l.id}>
                <Link href={`/llico/${encodeURIComponent(l.id)}`} className="meva">
                  <span className="meva__titol">{l.titol}</span>
                  <span className="meva__meta">
                    <span className={l.estat === "completat" ? "etiqueta etiqueta--accent" : "etiqueta"}>
                      {l.estat === "completat" ? "Completat" : "Començat"}
                    </span>
                    {l.quiz ? (
                      <span className="etiqueta">
                        Qüestionari {l.quiz.encerts}/{l.quiz.total}
                      </span>
                    ) : null}
                    <span>
                      {formataTemps(l.segon)} / {formataTemps(l.durada)}
                    </span>
                  </span>
                  <span className="barra">
                    <span style={{ width: `${l.durada ? Math.min(100, (l.segon / l.durada) * 100) : 0}%` }} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <Buit text="Encara no has començat cap lliçó." />
        )}
        {llicons.pendents.length ? (
          <>
            <h3 className="perfil__subtitol">Per començar</h3>
            <div className="graella">
              {llicons.pendents.map((llico) => (
                <TargetaLlico key={llico.id} llico={llico} />
              ))}
            </div>
          </>
        ) : null}
      </section>
    </div>
  );
}

export default function PaginaPerfil() {
  return (
    <RequereixSessio>
      <Capcalera />
      <main className="contenidor pagina">
        <Perfil />
      </main>
    </RequereixSessio>
  );
}
