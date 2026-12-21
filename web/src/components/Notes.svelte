<script>
  // Poznámky pro učitele k aktuální sekci: cíl, průběh po minutách, otázky a úskalí.
  import Icon from "./Icon.svelte";
  import { inline } from "../lib/text.js";
  import { app } from "../lib/state.svelte.js";

  let { topic } = $props();
  const n = $derived(topic?.notes);
  const total = $derived(n ? n.flow.reduce((s, [m]) => s + m, 0) : 0);
  // Průběh: od–do minut, každý krok začíná tam, kde skončil předchozí.
  const flow = $derived.by(() => {
    let at = 0;
    return (n?.flow ?? []).map(([m, text]) => ({ from: at, to: (at += m), text }));
  });
</script>

<aside
  class="notes"
  class:on={app.notesOpen && app.data?.admin}
  id="notes"
  aria-label="Poznámky pro učitele"
  aria-hidden={!app.notesOpen}
>
  <div class="notes-head">
    <h2>{topic ? `Poznámky: ${topic.title}` : "Poznámky"}</h2>
    <button class="btn btn-ghost icon-btn" aria-label="Zavřít poznámky" onclick={() => (app.notesOpen = false)}>
      <Icon name="close" />
    </button>
  </div>
  {#if n}
    <p class="goal">{@html inline(n.goal)}</p>
    <h3>Průběh</h3>
    <ul class="flow">
      {#each flow as f, i (i)}<li><time>{f.from}–{f.to}′</time><span>{@html inline(f.text)}</span></li>{/each}
    </ul>
    <p class="flow-total">Sekce zabere asi {total} minut</p>
    <h3>Co zdůraznit</h3>
    <ul>
      {#each n.points as x, i (i)}<li>{@html inline(x)}</li>{/each}
    </ul>
    <h3>Otázky pro třídu</h3>
    {#each n.ask as x, i (i)}<details>
        <summary>{@html inline(x.q)}</summary>
        <p>{@html inline(x.a)}</p>
      </details>{/each}
    <h3>Na co pozor</h3>
    <ul>
      {#each n.pitfalls as x, i (i)}<li>{@html inline(x)}</li>{/each}
    </ul>
  {:else}
    <p class="goal">K této sekci poznámky nejsou.</p>
  {/if}
</aside>
