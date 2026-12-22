import { mount } from "svelte";
import skulptUrl from "skulpt/dist/skulpt.min.js?url";
import stdlibUrl from "skulpt/dist/skulpt-stdlib.js?url";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "./styles/base.css";
import "./styles/gate.css";
import "./styles/layout.css";
import "./styles/tasks.css";
import "./styles/notes.css";
import "./styles/playground.css";
import "./styles/responsive.css";
import "./styles/board.css";
import "./styles/attendance.css";
import "./styles/quiz.css";
import App from "./App.svelte";

// Skulpt je klasický skript s globálním Sk, proto jde mimo bundler. Stahuje se hned po startu,
// aby nebrzdil první vykreslení; async = false drží pořadí (knihovna až po jádru).
for (const src of [skulptUrl, stdlibUrl])
  document.head.append(Object.assign(document.createElement("script"), { src, async: false }));

mount(App, { target: document.getElementById("app") });
