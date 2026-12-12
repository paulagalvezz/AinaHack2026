import { useState } from "react";
import { buildFlow, callsLabel, count, defaults, lessons, type Route, type Settings } from "./flow";
import styles from "./map.module.css";

type Props = {
  route: Route;
  config: Settings;
  onApply: (next: Settings) => void;
  onClose: () => void;
};

export function SettingsForm({ route, config, onApply, onClose }: Props) {
  const [values, update] = useState(config);
  const total = count(buildFlow(route, values).flat());

  function number(key: keyof Settings, label: string, min = 0) {
    return <label>{label}
      <input type="number" min={min} max="999" required value={Number.isNaN(values[key]) ? "" : values[key] as number}
        onChange={e => update({ ...values, [key]: e.target.valueAsNumber })} />
    </label>;
  }
  function toggle(key: keyof Settings, label: string) {
    return <label>{label}
      <input type="checkbox" checked={!!values[key]} onChange={e => update({ ...values, [key]: e.target.checked })} />
    </label>;
  }

  return <form className={styles.form} onSubmit={e => { e.preventDefault(); onApply(values); }}>
    <div className={styles.row}><h2 id="settings-title">Configurar simulación</h2>
      <button type="button" aria-label="Cerrar" onClick={onClose}>×</button></div>
    {route === "lesson" ? <>
      <label>Vídeo
        <select value={values.lesson} onChange={e => update({ ...values, lesson: Number(e.target.value) })}>
          {lessons.map(({ title, chunks }, i) => <option key={i} value={i}>{title} · {chunks} cortes</option>)}
        </select>
      </label>
      {toggle("prepared", "Lección ya transcrita")}
      <p>Cada consulta es distinta. Las palabras filtradas, como «el», solo generan audio.</p>
      {number("words", "Palabras con significado")}
      {number("filtered", "Palabras filtradas")}
      {number("phrases", "Frases completas")}
      {toggle("cached", "Explicaciones y audios ya en caché")}
    </> : <>
      <p>Ejemplo de uso de los scripts con traducción del catalán al español.</p>
      {number("windows", "Ventanas de voz", 1)}
      {toggle("stored", "Transcripción guardada en SQLite")}
      {number("segments", "Segmentos que se traducen", 1)}
      {number("definitions", "Palabras que se definen")}
      {toggle("quiz", "Generar un test")}
      {toggle("extras", "Añadir los tres análisis de frase")}
    </>}
    <p>Estimación sin reintentos. La simulación no envía peticiones a AinaKIT.</p>
    <div className={styles.row}>
      <button type="button" onClick={() => update(defaults)}>Restablecer</button>
      <button className={styles.primary} type="submit">Aplicar {Number.isFinite(total) && total >= 0 && `· ${callsLabel(total)}`}</button>
    </div>
  </form>;
}
