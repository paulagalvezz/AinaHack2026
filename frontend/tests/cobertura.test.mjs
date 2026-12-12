import assert from "node:assert/strict";
import test from "node:test";
import { coberturaCompleta, desaCobertura, fusionaCobertura, recuperaCobertura } from "../src/lib/cobertura.ts";

function temps(rangs) {
  return { length: rangs.length, start: (i) => rangs[i][0], end: (i) => rangs[i][1] };
}

test("saltar al final deixa el buit sense veure i no completa la lliçó", () => {
  const rangs = fusionaCobertura([[0, 2]], temps([[9, 10]]), 10);
  assert.deepEqual(rangs, [[0, 2], [9, 10]]);
  assert.equal(coberturaCompleta(rangs, 10), false);
  assert.equal(coberturaCompleta(fusionaCobertura([], temps([]), 10), 10), false);
});

test("repetir el mateix fragment no acumula una durada falsa", () => {
  let rangs = [[0, 2]];
  for (let i = 0; i < 10; i++) rangs = fusionaCobertura(rangs, temps([[0, 2]]), 10);
  assert.deepEqual(rangs, [[0, 2]]);
  assert.equal(coberturaCompleta(rangs, 10), false);
});

test("veure els buits en qualsevol ordre completa la cobertura", () => {
  const parcial = fusionaCobertura([[0, 2], [9, 10]], temps([[4, 9]]), 10);
  assert.equal(coberturaCompleta(parcial, 10), false);
  const completa = fusionaCobertura(parcial, temps([[2, 4]]), 10);
  assert.deepEqual(completa, [[0, 10]]);
  assert.equal(coberturaCompleta(completa, 10), true);
});

test("tolera només cinquanta mil·lisegons als extrems i unions", () => {
  assert.equal(coberturaCompleta(fusionaCobertura([], temps([[0.04, 5], [5.04, 9.96]]), 10), 10), true);
  assert.equal(coberturaCompleta(fusionaCobertura([], temps([[0.06, 10]]), 10), 10), false);
  assert.equal(coberturaCompleta(fusionaCobertura([], temps([[0, 9.94]]), 10), 10), false);
  assert.equal(coberturaCompleta(fusionaCobertura([], temps([[0, 4], [4.1, 10]]), 10), 10), false);
  assert.equal(coberturaCompleta([], 0), false);
});

test("la mateixa pestanya recupera cobertura separada per usuari, lliçó i durada", (t) => {
  const dades = new Map();
  const original = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: {
    getItem: (clau) => dades.get(clau) ?? null,
    setItem: (clau, valor) => dades.set(clau, valor),
  } });
  t.after(() => {
    if (original) Object.defineProperty(globalThis, "sessionStorage", original);
    else delete globalThis.sessionStorage;
  });
  desaCobertura("1:mercat", 10, [[0, 5]]);
  assert.deepEqual(recuperaCobertura("1:mercat", 10), [[0, 5]]);
  assert.deepEqual(recuperaCobertura("2:mercat", 10), []);
  assert.deepEqual(recuperaCobertura("1:fira", 10), []);
  assert.deepEqual(recuperaCobertura("1:mercat", 20), []);
  assert.equal(coberturaCompleta(fusionaCobertura(recuperaCobertura("1:mercat", 10), temps([[5, 10]]), 10), 10), true);
  dades.set("cobertura-v1:1:mercat", "json trencat");
  assert.deepEqual(recuperaCobertura("1:mercat", 10), []);
});
