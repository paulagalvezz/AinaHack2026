import assert from "node:assert/strict";
import test from "node:test";
import { desaIdioma, idiomaPreferit, obteIdiomes, obteTraduccio } from "../src/lib/traduccio.ts";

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

test("prioritza elecció desada, després navegador i finalment castellà", (t) => {
  const originals = ["localStorage", "navigator"].map((clau) => [clau, Object.getOwnPropertyDescriptor(globalThis, clau)]);
  const dades = new Map();
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: {
    getItem: (clau) => dades.get(clau) ?? null,
    setItem: (clau, valor) => dades.set(clau, valor),
  } });
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { languages: ["en-GB"] } });
  t.after(() => originals.forEach(([clau, descriptor]) => {
    if (descriptor) Object.defineProperty(globalThis, clau, descriptor);
    else delete globalThis[clau];
  }));
  assert.equal(idiomaPreferit(idiomes), "en");
  desaIdioma("es");
  assert.equal(idiomaPreferit(idiomes), "es");
  desaIdioma("ja");
  assert.equal(idiomaPreferit(idiomes), "en");
  navigator.languages = ["ca-ES"];
  assert.equal(idiomaPreferit(idiomes), "es");
});
