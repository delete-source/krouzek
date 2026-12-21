<script>
  // Výstup programu: text z print, pole pro input(), chyby Pythonu a výsledek ověření.
  import { tick } from "svelte";
  import Icon from "./Icon.svelte";
  import { focusOnMount } from "../lib/actions.js";
  import { play, openTask } from "../lib/play.svelte.js";

  let el = $state();

  // Držet konec výpisu na očích.
  $effect(() => {
    play.out.length;
    play.out[play.out.length - 1]?.text;
    tick().then(() => el && (el.scrollTop = el.scrollHeight));
  });

  function answer(e, item) {
    if (e.key === "Enter") item.resolve(e.currentTarget.value);
  }
</script>

<div class="console" id="out" aria-live="polite" bind:this={el}>
  {#each play.out as item, i (item.id ?? i)}
    {#if item.t === "text"}
      <span class={item.cls}>{item.text}</span>
    {:else if item.t === "input"}
      <input aria-label="Odpověď programu" use:focusOnMount onkeydown={(e) => answer(e, item)} />
    {:else if item.t === "error"}
      <span>
        <!-- prettier-ignore -->
        <span class="pyerr">{item.traceback ? "Traceback (most recent call last):\n" : ""}{item.line ? `  File "main.py", line ${item.line}\n` : ""}{#if item.codeLine}<span class="src"><i>{item.line}</i>{item.codeLine}</span>{/if}<span class="msg"><b>{item.type}</b>: {item.msg}</span></span>
        {#if item.hint}<span class="tip"><b>Co to znamená:</b> {item.hint}</span>{/if}
      </span>
    {:else if item.t === "result"}
      <span class="result" class:ok={item.ok} class:no={!item.ok}>
        {item.text}
        {#if item.next}
          {@const next = item.next}
          <button class="btn btn-primary next-task" use:focusOnMount onclick={() => openTask(next)}>
            Další úkol: {next.title}<Icon name="chev" />
          </button>
        {/if}
      </span>
    {:else if item.t === "got"}
      <span class="got">
        Tvůj program vypsal:
        <pre>{item.text}</pre>
      </span>
    {/if}
  {/each}
</div>
