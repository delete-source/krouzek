// Stav aplikace a Playground se skutečnými moduly; server, prohlížeč a Skulpt jsou falešné.
import { test, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "vite";

const settle = () => new Promise((r) => setImmediate(r));
const TASKS = [
  { id: "a", title: "A", text: "", level: 1, check: { run: false, code: ["for"] } },
  { id: "b", title: "B", text: "", level: 1, check: { code: [], cases: [{ in: [] }] } },
];

let vite, server, saved, reloaded, state, play;

before(async () => {
  vite = await createServer({
    server: { middlewareMode: true, watch: null, ws: false, hmr: false },
    appType: "custom",
    logLevel: "error",
  });
});
after(() => vite.close());

beforeEach(async (t) => {
  server = { nick: "Eva", down: [], code: { a: "uložený kód" } };
  saved = [];
  reloaded = 0;
  const local = new Map();
  Object.assign(globalThis, {
    window: {},
    addEventListener() {},
    location: { hash: "", reload: () => reloaded++ },
    localStorage: {
      getItem: (k) => local.get(k) ?? null,
      setItem: (k, v) => local.set(k, v),
      removeItem: (k) => local.delete(k),
    },
    document: { activeElement: null, getElementById: () => ({}) },
    setInterval() {},
    async fetch(path, init) {
      if (server.down.includes(path)) return Response.json({ error: "Server neodpovídá." }, { status: 503 });
      if (init?.method === "POST") {
        const body = JSON.parse(init.body);
        if (body.nick !== server.nick) return Response.json({ error: "Nejdřív se přihlas." }, { status: 401 });
        saved.push(body);
        return Response.json({ ok: true });
      }
      if (path === "/api/account/me") return Response.json({ nick: server.nick });
      if (!server.nick) return Response.json({ error: "Nejdřív se přihlas." }, { status: 401 });
      if (path === "/api/progress") return Response.json({ done: ["a"], code: server.code });
      return Response.json({
        version: 1,
        admin: false,
        topics: [{ id: "t", title: "T", unlocked: true, tasks: TASKS }],
      });
    },
  });
  vite.moduleGraph.invalidateAll();
  state = await vite.ssrLoadModule("/src/lib/state.svelte.js");
  play = await vite.ssrLoadModule("/src/lib/play.svelte.js");
});

for (const path of ["/api/progress", "/api/account/me"])
  test(`když selže ${path}, úkoly se neukážou a načtení se zopakuje`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    server.down = [path];
    await state.loadSafely();
    assert.equal(state.loadError.on, true);
    assert.equal(state.app.data, null);
    server.down = [];
    t.mock.timers.tick(4000);
    for (let i = 0; i < 20; i++) await settle();
    assert.equal(state.loadError.on, false);
    assert.equal(state.app.student, "Eva");
    play.openTask(TASKS[0]);
    assert.equal(play.play.code, "uložený kód");
  });

test("výpadek během práce žáka neodhlásí a nesmaže mu postup", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  await state.loadSafely();
  server.down = ["/api/account/me", "/api/progress"];
  await state.loadSafely();
  assert.equal(state.app.student, "Eva");
  assert.equal(state.app.taskCode.a, "uložený kód");
  assert.ok(state.done.has("a"));
});

test("po odhlášení ze serveru se neuložený kód pošle až po přihlášení stejného žáka", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  await state.loadSafely();
  play.openTask(TASKS[0]);
  play.setCode("nový kód");
  server.nick = null;
  await state.loadSafely();
  assert.equal(state.app.gate, true);
  server.nick = "Eva";
  await state.loadSafely();
  await settle();
  assert.equal(state.app.taskCode.a, "nový kód");
  assert.deepEqual(saved, [{ nick: "Eva", task: "a", code: "nový kód" }]);
  assert.equal(reloaded, 0);
});

test("kód jednoho žáka se nikdy neuloží jinému", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  await state.loadSafely();
  play.openTask(TASKS[0]);
  play.setCode("kód Evy");
  server.nick = "Petr";
  await state.loadSafely();
  t.mock.timers.tick(60000);
  await settle();
  assert.equal(reloaded, 1);
  assert.deepEqual(saved, []);
});

for (const [kdo, nick] of [
  ["nikdo", null],
  ["jiný žák", "Petr"],
])
  test(`když je v jiném panelu přihlášený ${kdo}, první uložení to pozná`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    await state.loadSafely();
    play.openTask(TASKS[0]);
    server.nick = nick;
    play.setCode("kód Evy");
    t.mock.timers.tick(1000);
    for (let i = 0; i < 20; i++) await settle();
    assert.deepEqual(saved, []);
    assert.equal(state.app.gate, nick === null); // odhlášený dostane bránu a kód mu zůstane
    assert.equal(state.saves.pending().a, nick === null ? "kód Evy" : undefined);
    assert.equal(reloaded, nick === null ? 0 : 1);
  });

// Falešný Skulpt: program běží, dokud ho test nedokončí.
function fakeSkulpt() {
  const run = {};
  globalThis.Sk = {
    builtinFiles: {},
    configure: (c) => Object.assign(run, c),
    compile(src) {
      if (src.includes("(((")) throw Object.assign(new Error("bad input on line 2"), { tp$name: "SyntaxError" });
    },
    misceval: { asyncToPromise: () => new Promise((ok, fail) => Object.assign(run, { ok, fail })) },
  };
  return run;
}

test("úkol se želvou s chybou v zápisu není splněný", async () => {
  fakeSkulpt();
  await state.load();
  state.done.clear();
  play.openTask(TASKS[0]);
  play.setCode("for i in x:\n    t.forward(((");
  await play.verify();
  assert.ok(!state.done.has("a"));
  assert.equal(play.play.out.at(-1).type, "SyntaxError");
  assert.equal(play.play.runErr.line, 2);
  play.setCode("for i in x:\n    t.forward(1)");
  await play.verify();
  assert.ok(state.done.has("a"));
});

for (const start of ["run", "verify"])
  test(`otevření jiného úkolu zastaví program (${start}) a nic z něj se nevypíše`, async () => {
    const skulpt = fakeSkulpt();
    await state.load();
    play.openTask(TASKS[1]);
    play.setCode("print(1)");
    play[start]();
    play.openTask(TASKS[0]);
    const before = JSON.stringify(play.play.out);
    assert.equal(play.play.running, true);
    skulpt.output("starý výstup");
    skulpt.ok();
    await settle();
    assert.equal(JSON.stringify(play.play.out), before);
    assert.equal(play.play.running, false);
    assert.ok(!state.done.has("b"));
    play.run();
    skulpt.output("nový výstup");
    assert.equal(play.play.out.at(-1).text, "nový výstup");
    skulpt.ok();
  });

test("input v opuštěném programu nepřidá pole do nového úkolu", async () => {
  const skulpt = fakeSkulpt();
  await state.load();
  play.openTask(TASKS[1]);
  play.run();
  skulpt.inputfun("Jméno? ");
  play.openTask(TASKS[0]);
  skulpt.inputfun("Věk? ");
  assert.equal(play.play.out.length, 1);
  skulpt.fail(new Error("STOP"));
  await settle();
  assert.equal(play.play.out.length, 1);
  assert.equal(play.play.running, false);
});
