<script>
  import Icon from "./Icon.svelte";
  import Editor from "./Editor.svelte";
  import Console from "./Console.svelte";
  import { inline } from "../lib/text.js";
  import { done } from "../lib/state.svelte.js";
  import { play, closePlay, run, stop, verify, clearOut } from "../lib/play.svelte.js";

  let editor = $state();
  const x = $derived(play.task);
  const isDone = $derived(x ? done.has(x.id) : false);

  // Po otevření rovnou psát; panel se vysouvá, proto s malým zpožděním.
  $effect(() => {
    if (!play.open) return;
    const timer = setTimeout(() => editor?.focus(), 80);
    return () => clearTimeout(timer);
  });
</script>

<section class="play" class:on={play.open} aria-label="Playground" aria-hidden={!play.open}>
  <div class="play-head">
    <div class="play-title">Playground</div>
    <button class="btn" aria-label="Zastavit" disabled={!play.running} onclick={stop}>
      <Icon name="stop" /><span class="label">Zastavit</span>
    </button>
    <button class="btn btn-run" disabled={play.running} onclick={run}>
      <Icon name="play" />Spustit <kbd>Ctrl ↵</kbd>
    </button>
    <button class="btn btn-ghost icon-btn" aria-label="Zavřít Playground" onclick={closePlay}>
      <Icon name="close" />
    </button>
  </div>
  {#if x}
    <div class="task-bar">
      <span>Úkol: <b>{x.title}</b></span>
      {#if play.saveErr}<em class="save-err">Neuloženo, zkouším znovu</em>{/if}
      {#if isDone}<span class="done-mark"><Icon name="check" />Splněno</span>{/if}
      {#if x.check}
        <button
          class="btn"
          class:btn-primary={!isDone}
          title="Ctrl+Shift+Enter"
          disabled={play.running}
          onclick={verify}
        >
          <Icon name="check" />Ověřit
        </button>
      {/if}
    </div>
    {#key x.id}
      <details class="task-info">
        <summary><span>{@html inline(x.text)}</span></summary>
        <p>{@html inline(x.text)}</p>
        {#if x.hint}
          <details class="task-hint">
            <summary>Nápověda</summary>
            <p>{@html inline(x.hint)}</p>
          </details>
        {/if}
      </details>
    {/key}
  {/if}
  <div class="pane-bar"><span>Kód</span></div>
  <Editor bind:this={editor} />
  <div class="console-wrap">
    <div class="pane-bar"><span>Výstup</span><button class="btn btn-ghost" onclick={clearOut}>Vymazat</button></div>
    <Console />
  </div>
  <div id="turtle" hidden={!play.turtle} aria-label="Kresba želvy"></div>
</section>
