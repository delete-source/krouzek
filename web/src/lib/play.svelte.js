// Playground: otevřený úkol, kód, výstup konzole a spouštění programu.
import { api } from "./api.js";
import { store } from "./text.js";
import { app, done, saves, setDone, nextTask, topicOfTask } from "./state.svelte.js";
import { missingParts } from "./check.js";
import { OUT_MAX, trimOutput } from "./output.js";
import { pythonReady, runPython, compileError, pyErrorInfo, hintFor, errorReport } from "./python.js";

export const play = $state({
  open: false,
  task: null, // otevřený úkol, nebo null pro volné hraní
  code: store.get("krouzek-code") ?? 'jmeno = input("Jak se jmenuješ? ")\nprint(f"Ahoj {jmeno}!")',
  out: [{ t: "text", cls: "hint", text: "Napiš kód a zmáčkni Spustit." }], // položky konzole, viz write()
  running: false,
  turtle: false, // ukázat plátno želvy
  runErr: null, // chyba z posledního běhu pro vlnku v editoru: { line, kind, text }
});

let lastFocus = null,
  stopRequested = false,
  abandoned = false, // běžící program patří k něčemu, co už žák zavřel: nesmí nic vypsat
  pendingInput = null;

// ---------- otevření a úkoly ----------
export function openPlay(src) {
  if (typeof src === "string") setCode(src);
  play.runErr = null;
  lastFocus = document.activeElement;
  play.open = true;
}

export function closePlay() {
  if (!play.open) return;
  play.open = false;
  lastFocus?.focus?.({ preventScroll: true });
}

// Volné hraní (Playground, Zkusit, Spojení): případný úkol nejdřív opustit.
export function openFree(src) {
  if (play.task) leaveTask();
  else if (typeof src === "string" && play.running) {
    abandonRun();
    play.out = [];
  }
  openPlay(src);
}

// Dva programy naráz Skulpt neumí: running zůstane zapnuté, dokud se starý opravdu nezastaví.
function abandonRun() {
  if (play.running) {
    abandoned = true;
    stop();
  }
  play.turtle = false;
}

// Každý úkol má vlastní kód: u žáka na serveru, u učitele v prohlížeči.
export function openTask(x) {
  abandonRun();
  play.task = x;
  play.code =
    (app.student ? app.taskCode[x.id] : store.get("krouzek-task-" + x.id)) ??
    (x.starter || `# ${x.title}\n# ${x.text.replace(/`/g, "")}\n\n`);
  play.out = [
    {
      t: "text",
      cls: "hint",
      text: x.check
        ? "Napiš program, vyzkoušej ho tlačítkem Spustit a pak zmáčkni Ověřit."
        : "Tenhle úkol si odškrtni sám v seznamu úkolů.",
    },
  ];
  openPlay();
}

function leaveTask() {
  abandonRun();
  saves.flush();
  play.task = null;
  play.code = store.get("krouzek-code") ?? "";
  play.out = [];
}

// ---------- ukládání kódu ----------
export function setCode(v) {
  play.code = v;
  play.runErr = null;
  const x = play.task;
  if (x && app.student) {
    app.taskCode[x.id] = v;
    saves.set(x.id, v);
    return;
  }
  store.set(x ? "krouzek-task-" + x.id : "krouzek-code", v);
}

addEventListener("pagehide", () => saves.leave());

export async function logoutStudent() {
  await saves.flush();
  if (Object.keys(saves.pending()).length && !confirm("Kód některého úkolu se nepodařilo uložit. Odhlásit i tak?"))
    return;
  try {
    await api("/api/account/logout");
  } catch {}
  location.reload(); // čistý stav: na sdíleném PC nesmí po žákovi nic zůstat
}

// ---------- konzole ----------
// Položky: { t: "text", text, cls } | { t: "input", resolve } | { t: "error", ...errorReport }
//          | { t: "result", ok, text, next } | { t: "got", text }
let outSize = 0; // po vymazání výpisu vyjde větší, trimOutput ho pak opraví
export function write(text, cls = "") {
  const last = play.out[play.out.length - 1];
  if (last?.t === "text" && last.cls === cls)
    last.text += text; // print po znacích nesmí vyrobit tisíce položek
  else play.out.push({ t: "text", text, cls });
  outSize += text.length;
  if (outSize > OUT_MAX * 1.25) outSize = trimOutput(play.out); // ne po každém print, to by brzdilo
}
export const clearOut = () => (play.out = []);
const report = (item) => play.out.push(item);

// Čeká na odpověď z pole v konzoli. Pole zmizí a odpověď zůstane ve výpisu.
let inputSeq = 0;
function askInput(prompt) {
  if (stopRequested) return new Promise(() => {}); // program se tady zastaví, nové pole už nepřidávat
  if (prompt) write(prompt);
  return new Promise((resolve) => {
    const id = ++inputSeq;
    pendingInput = (v) => {
      pendingInput = null;
      play.out = play.out.filter((x) => x.id !== id);
      write(v + "\n", "in");
      resolve(v);
    };
    report({ t: "input", id, resolve: pendingInput });
  });
}

export function stop() {
  stopRequested = true;
  pendingInput?.("");
}

function markRunError(err) {
  const { type, msg, line } = pyErrorInfo(err);
  if (line) play.runErr = { line, kind: "e", text: `${type}. ${hintFor(type, msg)}`.trim() };
}

// ---------- spuštění ----------
export function run() {
  if (play.running) return;
  play.out = [];
  if (!pythonReady()) {
    write("Python se ještě načítá nebo se nenačetl. Zkontroluj připojení a zkus to znovu.\n", "err");
    return;
  }
  const src = play.code;
  document.getElementById("turtle").innerHTML = "";
  play.turtle = /\bturtle\b/.test(src);
  Sk.TurtleGraphics = { target: "turtle", width: 600, height: 400 };
  play.running = true;
  stopRequested = abandoned = false;
  runPython(src, { output: (t) => abandoned || write(t), input: askInput, stopped: () => stopRequested })
    .then(
      () => abandoned || write("\nHotovo\n", "done"),
      (err) => {
        if (abandoned) return;
        if (stopRequested) {
          write("\nZastaveno\n", "err");
          return;
        }
        report({ t: "error", ...errorReport(err, src) });
        markRunError(err);
      },
    )
    .finally(() => {
      play.running = false;
      pendingInput = null;
    });
}

// ---------- ověření úkolu ----------
// Spustí program s testovacími vstupy (bez výzev z input) a vrátí jen to, co vypsal print.
function runQuiet(src, inputs) {
  let text = "",
    i = 0;
  return runPython(src, {
    output: (t) => {
      text += t;
    },
    input: () => {
      if (i >= inputs.length) throw new Sk.builtin.RuntimeError("Program se ptal na víc vstupů, než test čekal.");
      return inputs[i++];
    },
    stopped: () => stopRequested,
    execLimit: 5000,
  }).then(() => text);
}

const showInputs = (xs) =>
  xs.length
    ? xs
        .slice(0, 4)
        .map((v) => `„${v}“`)
        .join(", ") + (xs.length > 4 ? " …" : "")
    : "bez vstupu";
const fail = (text) => report({ t: "result", ok: false, text });

export async function verify() {
  const task = play.task;
  if (!task?.check || play.running) return;
  play.out = [];
  if (!pythonReady()) {
    write("Python se ještě načítá. Zkus to za chvíli.\n", "err");
    return;
  }
  const src = play.code,
    chk = task.check;
  play.turtle = false;
  // Komentáře se nepočítají: šablona úkolu v nich má zadání (např. „pomocí for“).
  const bare = src.replace(/#.*$/gm, "");
  if (!bare.trim()) return fail("Program je zatím prázdný. Napiš kód a pak zmáčkni Ověřit.");
  const missing = missingParts(bare, chk.code || []);
  if (missing.length) return fail(`V programu chybí ${missing.join(", ")}. Úkol to chce použít.`);
  // Program se želvou se při ověření nespouští, musí být aspoň správně zapsaný.
  const syntax = chk.run === false ? compileError(src) : null;
  if (syntax) {
    fail("Program má chybu v zápisu:");
    report({ t: "error", ...errorReport(syntax, src) });
    return markRunError(syntax);
  }
  play.running = true;
  stopRequested = abandoned = false;
  let failed = false;
  try {
    const cases = chk.run === false ? [] : chk.cases;
    for (let k = 0; k < cases.length; k++) {
      const c = cases[k],
        label = `Test ${k + 1} (${showInputs(c.in)})`;
      let text;
      try {
        text = await runQuiet(src, c.in);
        if (abandoned) return;
      } catch (err) {
        if (abandoned) return;
        failed = true;
        const { msg } = pyErrorInfo(err);
        if (stopRequested) fail("Ověřování jsi zastavil.");
        else if (/TimeLimit/.test(String(err))) fail("Program běží moc dlouho. Není tam nekonečný cyklus?");
        else if (/víc vstupů/.test(msg)) fail(`${label}: program se ptá na víc vstupů (input), než úkol potřebuje.`);
        else {
          fail(`${label} skončil chybou:`);
          report({ t: "error", ...errorReport(err, src) });
          markRunError(err);
        }
        break;
      }
      // Očekávaný výsledek neprozrazujeme, ukážeme jen to, co program opravdu vypsal.
      const low = text.toLowerCase();
      const lines = text.split("\n").filter((l) => l.trim()).length;
      const ok =
        (c.has || []).every((h) => low.includes(h.toLowerCase())) &&
        !(c.not || []).some((h) => low.includes(h.toLowerCase())) &&
        lines >= (c.minLines || 0);
      if (ok) {
        write(`${label} v pořádku\n`, "pass");
        continue;
      }
      failed = true;
      fail(`${label} neprošel. Porovnej výstup se zadáním úkolu a zkus to znovu.`);
      const got = text.trimEnd();
      report({ t: "got", text: got.length > OUT_MAX ? "…" + got.slice(-OUT_MAX) : got || "(nic)" });
      break;
    }
  } finally {
    play.running = false;
  }
  if (failed) return;
  setDone(task.id, true);
  const topic = topicOfTask(task.id);
  const sectionDone = topic.tasks.every((x) => done.has(x.id));
  report({
    t: "result",
    ok: true,
    text: sectionDone ? `Úkol splněn. Sekce ${topic.title} je hotová!` : "Úkol splněn. Výborně!",
    next: nextTask(task),
  });
  if (sectionDone) {
    app.flash = topic.id;
    setTimeout(() => (app.flash = null), 1200);
  }
}
