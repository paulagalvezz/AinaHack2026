import assert from "node:assert/strict";
import test from "node:test";
import { obteIdiomes, obteIdiomesOrdenats, obteTraduccio, tradueixText } from "../src/lib/traduccio.ts";

const idiomes = [{ codi: "es", nom: "Castellà" }, { codi: "en", nom: "Anglès" }];
const traduccio = { idioma: "en", codi: "ok", segments: [{ inici: 0, fi: 2, text: "Good morning." }] };

test("consulta idiomes i envia lliçó i idioma sense modificar l'identificador", async (t) => {
  const respostes = [idiomes, traduccio];
  const peticions = t.mock.method(globalThis, "fetch", async () => Response.json(respostes.shift()));
  assert.deepEqual(await obteIdiomes(), idiomes);
  assert.deepEqual(await obteTraduccio("llico/amb espais?", "en"), traduccio);
  const [url, opcions] = peticions.mock.calls[1].arguments;
  assert.equal(url, "/api/traduccio");
  assert.equal(opcions.method, "POST");
  assert.deepEqual(JSON.parse(opcions.body), { id_llico: "llico/amb espais?", idioma: "en" });
});

test("un error es pot reintentar i una resposta d'un altre idioma es rebutja", async (t) => {
  const respostes = [
    Response.json({ detail: { codi: "SENSE_SERVEI", missatge: "El servei no respon." } }, { status: 503 }),
    Response.json({ ...traduccio, idioma: "es" }),
    Response.json(traduccio),
  ];
  t.mock.method(globalThis, "fetch", async () => respostes.shift());
  await assert.rejects(obteTraduccio("mercat", "en"), { message: "El servei no respon." });
  await assert.rejects(obteTraduccio("mercat", "en"), { message: "No s'ha pogut llegir la traducció del servidor." });
  assert.deepEqual(await obteTraduccio("mercat", "en"), traduccio);
});

test("la llista és única i ordenada, i el text lliure va a /api/traduccio/text", async (t) => {
  const respostes = [idiomes, { traduccio: "Good morning", idioma: "en" }];
  const peticions = t.mock.method(globalThis, "fetch", async () => Response.json(respostes.shift()));
  assert.deepEqual((await obteIdiomesOrdenats()).map(({ codi }) => codi), ["en", "es"]);
  await obteIdiomesOrdenats();
  assert.deepEqual(await tradueixText("Bon dia", "en"), { traduccio: "Good morning", idioma: "en" });
  assert.equal(peticions.mock.callCount(), 2);
  const [url, opcions] = peticions.mock.calls[1].arguments;
  assert.equal(url, "/api/traduccio/text");
  assert.deepEqual(JSON.parse(opcions.body), { text: "Bon dia", idioma: "en" });
});
