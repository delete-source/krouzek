import { mount } from "svelte";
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

mount(App, { target: document.getElementById("app") });
