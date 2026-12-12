import assert from "node:assert/strict";
import test from "node:test";
import { candidatsExplicacio, preparaSegment } from "../src/lib/paraules.ts";
import { anticipaExplicacio, obteExplicacio, obteExplicacioFrase } from "../src/lib/explicacions.ts";

test("finestra mòbil de 60 s, prioritat i mateixos mots que al subtítol", () => {
  const segments = [
    { inici: 0, fi: 10, text: "Ara" },
    { inici: 10, fi: 20, text: "De l'escola, escola!" },
    { inici: 70, fi: 80, text: "Demà" },
    { inici: 81, fi: 90, text: "Final" },
  ].map(preparaSegment);
  const candidats = (temps) => [...candidatsExplicacio(segments, temps)];
  assert.deepEqual(candidats(10).map(c => c.mot ?? c.frase),
    ["De l'escola, escola!", "escola", "Demà", "Demà", "De"]);
  assert.equal(candidats(82)[0].frase, "Final");
  assert.equal(candidats(0)[0].frase, "Ara");
  assert.deepEqual(candidats(90), []);
});

test("un sol treball en curs, clic immediat i reutilització per context", async (t) => {
  let ara = Date.now();
  t.mock.method(Date, "now", () => ara);
  const peticions = [];
  let acaba;
  const resposta = () => Response.json({ codi: "ok", explicacio: { terme: "casa" } });
  t.mock.method(globalThis, "fetch", async (_, opcions) => {
    peticions.push(JSON.parse(opcions.body));
    if (peticions.length === 1) return new Promise(resolve => { acaba = resolve; });
    return resposta();
  });
  const cua = [{ frase: "La casa" }, { frase: "La casa", mot: "casa" }];
  const fons = anticipaExplicacio("a", cua);
  const clic = obteExplicacioFrase("La casa", "a");
  ara += 3000;
  await anticipaExplicacio("a", cua);
  assert.equal(peticions.length, 1);
  await obteExplicacio("casa", "Una casa", "a");
  assert.equal(peticions.length, 2);
  acaba(resposta());
  await fons;
  assert.equal(await clic, await obteExplicacioFrase("La casa", "a"));
  await anticipaExplicacio("a", cua);
  await obteExplicacio("casa", "La casa", "a");
  await anticipaExplicacio("b", cua);
  assert.equal(peticions.length, 3);
  await obteExplicacioFrase("La casa", "b");
  assert.equal(peticions.length, 4);
});

test("una fallada frena el fons però deixa reintentar amb un clic", async (t) => {
  let ara = Date.now() + 60000;
  t.mock.method(Date, "now", () => ara);
  let intents = 0;
  t.mock.method(globalThis, "fetch", async () => {
    intents++;
    if (intents === 1) return new Response(null, { status: 503 });
    return Response.json({ codi: "ok", explicacio: { terme: "mar" } });
  });
  const cua = [{ frase: "El mar" }];
  await anticipaExplicacio("c", cua);
  ara += 5000;
  await anticipaExplicacio("c", cua);
  assert.equal(intents, 1);
  assert.equal((await obteExplicacioFrase("El mar", "c")).terme, "mar");
  assert.equal(intents, 2);
});
