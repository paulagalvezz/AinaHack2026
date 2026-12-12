import test from "node:test";
import assert from "node:assert/strict";
import { buildFlow, completedCalls, count, defaults } from "../src/app/mapa/flow.ts";

function breakdown(route, config = {}) {
  const steps = buildFlow(route, { ...defaults, ...config }).flat();
  const totals = {};
  for (const { model, calls } of steps) {
    if (model) totals[model] = (totals[model] ?? 0) + calls;
  }
  return totals;
}

test("el precálculo cuenta fragmentos de audio antes de fusionar el texto", () => {
  assert.deepEqual(breakdown("lesson"), { whisper: 39, alia: 2, matxa: 3 });
  assert.equal(breakdown("lesson", { lesson: 1 }).whisper, 5);
});

test("la caché del catálogo es independiente de las consultas", () => {
  assert.deepEqual(breakdown("lesson", { prepared: true }), { whisper: 0, alia: 2, matxa: 3 });
  assert.deepEqual(breakdown("lesson", { cached: true }), { whisper: 39, alia: 0, matxa: 0 });
  assert.equal(count(buildFlow("lesson", { ...defaults, cached: true, prepared: true }).flat()), 0);
});

test("las palabras filtradas conservan las dos velocidades de Matxa", () => {
  assert.deepEqual(breakdown("lesson", { words: 0, filtered: 2, phrases: 1 }),
    { whisper: 39, alia: 1, matxa: 5 });
});

test("los scripts suman las dos traducciones y cuentan el test como una llamada", () => {
  assert.deepEqual(breakdown("scripts"), { whisper: 6, salamandra: 13, alia: 2 });
  assert.deepEqual(breakdown("scripts", { stored: true, quiz: false, extras: true, definitions: 2 }),
    { whisper: 0, salamandra: 14, alia: 5 });
});

test("la subida de un vídeo propio no invoca modelos", () => {
  assert.deepEqual(breakdown("upload"), {});
});

test("el contador suma ambas ramas y permite retroceder sin duplicar llamadas", () => {
  const flow = buildFlow("lesson", defaults);
  assert.deepEqual(flow[4].map(step => step.model), ["alia", "matxa"]);
  assert.deepEqual([-1, 0, 2, 3, 4.5, 5, 6, 2].map(time => completedCalls(flow, time)),
    [0, 0, 0, 39, 41, 44, 44, 0]);
});
