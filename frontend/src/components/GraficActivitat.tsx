"use client";

const DIES = ["dg", "dl", "dt", "dc", "dj", "dv", "ds"];
const AMPLE = 70;
const ALT = 120;

export function GraficActivitat({ dies }: { dies: { data: string; xp: number }[] }) {
  const maxim = Math.max(10, ...dies.map((dia) => dia.xp));
  const total = dies.reduce((suma, dia) => suma + dia.xp, 0);

  return (
    <svg
      className="grafic"
      viewBox={`0 0 ${AMPLE * dies.length} ${ALT + 44}`}
      role="img"
      aria-labelledby="grafic-titol"
    >
      <title id="grafic-titol">{`XP dels últims 7 dies: ${total} en total`}</title>
      {dies.map((dia, i) => {
        const alcada = Math.max(3, (dia.xp / maxim) * ALT);
        const x = i * AMPLE + 14;
        const nom = DIES[new Date(`${dia.data}T12:00:00`).getDay()];
        return (
          <g key={dia.data} className="grafic__dia" tabIndex={0} aria-label={`${nom}: ${dia.xp} XP`}>
            <title>{`${nom} ${dia.data}: ${dia.xp} XP`}</title>
            <rect className="grafic__fons" x={x - 6} y={0} width={AMPLE - 16} height={ALT + 44} rx={8} />
            <rect
              className={dia.xp ? "grafic__barra" : "grafic__barra grafic__barra--buida"}
              x={x}
              y={ALT + 14 - alcada}
              width={AMPLE - 28}
              height={alcada}
              rx={6}
            />
            <text className="grafic__valor" x={x + (AMPLE - 28) / 2} y={Math.max(12, ALT + 8 - alcada)}>
              {dia.xp}
            </text>
            <text className="grafic__etiqueta" x={x + (AMPLE - 28) / 2} y={ALT + 36}>
              {nom}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
