import assert from "node:assert/strict";
import test from "node:test";
import { obteQuestionari, precarregaQuestionari } from "../src/lib/questionari.ts";

const incompleta = { enunciat: "On és el mercat?", opcions: [], segon_resposta: 0 };
const opcions = ["Un", "Dos", "Tres"].map((text, i) => ({ text, correcta: i === 1 }));
const dades = {
  codi: "ok",
  preguntes: [
    { enunciat: "Quants dies dura?", opcions, segon_resposta: 2 },
    { enunciat: "Quants firaires hi ha?", opcions, segon_resposta: 4 },
    { enunciat: "On és el mercat?", opcions, segon_resposta: 0 },
  ],
};

test("la precàrrega i les obertures comparteixen una sola petició per lliçó", async (t) => {
  const crides = t.mock.method(globalThis, "fetch", async () => Response.json(dades));
  precarregaQuestionari("mercat");
  assert.deepEqual(await obteQuestionari("mercat"), dades);
  await obteQuestionari("mercat");
  assert.equal(crides.mock.callCount(), 1);
  await obteQuestionari("fira");
  assert.equal(crides.mock.callCount(), 2);
});

test("els tres exercicis de la plantilla es conserven després de la precàrrega", async (t) => {
  const plantilla = { ...dades, codi: "plantilla" };
  const crides = t.mock.method(globalThis, "fetch", async () => Response.json(plantilla));
  precarregaQuestionari("fragments");
  await new Promise((resolve) => setImmediate(resolve));
  assert.deepEqual(await obteQuestionari("fragments"), plantilla);
  assert.equal(crides.mock.callCount(), 1);
});

test("un error o una plantilla incompleta permeten recuperar les tres preguntes", async (t) => {
  const respostes = [
    Response.json({ detail: { codi: "SENSE_SERVEI", missatge: "Torna-hi." } }, { status: 503 }),
    Response.json({ codi: "plantilla", preguntes: [incompleta] }),
    Response.json(dades),
  ];
  t.mock.method(globalThis, "fetch", async () => respostes.shift());
  await assert.rejects(obteQuestionari("prova"), { codi: "SENSE_SERVEI", message: "Torna-hi." });
  await assert.rejects(obteQuestionari("prova"), { codi: "DESCONEGUT" });
  assert.deepEqual(await obteQuestionari("prova"), dades);
});

test("rebutja tres preguntes si alguna no té opcions o té més d'una resposta bona", async (t) => {
  const respostes = [
    { ...dades, preguntes: [dades.preguntes[0], dades.preguntes[1], incompleta] },
    { ...dades, preguntes: dades.preguntes.map((p) => ({ ...p, opcions: p.opcions.map((o) => ({ ...o, correcta: true })) })) },
    dades,
  ];
  const crides = t.mock.method(globalThis, "fetch", async () => Response.json(respostes.shift()));
  await assert.rejects(obteQuestionari("format-vell"));
  await assert.rejects(obteQuestionari("format-vell"));
  assert.deepEqual(await obteQuestionari("format-vell"), dades);
  assert.equal(crides.mock.callCount(), 3);
  assert.ok(crides.mock.calls.every((crida) => crida.arguments[0] === "/api/questionari"));
});
