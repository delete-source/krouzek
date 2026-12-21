<script>
  import { tick } from "svelte";
  import Icon from "./Icon.svelte";
  import { app, done, setTopic, firstOpenTask } from "../lib/state.svelte.js";
  import { openTask } from "../lib/play.svelte.js";

  let { onaccount, onteacher } = $props();
  let side = $state();

  const admin = $derived(!!app.data?.admin);
  const lessons = $derived(app.data?.topics.filter((t) => !t.quiz) ?? []);
  // Opakování není lekce: patří pod čáru k Žebříčku.
  const quizzes = $derived(app.data?.topics.filter((t) => t.quiz) ?? []);
  // Žák: rovnou k prvnímu nesplněnému úkolu v odemčených sekcích.
  const next = $derived(app.data && !admin ? firstOpenTask() : null);

  const count = (t) => t.tasks.filter((x) => done.has(x.id)).length;

  // Na mobilu po otevření panelu fokus na první odkaz.
  $effect(() => {
    if (app.sideOpen) tick().then(() => side.querySelector("a")?.focus());
  });

  function cont() {
    app.sideOpen = false;
    openTask(next);
  }
</script>

{#snippet item(t, first)}
  <li class:locked={!t.unlocked} class:fresh={app.fresh.includes(t.id)} class:nav-board={first}>
    <a href="#{t.id}" aria-current={t.id === app.current ? "page" : undefined}>
      <span class="ico">
        {#if t.unlocked}<span class="dot"></span>{:else}<Icon name="lock" />{/if}
      </span>{t.title}
      {#if t.unlocked && t.tasks?.length && !admin}
        {@const n = count(t)}
        <span
          class="count"
          class:full={n === t.tasks.length}
          class:flash={app.flash === t.id}
          aria-label="Hotovo {n} z {t.tasks.length}"
        >
          {n}/{t.tasks.length}
        </span>
      {/if}
    </a>
    {#if admin}
      <button
        class="switch"
        role="switch"
        aria-checked={t.unlocked}
        aria-label="{t.unlocked ? 'Zamknout' : 'Odemknout'} {t.title}"
        onclick={() => setTopic(t.id, !t.unlocked)}
      ></button>
    {/if}
  </li>
{/snippet}

{#snippet page(id, icon, title, first)}
  <li class:nav-board={first}>
    <a href="#{id}" aria-current={app.current === id ? "page" : undefined}>
      <span class="ico"><Icon name={icon} /></span>{title}
    </a>
  </li>
{/snippet}

<nav class="side" class:on={app.sideOpen} id="side" aria-label="Sekce" bind:this={side}>
  {#if next}
    <button class="cont" onclick={cont}><small>Pokračovat</small>{next.title}</button>
  {/if}
  <h2>Sekce</h2>
  <ul class="nav">
    {#each lessons as t (t.id)}{@render item(t, false)}{/each}
    {#each quizzes as t, k (t.id)}{@render item(t, k === 0)}{/each}
    {#if app.data}
      {@render page("zebricek", "trophy", "Žebříček", !quizzes.length)}
      {#if admin}
        {@render page("dochazka", "cal", "Docházka", false)}
        {@render page("postup", "done", "Postup", false)}
      {/if}
    {/if}
  </ul>
  <div class="side-foot">
    {#if app.student}<button class="linkbtn" onclick={onaccount}>Účet: {app.student}</button>{/if}
    <button class="linkbtn" onclick={onteacher}>{admin ? "Odhlásit učitele" : "Přihlásit učitele"}</button>
  </div>
</nav>
