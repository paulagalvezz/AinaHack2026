"use client";

import Link from "next/link";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

import { desaResultatQuiz, type Pregunta } from "@/lib/api";
import {
  avaluaResposta,
  obteQuestionari,
  type Avaluacio,
  type Questionari as DadesQuestionari,
} from "@/lib/questionari";
import { useSessio } from "@/lib/sessio";
import { ambReintent, avisa, avisaFallada, refrescaResum } from "@/lib/sessioEstat";
import { formataTemps } from "@/lib/temps";

/**
 * D'on ha sortit el qüestionari.
 *
 * Importa perquè el titular ho diu, i ha de ser veritat: qui l'obre amb el botó sense
 * haver tocat el vídeo no l'ha acabat, i la pantalla no li pot dir que sí.
 */
export type MotiuQuestionari = "final" | "boto";

/** El titular de la capçalera, segons com s'hagi obert. */
const TITOL: Record<MotiuQuestionari, string> = {
  final: "Has acabat el vídeo",
  boto: "Posa't a prova",
};

interface Props {
  idLlico: string;
  motiu: MotiuQuestionari;
  /** Tanca el qüestionari i torna al vídeo. */
  alTancar: () => void;
}

type Estat =
  | { fase: "carregant" }
  | { fase: "error"; missatge: string }
  | { fase: "llest"; dades: DadesQuestionari };

/**
 * C-17: el qüestionari de 3 preguntes en acabar el vídeo.
 *
 * Dues coses passen aquí i enlloc més:
 *
 * - Les **dues d'opció múltiple** es corregeixen en aquest fitxer, a l'instant, sense
 *   cap crida a cap model: les opcions arriben amb `correcta` posat.
 * - La **de resposta oberta** se'n va al backend, que és qui parla amb CatDecide. És
 *   l'únic punt de tota l'aplicació on una màquina jutja text lliure de l'usuari.
 *
 * Com la targeta d'A-5, arriba amb esquelet de càrrega i s'omple després: el vídeo ja
 * s'ha acabat, però la pantalla no pot quedar-se en blanc ni un moment.
 */
export function Questionari({ idLlico, motiu, alTancar }: Props) {
  const [estat, setEstat] = useState<Estat>({ fase: "carregant" });
  const [intent, setIntent] = useState(0);
  const [posicio, setPosicio] = useState(0);
  const [encerts, setEncerts] = useState<boolean[]>([]);
  const refCaixa = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    let viu = true;
    obteQuestionari(idLlico)
      .then((dades) => {
        if (viu) setEstat({ fase: "llest", dades });
      })
      .catch((error: Error) => {
        if (viu) setEstat({ fase: "error", missatge: error.message });
      });
    return () => {
      viu = false;
    };
  }, [idLlico, intent]);

  // Tanca el diàleg abans de desmuntar-lo perquè el navegador retorni el focus.
  useLayoutEffect(() => {
    const caixa = refCaixa.current;
    caixa?.showModal();
    return () => caixa?.close();
  }, []);

  const tornaHoAProvar = useCallback(() => {
    setEstat({ fase: "carregant" });
    setIntent((n) => n + 1);
  }, []);

  const respon = useCallback((encertada: boolean) => {
    setEncerts((anteriors) => [...anteriors, encertada]);
  }, []);

  const seguent = useCallback(() => setPosicio((n) => n + 1), []);

  const recomenca = useCallback(() => {
    setPosicio(0);
    setEncerts([]);
  }, []);

  const preguntes = estat.fase === "llest" ? estat.dades.preguntes : [];
  const total = preguntes.length;
  const acabat = estat.fase === "llest" && posicio >= total;
  const pregunta = acabat ? null : preguntes[posicio];

  return (
    <>
      <EstilsQuestionari />
      <dialog
        ref={refCaixa}
        className="questionari"
        aria-label="Qüestionari"
        onCancel={alTancar}
      >
        <header className="questionari__capcalera">
          <div>
            <p className="questionari__etiqueta">Qüestionari</p>
            <h2 className="questionari__titol">
              {acabat ? "Ja està" : TITOL[motiu]}
            </h2>
          </div>
          <button
            type="button"
            className="questionari__tanca"
            onClick={alTancar}
            aria-label="Tanca el qüestionari"
          >
            ✕
          </button>
        </header>

        {estat.fase === "llest" && !acabat && total > 0 ? (
          <Progres posicio={posicio} total={total} encerts={encerts} />
        ) : null}

        <div className="questionari__cos">
          {estat.fase === "carregant" ? <Esquelet /> : null}

          {estat.fase === "error" ? (
            <div className="questionari__fallada" role="alert">
              <strong>No s&apos;ha pogut preparar el qüestionari.</strong>
              <p>{estat.missatge}</p>
              <button type="button" className="boto" onClick={tornaHoAProvar}>
                Torna-ho a provar
              </button>
            </div>
          ) : null}

          {estat.fase === "llest" && estat.dades.codi === "plantilla" && total === 1 && !acabat ? (
            <p className="questionari__avis" role="status">
              La transcripció és massa curta per preparar dues preguntes d&apos;opció múltiple.
              Pots respondre la pregunta oberta.
            </p>
          ) : null}

          {pregunta ? (
            <TargetaPregunta
              key={posicio}
              pregunta={pregunta}
              idLlico={idLlico}
              alRespondre={respon}
              alContinuar={seguent}
              ultima={posicio === total - 1}
            />
          ) : null}

          {acabat ? (
            <Resultat
              idLlico={idLlico}
              encerts={encerts}
              total={total}
              alTancar={alTancar}
              alRecomencar={recomenca}
            />
          ) : null}
        </div>
      </dialog>
    </>
  );
}

function Progres({
  posicio,
  total,
  encerts,
}: {
  posicio: number;
  total: number;
  encerts: boolean[];
}) {
  return (
    <div className="questionari__progres">
      <span className="questionari__compta">
        Pregunta {posicio + 1} de {total}
      </span>
      <span className="questionari__punts" aria-hidden="true">
        {Array.from({ length: total }, (_, i) => (
          <span
            key={i}
            className={
              i < encerts.length
                ? encerts[i]
                  ? "questionari__punt questionari__punt--be"
                  : "questionari__punt questionari__punt--malament"
                : i === posicio
                  ? "questionari__punt questionari__punt--ara"
                  : "questionari__punt"
            }
          />
        ))}
      </span>
    </div>
  );
}

function Esquelet() {
  return (
    <div className="questionari__esquelet" aria-busy="true" aria-label="Preparant les preguntes">
      <div className="esquelet esquelet--linia" />
      <div className="esquelet esquelet--linia esquelet--curta" />
      <div className="esquelet" style={{ height: 44 }} />
      <div className="esquelet" style={{ height: 44 }} />
      <div className="esquelet" style={{ height: 44 }} />
    </div>
  );
}

/** Una pregunta: d'opció múltiple si porta opcions, oberta si no en porta cap. */
function TargetaPregunta({
  pregunta,
  idLlico,
  alRespondre,
  alContinuar,
  ultima,
}: {
  pregunta: Pregunta;
  idLlico: string;
  alRespondre: (encertada: boolean) => void;
  alContinuar: () => void;
  ultima: boolean;
}) {
  return (
    <section className="questionari__pregunta">
      <h3 className="questionari__enunciat">{pregunta.enunciat}</h3>
      {pregunta.opcions.length > 0 ? (
        <Opcions
          pregunta={pregunta}
          alRespondre={alRespondre}
          alContinuar={alContinuar}
          ultima={ultima}
        />
      ) : (
        <Oberta
          pregunta={pregunta}
          idLlico={idLlico}
          alRespondre={alRespondre}
          alContinuar={alContinuar}
          ultima={ultima}
        />
      )}
    </section>
  );
}

/**
 * Opció múltiple. **Cap crida a cap model**: la resposta bona ja ve amb les opcions i
 * la correcció és immediata, que és el que demana C-17.
 */
function Opcions({
  pregunta,
  alRespondre,
  alContinuar,
  ultima,
}: {
  pregunta: Pregunta;
  alRespondre: (encertada: boolean) => void;
  alContinuar: () => void;
  ultima: boolean;
}) {
  const [triada, setTriada] = useState<number | null>(null);
  const respost = triada !== null;
  const encertada = respost && pregunta.opcions[triada].correcta;

  const tria = (posicio: number) => {
    if (respost) return;
    setTriada(posicio);
    alRespondre(pregunta.opcions[posicio].correcta);
  };

  return (
    <>
      <ul className="questionari__opcions">
        {pregunta.opcions.map((opcio, posicio) => {
          const esTriada = triada === posicio;
          const classes = ["questionari__opcio"];
          if (respost && opcio.correcta) classes.push("questionari__opcio--bona");
          if (respost && esTriada && !opcio.correcta) classes.push("questionari__opcio--dolenta");
          return (
            <li key={opcio.text}>
              <button
                type="button"
                className={classes.join(" ")}
                onClick={() => tria(posicio)}
                disabled={respost}
                aria-pressed={esTriada}
              >
                <span className="questionari__lletra" aria-hidden="true">
                  {["A", "B", "C", "D"][posicio] ?? "·"}
                </span>
                <span>{opcio.text}</span>
                {respost && opcio.correcta ? (
                  <span className="questionari__marca" aria-hidden="true">
                    ✓
                  </span>
                ) : null}
                {respost && esTriada && !opcio.correcta ? (
                  <span className="questionari__marca" aria-hidden="true">
                    ✕
                  </span>
                ) : null}
              </button>
            </li>
          );
        })}
      </ul>

      {respost ? (
        <div
          className={
            encertada
              ? "questionari__veredicte questionari__veredicte--be"
              : "questionari__veredicte questionari__veredicte--malament"
          }
          role="status"
        >
          <strong>{encertada ? "Correcte." : "No hi era."}</strong>
          {!encertada && pregunta.segon_resposta !== null ? (
            <p>La resposta es diu al minut {formataTemps(pregunta.segon_resposta)} del vídeo.</p>
          ) : null}
        </div>
      ) : null}

      {respost ? (
        <div className="questionari__peu">
          <button type="button" className="boto boto--principal" onClick={alContinuar}>
            {ultima ? "Acaba" : "Següent pregunta"}
          </button>
        </div>
      ) : null}
    </>
  );
}

/**
 * Resposta oberta. Aquesta sí que va al backend, que la passa a CatDecide.
 *
 * Si el model no n'està segur, el backend ja ha donat la resposta per bona
 * (CLAUDE.md §7); aquí només es diu amb honestedat, amb el text que ell envia.
 */
function Oberta({
  pregunta,
  idLlico,
  alRespondre,
  alContinuar,
  ultima,
}: {
  pregunta: Pregunta;
  idLlico: string;
  alRespondre: (encertada: boolean) => void;
  alContinuar: () => void;
  ultima: boolean;
}) {
  const [text, setText] = useState("");
  const [avaluant, setAvaluant] = useState(false);
  const [veredicte, setVeredicte] = useState<Avaluacio | null>(null);
  const [fallada, setFallada] = useState<string | null>(null);

  const comprova = async () => {
    if (!text.trim() || avaluant || veredicte) return;
    setAvaluant(true);
    setFallada(null);
    try {
      const resultat = await avaluaResposta(idLlico, pregunta.enunciat, text.trim());
      setVeredicte(resultat);
      alRespondre(resultat.bona);
    } catch (error) {
      setFallada((error as Error).message);
    } finally {
      setAvaluant(false);
    }
  };

  const segon = veredicte?.segon_resposta ?? pregunta.segon_resposta;

  return (
    <>
      <p className="questionari__pista">
        Escriu-ho amb les teves paraules. Una o dues frases n&apos;hi ha prou.
      </p>
      <label className="questionari__etiqueta-camp" htmlFor="resposta-oberta">
        La teva resposta
      </label>
      <textarea
        id="resposta-oberta"
        className="questionari__camp"
        rows={3}
        maxLength={600}
        value={text}
        disabled={avaluant || veredicte !== null}
        onChange={(event) => setText(event.target.value)}
        placeholder="Escriu aquí la teva resposta…"
      />

      {fallada ? (
        <div className="questionari__fallada" role="alert">
          <strong>No s&apos;ha pogut comprovar la resposta.</strong>
          <p>{fallada}</p>
        </div>
      ) : null}

      {veredicte ? (
        <div
          className={
            veredicte.bona
              ? "questionari__veredicte questionari__veredicte--be"
              : "questionari__veredicte questionari__veredicte--malament"
          }
          role="status"
        >
          <strong>{veredicte.missatge}</strong>
          {!veredicte.bona && segon !== null ? (
            <p>La resposta es diu al minut {formataTemps(segon)} del vídeo.</p>
          ) : null}
        </div>
      ) : null}

      <div className="questionari__peu">
        {veredicte ? (
          <button type="button" className="boto boto--principal" onClick={alContinuar}>
            {ultima ? "Acaba" : "Següent pregunta"}
          </button>
        ) : (
          <button
            type="button"
            className="boto boto--principal"
            onClick={() => void comprova()}
            disabled={!text.trim() || avaluant}
          >
            {avaluant ? "Comprovant…" : fallada ? "Torna-ho a provar" : "Comprova la resposta"}
          </button>
        )}
      </div>
    </>
  );
}

function Resultat({
  idLlico,
  encerts,
  total,
  alTancar,
  alRecomencar,
}: {
  idLlico: string;
  encerts: boolean[];
  total: number;
  alTancar: () => void;
  alRecomencar: () => void;
}) {
  const bones = encerts.filter(Boolean).length;
  const totes = total > 0 && bones === total;
  const { usuari, carregant } = useSessio();
  const [punts, setPunts] = useState<string | null>(null);
  const refEnviat = useRef(false);

  useEffect(() => {
    if (!usuari || refEnviat.current) return;
    refEnviat.current = true;
    ambReintent(() => desaResultatQuiz(idLlico, bones, total))
      .then(({ primer_intent, punts: guanyat }) => {
        if (!primer_intent) {
          setPunts("Només puntua el primer intent de cada qüestionari.");
          return;
        }
        if (guanyat.xp || guanyat.espurnes) {
          avisa(`+${guanyat.xp} XP`);
          setPunts(`Has guanyat +${guanyat.xp} XP i +${guanyat.espurnes} ✨.`);
          void refrescaResum();
        } else {
          setPunts("Aquesta vegada no has guanyat punts.");
        }
      })
      .catch((error: unknown) => {
        avisaFallada(error);
        setPunts("No s'han pogut guardar els punts.");
      });
  }, [usuari, idLlico, bones, total]);

  return (
    <div className="questionari__resultat" role="status">
      <p className="questionari__marcador">
        <strong>{bones}</strong> de {total}
      </p>
      <p className="questionari__comentari">
        {totes
          ? "Totes bé. Aquest vídeo ja l'entens."
          : bones === 0
            ? "Cap de bona aquesta vegada. Torna a mirar el vídeo i clica les paraules que no entenguis."
            : "Bona feina. Les que has fallat són les que val la pena tornar a escoltar."}
      </p>
      {usuari && punts ? <p className="questionari__punts">{punts}</p> : null}
      {!usuari && !carregant ? (
        <p className="questionari__punts">
          <Link href="/entra">Entra per guardar els punts</Link>
        </p>
      ) : null}
      <div className="questionari__peu">
        <button type="button" className="boto boto--principal" onClick={alTancar}>
          Torna al vídeo
        </button>
        <button type="button" className="boto boto--secundari" onClick={alRecomencar}>
          Repeteix el qüestionari
        </button>
      </div>
    </div>
  );
}

/**
 * Els estils del qüestionari viuen aquí, no a `globals.css`.
 *
 * React 19 puja els `<style>` amb `href` i `precedence` al `<head>` i no els repeteix
 * encara que el component es munti diverses vegades. Fer-ho així manté C-17 en els
 * seus fitxers i no toca el full d'estils compartit, que és de tothom.
 */
function EstilsQuestionari() {
  return (
    <style href="questionari-c17" precedence="medium">{`
.questionari::backdrop {
  background: rgba(23, 23, 28, 0.42);
  backdrop-filter: blur(2px);
}
.questionari {
  color: var(--text);
  overflow-wrap: anywhere;
  overscroll-behavior: contain;
  width: min(560px, calc(100vw - 32px));
  max-height: calc(100dvh - 48px);
  overflow-y: auto;
  background: var(--superficie);
  border: 1px solid var(--vora);
  border-radius: var(--radi);
  box-shadow: var(--ombra);
  padding: 20px;
}
.questionari:focus { outline: none; }
.questionari__capcalera {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.questionari__etiqueta {
  margin: 0;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--accent);
}
.questionari__titol { margin: 2px 0 0; font-size: 20px; }
.questionari__tanca {
  border: 1px solid var(--vora);
  background: var(--superficie-alta);
  color: var(--text-suau);
  border-radius: 999px;
  width: 30px;
  height: 30px;
  line-height: 1;
  flex: none;
}
.questionari__tanca:hover { background: var(--vora); }
.questionari__progres {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--vora);
}
.questionari__compta { font-size: 13px; color: var(--text-tenue); }
.questionari__punts { display: inline-flex; gap: 6px; }
.questionari__punt {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--vora-forta);
}
.questionari__punt--ara { background: var(--accent); }
.questionari__punt--be { background: #15803d; }
.questionari__punt--malament { background: var(--error); }
.questionari__cos { margin-top: 16px; display: flex; flex-direction: column; gap: 14px; }
.questionari__esquelet { display: flex; flex-direction: column; gap: 10px; }
.questionari__avis {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--radi-petit);
  background: var(--calid-fosc);
  color: var(--text-suau);
  font-size: 14px;
}
.questionari__pregunta { display: flex; flex-direction: column; gap: 14px; }
.questionari__enunciat { margin: 0; font-size: 17px; line-height: 1.4; }
.questionari__opcions { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.questionari__opcio {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  text-align: left;
  padding: 11px 13px;
  border: 1px solid var(--vora);
  border-radius: var(--radi-petit);
  background: var(--superficie);
  color: var(--text);
  font-size: 15px;
  transition: background 0.12s, border-color 0.12s;
}
.questionari__opcio:hover:not(:disabled) { background: var(--superficie-alta); border-color: var(--vora-forta); }
.questionari__opcio:disabled { cursor: default; opacity: 1; }
.questionari__lletra {
  flex: none;
  width: 22px;
  height: 22px;
  display: grid;
  place-items: center;
  border-radius: 999px;
  background: var(--superficie-alta);
  color: var(--text-tenue);
  font-size: 12px;
  font-weight: 650;
}
.questionari__marca { margin-left: auto; font-weight: 700; }
.questionari__opcio--bona {
  border-color: #86efac;
  background: #f0fdf4;
  color: #14532d;
}
.questionari__opcio--bona .questionari__lletra { background: #bbf7d0; color: #14532d; }
.questionari__opcio--dolenta {
  border-color: var(--error-vora);
  background: var(--error-fons);
  color: var(--error);
}
.questionari__opcio--dolenta .questionari__lletra { background: var(--error-vora); color: var(--error); }
.questionari__pista { margin: 0; font-size: 14px; color: var(--text-tenue); }
.questionari__etiqueta-camp { font-size: 13px; font-weight: 600; color: var(--text-suau); }
.questionari__camp {
  width: 100%;
  font: inherit;
  font-size: 15px;
  padding: 11px 13px;
  border: 1px solid var(--vora);
  border-radius: var(--radi-petit);
  background: var(--superficie);
  color: var(--text);
  resize: vertical;
}
.questionari__camp:focus-visible { border-color: var(--accent); }
.questionari__camp:disabled { background: var(--superficie-alta); color: var(--text-suau); }
.questionari__veredicte {
  padding: 11px 13px;
  border-radius: var(--radi-petit);
  border: 1px solid var(--vora);
  font-size: 15px;
}
.questionari__veredicte p { margin: 4px 0 0; font-size: 14px; }
.questionari__veredicte--be { background: #f0fdf4; border-color: #86efac; color: #14532d; }
.questionari__veredicte--malament { background: var(--error-fons); border-color: var(--error-vora); color: var(--error); }
.questionari__fallada {
  padding: 12px;
  border-radius: var(--radi-petit);
  background: var(--error-fons);
  border: 1px solid var(--error-vora);
  color: var(--error);
}
.questionari__fallada p { margin: 4px 0 10px; font-size: 14px; color: var(--text-suau); }
.questionari__peu { display: flex; flex-wrap: wrap; gap: 8px; }
.questionari__resultat { display: flex; flex-direction: column; gap: 10px; align-items: flex-start; }
.questionari__marcador { margin: 0; font-size: 15px; color: var(--text-tenue); }
.questionari__marcador strong { font-size: 40px; color: var(--accent); line-height: 1; }
.questionari__comentari { margin: 0; color: var(--text-suau); }
.questionari__punts { margin: 0; font-weight: 600; }
.questionari__punts a { color: var(--accent); }
@media (max-width: 520px) {
  .questionari { padding: 16px; width: calc(100vw - 16px); }
  .questionari__titol { font-size: 18px; }
}
`}</style>
  );
}
