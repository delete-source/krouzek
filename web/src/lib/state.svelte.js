// Sdílený stav aplikace: obsah ze serveru, přihlášení, splněné úkoly a aktuální stránka.
import { SvelteSet } from "svelte/reactivity";
import { api } from "./api.js";
import { store } from "./text.js";
import { toast } from "./toast.svelte.js";

export const app = $state({
  data: null, // odpověď /api/topics (sekce, admin, version)
  student: null, // přezdívka přihlášeného žáka
  gate: false, // ukázat přihlašovací bránu
  current: null, // id sekce nebo stránka zebricek / dochazka / postup
  anchor: null, // kam na stránce posunout (#a-…, #u-…)
  fresh: [], // právě odemčené sekce, v menu krátce bliknou
  flash: null, // sekce, kterou žák právě dokončil (počítadlo v menu poskočí)
  reloads: 0, // po každém novém stavu ze serveru +1, stránky si pak znovu načtou data
  quizTick: 0, // změna ve hře, Opakování si stáhne nový stav
  sideOpen: false,
  notesOpen: false,
  taskCode: {}, // kód úkolů přihlášeného žáka (ze serveru)
});

export const done = new SvelteSet(); // id splněných úkolů

export const topics = () => app.data?.topics ?? [];
export const findTask = (id) =>
  topics()
    .flatMap((t) => t.tasks || [])
    .find((x) => x.id === id);
export const topicOfTask = (id) => topics().find((t) => t.tasks?.some((x) => x.id === id));
export function atomOf(id) {
  for (const t of topics()) for (const a of t.atoms || []) if (a.id === id) return { topic: t, atom: a };
  return null;
}

// ---------- načtení obsahu ----------
const liveBefore = new Map();

export async function load() {
  const r = await fetch("/api/topics", { cache: "no-store" });
  if (r.status === 401) {
    app.student = null;
    app.gate = true;
    return;
  }
  if (!r.ok) throw new Error(r.status);
  app.gate = false;
  listen();
  const next = await r.json();
  const before = app.data ? new Map(app.data.topics.map((t) => [t.id, t.unlocked])) : null;
  app.data = next;
  if (!next.admin) app.notesOpen = false;
  const fresh = before ? next.topics.filter((t) => t.unlocked && before.get(t.id) === false) : [];
  if (fresh.length && !next.admin) {
    app.fresh = fresh.map((t) => t.id);
    setTimeout(() => (app.fresh = []), 1600);
    toast(`Odemčeno: ${fresh.map((t) => t.title).join(", ")}`);
  }
  route();
  if (before) {
    // změna účtů nebo odznaků: obnovit přihlášení (reset PINu odhlásí) a otevřenou stránku
    await refreshMe();
    app.reloads++;
  }
  for (const q of next.topics.flatMap((t) => t.quizzes || [])) {
    const was = liveBefore.get(q.id);
    if (!next.admin && q.live === "lobby" && was !== "lobby" && liveBefore.size) toast(`${q.title}: lobby je otevřené`);
    liveBefore.set(q.id, q.live);
  }
  app.quizTick++;
}

export const loadError = $state({ on: false });
export function loadSafely() {
  load().then(
    () => (loadError.on = false),
    () => {
      loadError.on = true;
      setTimeout(loadSafely, 4000);
    },
  );
}

// Živé změny až po přihlášení: na 401 se EventSource zavře a znovu se nepřipojí.
let es = null;
function listen() {
  if (es && es.readyState !== 2) return;
  if (!("EventSource" in window)) {
    es = { readyState: 1 };
    setInterval(loadSafely, 15000);
    return;
  }
  es = new EventSource("/api/events");
  es.addEventListener("state", (e) => {
    try {
      if (JSON.parse(e.data).version !== app.data?.version) loadSafely();
    } catch {}
  });
  es.addEventListener("quiz", () => app.quizTick++);
}

// ---------- přihlášení a postup ----------
export async function refreshMe() {
  try {
    const me = await (await fetch("/api/account/me", { cache: "no-store" })).json();
    app.student = me.nick || null;
  } catch {}
}

// Postup žáka je na serveru u účtu; učitel bez účtu si ho drží v prohlížeči.
export async function loadProgress() {
  done.clear();
  app.taskCode = {};
  if (!app.student) {
    try {
      JSON.parse(store.get("krouzek-done") || "[]").forEach((id) => done.add(id));
    } catch {}
    return;
  }
  const r = await fetch("/api/progress", { cache: "no-store" });
  if (!r.ok) return;
  const p = await r.json();
  p.done.forEach((id) => done.add(id));
  app.taskCode = p.code;
  // Starý postup bez účtu: na sdíleném PC by patřil komukoli, proto pryč.
  try {
    Object.keys(localStorage)
      .filter(
        (k) => k === "krouzek-done" || k === "krouzek-gate" || k === "krouzek-name" || k.startsWith("krouzek-task-"),
      )
      .forEach((k) => localStorage.removeItem(k));
  } catch {}
}

export function setDone(id, on) {
  on ? done.add(id) : done.delete(id);
  if (!app.student) return store.set("krouzek-done", JSON.stringify([...done]));
  api("/api/progress", { task: id, done: on }).catch(() => toast("Neuloženo. Zkontroluj připojení."));
}

export async function setTopic(id, unlocked) {
  const t = topics().find((x) => x.id === id);
  try {
    await api("/api/admin/topic", { id, unlocked });
    toast(`${unlocked ? "Odemčeno" : "Zamčeno"}: ${t.title}`);
    await load();
  } catch (err) {
    toast(err.message);
  }
}

// První nesplněný úkol v odemčených sekcích (tlačítko Pokračovat).
export const firstOpenTask = () =>
  topics()
    .filter((t) => t.unlocked)
    .flatMap((t) => t.tasks || [])
    .find((x) => !done.has(x.id)) || null;

// Další nesplněný úkol: zbytek téhle sekce, pak další odemčené sekce po řadě.
export function nextTask(task) {
  const list = topics().filter((t) => t.unlocked && t.tasks?.length);
  const k = list.findIndex((t) => t.tasks.some((x) => x.id === task.id));
  if (k < 0) return null;
  const own = list[k].tasks,
    i = own.findIndex((x) => x.id === task.id);
  const order = [
    ...own.slice(i + 1),
    ...own.slice(0, i),
    ...list.slice(k + 1).flatMap((t) => t.tasks),
    ...list.slice(0, k).flatMap((t) => t.tasks),
  ];
  return order.find((x) => !done.has(x.id)) || null;
}

// ---------- routování podle #hash ----------
function defaultTopic() {
  const open = topics().filter((t) => t.unlocked && !t.quizzes);
  return (open[open.length - 1] || topics()[0]).id;
}

export function route() {
  if (!app.data) return;
  const h = decodeURIComponent(location.hash.slice(1));
  const pages = app.data.admin ? ["zebricek", "dochazka", "postup"] : ["zebricek"];
  if (pages.includes(h)) {
    app.current = h;
    app.anchor = null;
    return;
  }
  let id = topics().some((t) => t.id === h) ? h : null,
    anchor = null;
  const atom = !id && h.startsWith("a-") ? atomOf(h.slice(2)) : null;
  if (atom) {
    id = atom.topic.id;
    anchor = h;
  }
  // #ukoly-cykly, #spojeni-cykly: část sekce, funguje i po obnovení stránky
  const part = h.match(/^(?:ukoly|spojeni)-(.+)$/);
  if (!id && part && topics().some((t) => t.id === part[1])) {
    id = part[1];
    anchor = h;
  }
  // jiná kotva na aktuální stránce (#u-xxx, #c-xxx): sekci neměnit
  if (!id && app.current && h && document.getElementById(h)) {
    id = app.current;
    anchor = h;
  }
  app.current = id || defaultTopic();
  app.anchor = anchor;
}
