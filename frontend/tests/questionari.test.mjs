import assert from "node:assert/strict";
import test from "node:test";
import { avaluaResposta, obteQuestionari, precarregaQuestionari } from "../src/lib/questionari.ts";

const oberta = { enunciat: "On és el mercat?", opcions: [], segon_resposta: 0 };
const opcions = ["Un", "Dos", "Tres"].map((text, i) => ({ text, correcta: i === 1 }));
const dades = {
  codi: "ok",
  preguntes: [
    { enunciat: "Quants dies dura?", opcions, segon_resposta: 2 },
    { enunciat: "Quants firaires hi ha?", opcions, segon_resposta: 4 },
    oberta,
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
    Response.json({ codi: "plantilla", preguntes: [oberta] }),
    Response.json(dades),
  ];
  t.mock.method(globalThis, "fetch", async () => respostes.shift());
  await assert.rejects(obteQuestionari("prova"), { codi: "SENSE_SERVEI", message: "Torna-hi." });
  assert.equal((await obteQuestionari("prova")).codi, "plantilla");
  assert.deepEqual(await obteQuestionari("prova"), dades);
});

test("l'avaluació envia l'enunciat mostrat i conserva el veredicte de dubte", async (t) => {
  const dubte = { bona: true, segur: false, missatge: "Te la donem per bona.", segon_resposta: null };
  const crides = t.mock.method(globalThis, "fetch", async () => Response.json(dubte));
  assert.deepEqual(await avaluaResposta("mercat", oberta.enunciat, "A la plaça"), dubte);
  const [url, opcions] = crides.mock.calls[0].arguments;
  assert.equal(url, "/api/questionari/avalua");
  assert.equal(opcions.method, "POST");
  assert.deepEqual(JSON.parse(opcions.body), {
    id_llico: "mercat", enunciat: oberta.enunciat, resposta: "A la plaça",
  });
});
