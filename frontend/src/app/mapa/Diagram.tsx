import { memo, useEffect, useRef, useState, type CSSProperties } from "react";
import { callsLabel, color, type Step } from "./flow";
import { Tile } from "./Tile";
import styles from "./map.module.css";

const StaticTile = memo(Tile);

type Props = {
  flow: Step[][];
  selected: Step;
  onSelect: (step: Step) => void;
  stage: number;
  progress: number;
  playing: boolean;
};

function layout(flow: Step[][], width: number, height: number, vertical: boolean) {
  const points = flow.map((group, i) => group.map((step, j) => ({
    x: vertical ? width * (j + .5) / group.length : width * (i + .5) / flow.length,
    y: vertical ? height * (i + .5) / flow.length : height * (j + .5) / group.length,
    step, i, j,
  })));
  const links = points.slice(1).flatMap((group, i) => points[i].flatMap(a => group.map(b => {
    const midX = (a.x + b.x) / 2;
    const midY = (a.y + b.y) / 2;
    const tint = b.step.model ? color(b.step) : a.step.model ? color(a.step) : color(b.step);
    const endY = b.y - (b.step.model ? 64 : 43);
    const d = vertical
      ? `M${a.x} ${a.y+65} C${a.x} ${midY+9} ${b.x} ${midY+9} ${b.x} ${endY}`
      : `M${a.x} ${a.y} H${midX-23} C${midX+17} ${a.y} ${midX-17} ${b.y} ${midX+23} ${b.y} H${b.x}`;
    const angle = Math.atan2(b.y - a.y, 6) * 180 / Math.PI;
    return { d, tint, stage: i, midX, midY, angle };
  })));
  return { points: points.flat(), links };
}

export function Diagram({ flow, selected, onSelect, stage, progress, playing }: Props) {
  const board = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const [{ width, height, vertical }, resize] = useState({ width: 1200, height: 440, vertical: false });
  const scene = useRef<ReturnType<typeof import("./packets").createPackets> | null>(null);
  const { points, links } = layout(flow, width, height, vertical);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width && height) resize({ width, height, vertical: matchMedia("(max-width: 906px)").matches });
    });
    observer.observe(board.current!);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!vertical || !playing) return;
    follow.current = true;
    const stopFollowing = () => { follow.current = false; };
    window.addEventListener("wheel", stopFollowing, { passive: true });
    window.addEventListener("touchmove", stopFollowing, { passive: true });
    window.addEventListener("keydown", stopFollowing);
    return () => {
      window.removeEventListener("wheel", stopFollowing);
      window.removeEventListener("touchmove", stopFollowing);
      window.removeEventListener("keydown", stopFollowing);
    };
  }, [vertical, playing]);

  useEffect(() => {
    if (vertical && playing && stage >= 0 && follow.current) {
      board.current?.querySelector('[data-active="true"]')?.scrollIntoView({
        block: "center",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    }
  }, [stage, playing, vertical]);

  useEffect(() => {
    if (stage < 0 || stage >= flow.length - 1 || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let live = true;
    const paths = Array.from(board.current!.querySelectorAll<SVGPathElement>(`[data-stage="${stage}"]`));
    import("./packets").then(({ createPackets }) => {
      if (live) scene.current = createPackets(overlay.current!, paths, width, height);
    });
    return () => {
      live = false;
      scene.current?.dispose();
      scene.current = null;
    };
  }, [stage, flow, width, height]);

  useEffect(() => {
    scene.current?.draw(progress);
  }, [progress]);

  return (
    <div className={styles.diagram} ref={board} style={{ "--stages": flow.length } as CSSProperties}>
      <svg className={styles.wires} width="100%" height="100%" aria-hidden="true">
        {links.map(({ d, tint, stage: from, midX, midY, angle }, i) => (
          <g key={i} style={{ color: tint }} opacity={stage < 0 || stage >= from ? 1 : .45}>
            <path d={d} stroke="currentColor" strokeOpacity=".12" strokeWidth="6" fill="none" />
            <path d={d} data-color={tint} data-stage={from} data-vertical={vertical}
              stroke="currentColor" strokeOpacity=".72" strokeWidth="1.5" fill="none" />
            {!vertical && <path transform={`translate(${midX} ${midY}) rotate(${angle})`} d="M-5 -5L1 0L-5 5" stroke="currentColor" strokeWidth="2" fill="none" />}
          </g>
        ))}
      </svg>
      <div className={styles.overlay} ref={overlay} aria-hidden="true" />
      {points.map(({ x, y, step, i, j }) => {
        const number = String(i + 1).padStart(2, "0") + (flow[i].length > 1 ? "ab"[j] : "");
        return (
          <button key={number} className={styles.node} data-active={stage === i}
            data-playing={playing && stage === i && (!step.model || step.calls > 0)} data-model={!!step.model}
            style={{ left: x, top: y, "--tint": color(step) } as CSSProperties}
            aria-pressed={selected === step} onClick={() => onSelect(step)}>
            {step.model && <span className={styles.badge}>
              {stage === i && step.calls > 0 && `${Math.floor(progress * step.calls)} / `}{callsLabel(step.calls)}
            </span>}
            <span className={styles.tile}><StaticTile step={step} /></span>
            <strong><small>{number}</small>{step.title}</strong>
            <span className={styles.subtitle}>{step.subtitle}</span>
          </button>
        );
      })}
    </div>
  );
}
