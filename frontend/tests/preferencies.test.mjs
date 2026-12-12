import assert from "node:assert/strict";
import test from "node:test";
import { suggereixIdioma, triaIdioma } from "../src/lib/preferencies.ts";

test("useIdioma: primer l'usuari, després localStorage, després castellà", () => {
  assert.equal(triaIdioma("fr", "en"), "fr");
  assert.equal(triaIdioma(null, "en"), "en");
  assert.equal(triaIdioma(undefined, null), "es");
});

test("el registre suggereix l'idioma desat, després el del navegador, després castellà", () => {
  const suportats = ["es", "fr", "en", "pt", "ca-valencia"];
  assert.equal(suggereixIdioma("en", ["fr-FR"], suportats), "en");
  assert.equal(suggereixIdioma(null, ["fr-FR", "en"], suportats), "fr");
  assert.equal(suggereixIdioma("xx", ["ca-Valencia"], suportats), "ca-valencia");
  assert.equal(suggereixIdioma(null, ["ja"], suportats), "es");
});
