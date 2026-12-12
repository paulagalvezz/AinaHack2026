import assert from "node:assert/strict";
import test from "node:test";
import { obteResum } from "../src/lib/resum.ts";

const resum = { codi: "ok", resum: "El vídeo ens porta al mercat.", punts: ["Obre a les vuit."] };

test("demana el resum pel codi de la lliçó i permet reintentar un avís d'ALIA", async (t) => {
  const avís = { codi: "resposta_illegible", resum: "No s'ha pogut llegir el resum.", punts: [] };
  const respostes = [avís, resum];
  const peticions = t.mock.method(globalThis, "fetch", async () => Response.json(respostes.shift()));

  await assert.rejects(obteResum("mercat"), { codi: "RESPOSTA_ILLEGIBLE", message: avís.resum });
  assert.deepEqual(await obteResum("mercat"), resum);
  assert.equal(peticions.mock.callCount(), 2);
  for (const { arguments: [url, opcions] } of peticions.mock.calls) {
    assert.equal(url, "/api/resum");
    assert.equal(opcions.method, "POST");
    assert.deepEqual(JSON.parse(opcions.body), { id_llico: "mercat" });
  }
});

test("una resposta malformada no es mostra com a text de la lliçó", async (t) => {
  const respostes = [
    new Response("No és JSON"),
    Response.json({ ...resum, resum: "   " }),
    Response.json({ ...resum, punts: [{}] }),
  ];
  t.mock.method(globalThis, "fetch", async () => respostes.shift());
  for (let i = 0; i < 3; i++) {
    await assert.rejects(obteResum("mercat"), { codi: "RESPOSTA_ILLEGIBLE" });
  }
});

test("conserva el missatge del servidor quan encara no hi ha transcripció", async (t) => {
  const detail = { codi: "SENSE_TRANSCRIPCIO", missatge: "Encara no hi ha transcripció." };
  t.mock.method(globalThis, "fetch", async () => Response.json({ detail }, { status: 422 }));
  await assert.rejects(obteResum("buida"), { codi: detail.codi, message: detail.missatge });
});

test("informa d'una fallada de xarxa en català", async (t) => {
  t.mock.method(globalThis, "fetch", async () => { throw new TypeError("Failed to fetch"); });
  await assert.rejects(obteResum("mercat"), { codi: "XARXA", message: /contactar amb el servidor/ });
});
