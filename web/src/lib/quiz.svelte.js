// Opakování (kvíz): která hra je otevřená přes celou obrazovku a akce učitele.
import { api } from "./api.js";
import { toast } from "./toast.svelte.js";
import { app } from "./state.svelte.js";

// mode: "control" = učitel ovládá a vidí správnou odpověď, "screen" = projekce pro žáky bez ovládání.
export const stage = $state({ id: null, mode: "control" });

let themeBefore, focusBefore; // projekce je vždy světlá, po zavření se vrátí původní téma
export function openStage(id, mode = "control") {
  stage.mode = mode;
  if (mode === "screen") {
    themeBefore = document.documentElement.dataset.theme;
    document.documentElement.dataset.theme = "light";
  }
  focusBefore = document.activeElement;
  stage.id = id;
  document.body.style.overflow = "hidden";
}

export function closeStage() {
  if (!stage.id) return;
  if (stage.mode === "screen")
    themeBefore
      ? (document.documentElement.dataset.theme = themeBefore)
      : delete document.documentElement.dataset.theme;
  stage.id = null;
  document.body.style.overflow = "";
  focusBefore?.focus?.();
}

export async function quizAct(id, action, name) {
  try {
    await api("/api/admin/quiz", { id, action, name });
  } catch (err) {
    toast(err.message);
  }
  app.quizTick++;
}
