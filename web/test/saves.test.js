import { test } from "node:test";
import assert from "node:assert/strict";
import { createSaveQueue } from "../src/lib/saves.js";

const settle = () => new Promise((r) => setImmediate(r));
const httpError = (status) => Object.assign(new Error("chyba " + status), { status });

// Fronta s falešným serverem: každý požadavek čeká, dokud ho test nedokončí.
function setup(t) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const sent = [],
    errors = [];
  const queue = createSaveQueue(
    (id, code, keepalive) => new Promise((ok, fail) => sent.push({ id, code, keepalive, ok, fail })),
    (id, err) => errors.push(err ? `${id}: ${err.message}` : ""),
  );
  const tick = async (ms) => {
    t.mock.timers.tick(ms);
    await settle();
  };
  return { queue, sent, errors, tick };
}
const ids = (sent) => sent.map((x) => x.id + "=" + x.code);

test("rychlé psaní ve dvou úkolech uloží oba", async (t) => {
  const { queue, sent, tick } = setup(t);
  queue.set("a", "1");
  await tick(500);
  queue.set("b", "2");
  await tick(1000);
  assert.deepEqual(ids(sent), ["a=1", "b=2"]);
});

test("neúspěch se opakuje po 5 s a hláška zmizí, až je uložené všechno", async (t) => {
  const { queue, sent, errors, tick } = setup(t);
  queue.set("a", "1");
  await tick(1000);
  sent[0].fail(new TypeError("síť"));
  await settle();
  assert.equal(errors.at(-1), "a: síť");
  queue.set("b", "2");
  await tick(1000);
  assert.deepEqual(ids(sent), ["a=1", "a=1", "b=2"]);
  sent[1].fail(httpError(503));
  sent[2].ok();
  await settle();
  assert.equal(errors.at(-1), "a: chyba 503");
  await tick(5000);
  assert.deepEqual(ids(sent).slice(3), ["a=1"]);
  sent[3].ok();
  await settle();
  assert.equal(errors.at(-1), "");
  await tick(60000);
  assert.equal(sent.length, 4);
});

test("úprava během ukládání se uloží potom, nikdy souběžně", async (t) => {
  const { queue, sent, tick } = setup(t);
  queue.set("a", "1");
  await tick(1000);
  queue.set("a", "2");
  await tick(1000);
  assert.deepEqual(ids(sent), ["a=1"]);
  sent[0].ok();
  await settle();
  assert.deepEqual(ids(sent), ["a=1", "a=2"]);
  assert.deepEqual(queue.pending(), { a: "2" });
  sent[1].ok();
  await settle();
  assert.deepEqual(queue.pending(), {});
});

test("odmítnutý kód se neposílá pořád dokola, jen po úpravě nebo novém přihlášení", async (t) => {
  for (const status of [400, 401, 404, 413]) {
    const { queue, sent, errors, tick } = setup(t);
    queue.set("a", "dlouhý");
    await tick(1000);
    sent[0].fail(httpError(status));
    await settle();
    await tick(60000);
    assert.equal(sent.length, 1);
    assert.equal(errors.at(-1), "a: chyba " + status);
    queue.retry();
    assert.equal(sent.length, 2);
    sent[1].fail(httpError(status));
    await settle();
    queue.set("a", "ok");
    await tick(1000);
    sent[2].ok();
    await settle();
    assert.equal(errors.at(-1), "");
    t.mock.timers.reset();
  }
});

test("flush počká na všechno včetně úprav během ukládání", async (t) => {
  const { queue, sent } = setup(t);
  queue.set("a", "1");
  let finished = false;
  queue.flush().then(() => (finished = true));
  queue.set("a", "2");
  sent[0].ok();
  await settle();
  assert.equal(finished, false);
  sent[1].ok();
  await settle();
  assert.equal(finished, true);
});

test("při odchodu ze stránky jde všechno, keepalive jen do limitu 64 KiB", async (t) => {
  const { queue, sent, tick } = setup(t);
  queue.set("a", "á".repeat(20000));
  queue.set("b", "á".repeat(20000));
  await tick(1000);
  queue.set("c", "c");
  queue.leave();
  assert.deepEqual(
    sent.slice(2).map((x) => [x.id, x.keepalive]),
    [
      ["c", true],
      ["b", true],
      ["a", false],
    ],
  );
  // starší odpověď nesmí označit novější kód za uložený
  queue.set("c", "novější");
  sent[2].ok();
  await settle();
  assert.equal(queue.pending().c, "novější");
});
