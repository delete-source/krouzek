<script>
  import { api } from "../lib/api.js";
  import { fmt, plural } from "../lib/text.js";
  import { toast } from "../lib/toast.svelte.js";
  import { app, load } from "../lib/state.svelte.js";
  import { openStage, quizAct } from "../lib/quiz.svelte.js";

  let { q } = $props();
  let clearing = $state(false);
  const phase = $derived(q.live === "lobby" ? "Lobby otevřené" : q.live === "podium" ? "Výsledky" : "Hraje se");

  function openLobby() {
    openStage(q.id);
    quizAct(q.id, "open");
  }

  async function clear() {
    if (!confirm(`Smazat všechny výsledky „${q.title}“? Vítěz zmizí a vrátit to nejde.`)) return;
    clearing = true;
    try {
      await api("/api/admin/quiz", { id: q.id, action: "clear" });
      toast("Výsledky smazané");
      await load();
    } catch (err) {
      toast(err.message);
      clearing = false;
    }
  }
</script>

<li>
  <h2>{q.title}</h2>
  <p>{q.summary}</p>
  <p class="q-meta">{plural(q.count, "otázka", "otázky", "otázek")}</p>
  {#if q.winner}
    <p class="winner">Vítěz: <b>{q.winner.name}</b> · {fmt(q.winner.score)} bodů</p>
  {:else}
    <p class="winner">Zatím se nehrálo.</p>
  {/if}
  <div class="q-act">
    {#if app.data.admin}
      {#if q.live}
        <span class="live">{phase}</span>
        <button class="btn" onclick={() => openStage(q.id, "screen")}>Projekce</button>
        <button class="btn btn-primary" onclick={() => openStage(q.id)}>Ovládat hru</button>
      {:else}
        <button class="btn" onclick={() => openStage(q.id, "screen")}>Projekce</button>
        {#if q.winner}<button class="btn btn-ghost" disabled={clearing} onclick={clear}>Smazat výsledky</button>{/if}
        <button class="btn btn-primary" onclick={openLobby}>{q.winner ? "Hrát znovu" : "Otevřít lobby"}</button>
      {/if}
    {:else if q.live === "lobby"}
      <span class="live">Lobby otevřené</span>
      <button class="btn btn-primary" onclick={() => openStage(q.id)}>Připojit se</button>
    {:else if q.live}
      <span class="live">{phase}</span>
      {#if app.student}<button class="btn btn-primary" onclick={() => openStage(q.id)}>Otevřít hru</button>{/if}
    {/if}
  </div>
</li>
