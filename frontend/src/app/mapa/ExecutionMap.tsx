"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { Diagram } from "./Diagram";
import { SettingsForm } from "./Settings";
import { buildFlow, callsLabel, color, completedCalls, count, defaults, lessons, models, routes, units, type Route, type Step } from "./flow";
import styles from "./map.module.css";

const paths = {
  back: "M20 12H4m7-7-7 7 7 7",
  down: "M12 4v16m-7-7 7 7 7-7",
  sliders: "M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
  play: "M6 4Q6 2 8 3L21 11Q22 12 21 13L8 21Q6 22 6 20Z",
  pause: "M6 4h4v16H6zM14 4h4v16h-4z",
  reset: "M3 4v6h6M3 10a9 9 0 1 1 2 9",
  prev: "M5 5v14m14-14L9 12l10 7z",
  next: "M19 5v14M5 5l10 7-10 7z",
  expand: "M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6",
  close: "M5 5l14 14m0-14L5 19",
  code: "M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16",
  chart: "M4 20v-6m7 6V4m7 16V9",
  flow: "M3 3h7v7H3zM14 14h7v7h-7zM10 6h7v8",
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
};

function Icon({ name }: { name: keyof typeof paths }) {
  const solid = name === "play" || name === "pause";
  return <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill={solid ? "currentColor" : "none"} stroke="currentColor" strokeWidth={solid ? 0 : 1.8} strokeLinecap="round" strokeLinejoin="round">
    <path d={paths[name]} />
  </svg>;
}

function Summary({ flow, onSelect, route }: { flow: Step[][]; onSelect: (step: Step) => void; route: Route }) {
  const steps = flow.flat();
  const total = count(steps);
  const keys = [...new Set(steps.flatMap(step => step.model ? [step.model] : []))];
  return <section className={styles.summary}>
    <h2><Icon name="chart" /> Llamadas a AinaKIT</h2>
    <div className={styles.numbers}>
      <div className={styles.total}><strong>{total}</strong><span>Total estimado</span></div>
      <div className={styles.bars}>
        {keys.map(key => {
          const nodes = steps.filter(step => step.model === key);
          const n = count(nodes);
          return <button key={key} style={{ "--tint": models[key].color } as CSSProperties}
            onClick={() => onSelect(nodes[0])}>
            <span>{models[key].name}</span>
            <span className={styles.track}><i style={{ width: `${100 * n / (total || 1)}%` }} /></span>
            <b>{n}</b>
          </button>;
        })}
        {route === "upload" && <p>La subida solo prepara el archivo para reproducirlo. No llama a ningún modelo.</p>}
      </div>
    </div>
    <p>{route === "lesson" ? `${count(flow[2])} al preparar la lección · ${count(flow[4])} al consultar el texto` : route === "scripts" ? "SalamandraTA incluye segmentos y definiciones." : "El precálculo del catálogo se ejecuta por separado."}</p>
  </section>;
}

export function ExecutionMap() {
  const [route, setRoute] = useState<Route>("lesson");
  const [config, setConfig] = useState(defaults);
  const flow = useMemo(() => buildFlow(route, config), [route, config]);
  const [time, setTime] = useState(-1);
  const [playing, play] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [branch, setBranch] = useState(0);
  const [editing, edit] = useState(false);
  const [expanded, expand] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const info = useRef<HTMLElement>(null);
  const board = useRef<HTMLElement>(null);
  const details = useRef<HTMLDivElement>(null);

  const total = count(flow.flat());
  const done = time >= flow.length;
  const stage = Math.floor(time);
  const progress = time - stage;
  const firstModel = flow.findIndex(group => group.some(step => step.model));
  const index = time < 0 ? Math.max(firstModel, 0) : Math.min(stage, flow.length - 1);
  const group = flow[index];
  const selected = group[branch] ?? group[0];
  const completed = completedCalls(flow, time);

  useEffect(() => {
    if (!playing || done) return;
    let last = performance.now();
    let frame: number;
    function tick(now: number) {
      const elapsed = now - last;
      if (elapsed >= 30) {
        setTime(t => Math.min(flow.length, t + Math.min(elapsed, 150) * speed / 2200));
        last = now;
      }
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, done, speed, flow.length]);

  useEffect(() => {
    if (!expanded) return;
    board.current?.scrollIntoView({ block: "start" });
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") expand(false); };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [expanded]);

  function seek(t: number, lane = 0) {
    play(false);
    setBranch(lane);
    setTime(t);
  }

  function select(step: Step) {
    const i = flow.findIndex(group => group.includes(step));
    seek(i, flow[i].indexOf(step));
    if (!expanded && info.current && info.current.getBoundingClientRect().bottom > window.innerHeight) {
      info.current.scrollIntoView({ block: "nearest" });
    }
  }

  function toggle() {
    if (time < 0 || done) seek(0);
    play(!playing || done);
  }

  const lesson = lessons[config.lesson];
  const words = config.words + config.filtered;
  const scenario = route === "lesson" ? [
    lesson.title, config.prepared ? "Ya transcrito" : `${lesson.chunks} fragmentos`,
    units(words, "palabra"), units(config.phrases, "frase"),
    ...(config.cached ? ["Con caché"] : []),
  ] : route === "scripts" ? ["Ejemplo independiente", "Catalán → Español", units(config.segments, "segmento")] :
    ["URL o archivo", "Preparación para reproducir"];

  return <main className={styles.page} lang="es" data-wide={expanded}>
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link href="/" className={styles.brand}>
          <svg width="33" height="32" viewBox="0 0 33 32" aria-hidden="true" stroke="currentColor" strokeWidth="4.3" strokeLinecap="round">
            <path d="M3 14v5M10 8v16M17 3v26M24 9v14M31 14v4"/>
          </svg>
          AinaHack
        </Link>
        <nav aria-label="Recorridos">
          {(Object.keys(routes) as Route[]).map(key =>
            <button key={key} aria-pressed={key === route} onClick={() => { seek(-1); setRoute(key); }}>
              <Icon name={key === "lesson" ? "flow" : key === "upload" ? "upload" : "code"} /> {routes[key]}
            </button>
          )}
        </nav>
        <Link className={styles.back} href="/"><Icon name="back"/> Catálogo</Link>
      </div>
    </header>
    <div className={styles.inner}>
      <div className={styles.title}>
        <div>
          <h1>Mapa de ejecución</h1>
          <div className={styles.scenario}>{scenario.map(item => <span key={item}>{item}</span>)}</div>
        </div>
        {route !== "upload" && <button className={styles.secondary} onClick={() => {
          play(false);
          edit(true);
          dialog.current?.showModal();
        }}><Icon name="sliders" /> Configurar ejemplo</button>}
      </div>

      <section ref={board} className={styles.board} data-expanded={expanded} aria-label="Mapa del proyecto">
        <div className={styles.legend}>
          <span>Proceso local</span><span>Modelo AinaKIT</span>
        </div>
        <button className={styles.expand} aria-label={expanded ? "Cerrar vista ampliada" : "Ampliar mapa"} onClick={() => expand(!expanded)}>
          <Icon name={expanded ? "close" : "expand"} />
        </button>
        <Diagram flow={flow} selected={selected} onSelect={select} stage={stage} progress={progress} playing={playing && !done} />
        {expanded && <div className={styles.caption}><b>{selected.title}</b> · {selected.description}</div>}
        <div className={styles.controls}>
          <button className={styles.primary} onClick={toggle}>
            <Icon name={playing && !done ? "pause" : "play"}/>
            {done ? "Repetir" : playing ? "Pausar" : time < 0 ? "Simular" : "Continuar"}
          </button>
          <button aria-label="Reiniciar" title="Reiniciar" onClick={() => seek(-1)}><Icon name="reset" /></button>
          <button aria-label="Paso anterior" disabled={stage <= 0} onClick={() => seek(stage-1)}><Icon name="prev" /></button>
          <button aria-label="Paso siguiente" disabled={done} onClick={() => seek(stage+1)}><Icon name="next" /></button>
          <select aria-label="Velocidad" value={speed} onChange={e => setSpeed(Number(e.target.value))}>
            {[.5, 1, 1.5, 2].map(rate => <option key={rate} value={rate}>{rate}×</option>)}
          </select>
          <div className={styles.timeline}>
            <div className={styles.row}>
              <span>{done ? "Simulación completa" : time < 0 ? "Lista para simular" : `Paso ${index+1} de ${flow.length} · ${group.map(s => s.title).join(" + ")}`}</span>
              <span><b>{completed}</b> / {callsLabel(total)}</span>
            </div>
            <input aria-label="Progreso de la simulación" type="range" min="0" max={flow.length} step=".01"
              value={Math.max(0, time)} onChange={e => seek(Number(e.target.value))}
              style={{ "--percent": `${100 * Math.max(0, time) / flow.length}%`, caretColor: "transparent" } as CSSProperties} />
          </div>
          <button className={styles.toDetails} aria-label="Ver detalles y llamadas" onClick={() => {
            play(false);
            details.current?.scrollIntoView({ block: "start" });
          }}>
            <Icon name="down" /><span>Detalles</span>
          </button>
        </div>
      </section>

      <div ref={details} className={styles.details}>
        <Summary flow={flow} route={route} onSelect={select} />
        <section ref={info} className={styles.info} style={{ "--tint": color(selected) } as CSSProperties}>
          <div className={styles.row}>
            <h2><small>PASO {String(index+1).padStart(2,"0")}</small>{selected.title}</h2>
            <code>{selected.model ? models[selected.model].id : "Proceso local"}</code>
          </div>
          <p>{selected.description}</p>
          {selected.formula && <strong>{selected.formula} · {callsLabel(selected.calls)} en total</strong>}
          <div className={styles.source}><Icon name="code"/>{selected.source}</div>
        </section>
      </div>
      <p className={styles.note}>Selecciona un paso para ver su función y el código que lo ejecuta. Los recuentos son estimaciones sin reintentos. La simulación no consume llamadas a la API.</p>
    </div>
    <dialog ref={dialog} onClose={() => edit(false)} aria-labelledby="settings-title">
      {editing && <SettingsForm config={config} route={route} onClose={() => dialog.current?.close()}
        onApply={values => { setConfig(values); seek(-1); dialog.current?.close(); }} />}
    </dialog>
  </main>;
}
