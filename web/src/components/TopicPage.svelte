<script>
  // Stránka sekce: pojmy (atomy), úkoly, spojení, listování a obsah vpravo.
  import Icon from "./Icon.svelte";
  import CodeBlock from "./CodeBlock.svelte";
  import Uses from "./Uses.svelte";
  import QuizRow from "./QuizRow.svelte";
  import { inline, LEVELS } from "../lib/text.js";
  import { app, done, setDone, setTopic } from "../lib/state.svelte.js";
  import { openFree, openTask } from "../lib/play.svelte.js";

  let { topic: t } = $props();

  const admin = $derived(!!app.data.admin);
  // Listování jen mezi stejným druhem stránek: lekce s lekcemi, Opakování zvlášť.
  const list = $derived(app.data.topics.filter((x) => !!x.quiz === !!t.quiz));
  const prev = $derived(list[list.indexOf(t) - 1]);
  const next = $derived(list[list.indexOf(t) + 1]);
  const tasks = $derived(t.tasks ?? []);
  const combos = $derived(t.combos ?? []);

  $effect(() => {
    document.title = `${t.title} · Python kroužek`;
  });

  // Zvýraznění aktuálního místa v obsahu vpravo.
  let spyOn = $state(null);
  $effect(() => {
    if (!t.atoms || t.quizzes || !("IntersectionObserver" in window)) return;
    const ids = [
      ...t.atoms.map((a) => "a-" + a.id),
      tasks.length && "ukoly-" + t.id,
      combos.length && "spojeni-" + t.id,
    ].filter(Boolean);
    const obs = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) spyOn = e.target.id;
      },
      { rootMargin: "-80px 0px -70% 0px" },
    );
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (el) obs.observe(el);
    });
    return () => obs.disconnect();
  });

  const comboStarter = (c) => `# ${c.title}\n# ${c.text.replace(/`/g, "")}\n\n`;
</script>

{#snippet pagerLink(x, label, cls)}
  {#if x.unlocked || admin}
    <a class={cls} href="#{x.id}"><small>{label}</small><strong>{x.title}</strong></a>
  {:else}
    <span class={cls}><small>{label}, zatím zamčeno</small><strong>{x.title}</strong></span>
  {/if}
{/snippet}

{#snippet pager()}
  <nav class="pager" aria-label="Další sekce">
    {#if prev}{@render pagerLink(prev, "Předchozí", "")}{/if}
    {#if next}{@render pagerLink(next, "Další", "next")}{/if}
  </nav>
{/snippet}

{#snippet teacherNote()}
  {#if admin}
    {#if t.unlocked}
      <div class="note">
        <Icon name="unlock" /><span>Žáci tuhle sekci vidí.</span><button
          class="btn"
          onclick={() => setTopic(t.id, false)}
        >
          Zamknout
        </button>
      </div>
    {:else}
      <div class="note">
        <Icon name="lock" /><span>Žáci tuhle sekci zatím nevidí.</span><button
          class="btn btn-primary"
          onclick={() => setTopic(t.id, true)}
        >
          Odemknout žákům
        </button>
      </div>
    {/if}
  {/if}
{/snippet}

<article class="doc">
  {#if !t.atoms}
    <div class="empty">
      <Icon name="lock" />
      <h1>{t.title}</h1>
      <p>{t.summary}</p>
      <p>Tahle sekce je zatím zamčená. Odemkne se na kroužku, stránku nemusíš obnovovat.</p>
    </div>
    {@render pager()}
  {:else if t.quizzes}
    {@render teacherNote()}
    <h1>{t.title}</h1>
    <p class="lede">{@html inline(t.summary)}</p>
    <ul class="quizzes">
      {#each t.quizzes as q (q.id)}<QuizRow {q} />{/each}
    </ul>
    {@render pager()}
  {:else}
    {@render teacherNote()}
    <h1>{t.title}</h1>
    <p class="lede">{@html inline(t.summary)}</p>

    {#each t.atoms as a (a.id)}
      <section class="atom" id="a-{a.id}">
        <h2>{a.title}</h2>
        <p>{@html inline(a.text)}</p>
        {#if a.code}<CodeBlock src={a.code} />{/if}
        {#if a.task}<p class="task"><b>Zkus</b><span>{@html inline(a.task)}</span></p>{/if}
      </section>
    {/each}

    {#if tasks.length}
      <h2 id="ukoly-{t.id}">Úkoly</h2>
      <p class="sub">Od nejlehčího. Splníš je tlačítkem Ověřit v Playgroundu.</p>
      <ol class="exs">
        {#each tasks as x (x.id)}
          {const isDone = $derived(done.has(x.id))}
          <li class={["ex", { done: isDone }]} id="u-{x.id}">
            {#if x.check}
              <span
                class="check"
                role="img"
                aria-label={isDone ? "Splněno" : "Zatím nesplněno"}
                title="Splníš tlačítkem Ověřit v Playgroundu"
              >
                <Icon name="check" />
              </span>
            {:else}
              <button
                class="check"
                aria-pressed={isDone}
                aria-label="Hotovo: {x.title}"
                onclick={() => setDone(x.id, !isDone)}
              >
                <Icon name="check" />
              </button>
            {/if}
            <div>
              <div class="ex-head">
                <h3>{x.title}</h3>
                <span class="level" data-l={x.level}>
                  <i aria-hidden="true"><b></b><b></b><b></b><b></b></i>{LEVELS[x.level] || ""}
                </span>
              </div>
              {#if x.uses}<Uses uses={x.uses} />{/if}
              <p>{@html inline(x.text)}</p>
              <div class="ex-actions">
                <button
                  class="btn"
                  onclick={() => {
                    app.sideOpen = false;
                    openTask(x);
                  }}
                >
                  <Icon name="code" />Otevřít v Playgroundu
                </button>
              </div>
              {#if x.hint}
                <details>
                  <summary><Icon name="chev" />Nápověda</summary>
                  <p class="hint">{@html inline(x.hint)}</p>
                </details>
              {/if}
              {#if x.solution}
                <details class="solution">
                  <summary><Icon name="chev" />Řešení (vidí jen učitel)</summary><CodeBlock src={x.solution} />
                </details>
              {/if}
            </div>
          </li>
        {/each}
      </ol>
    {/if}

    {#if combos.length}
      <h2 id="spojeni-{t.id}">Spojení</h2>
      <p class="sub">Úlohy, které skládají pojmy dohromady.</p>
      {#each combos as c (c.id)}
        <section class="combo" id="c-{c.id}">
          <h3>{c.title}</h3>
          <Uses uses={c.uses} />
          <p>{@html inline(c.text)}</p>
          {#if c.code}
            <CodeBlock src={c.code} />
          {:else}
            <div class="ex-actions">
              <button class="btn" onclick={() => openFree(comboStarter(c))}>
                <Icon name="code" />Otevřít v Playgroundu
              </button>
            </div>
          {/if}
        </section>
      {/each}
    {/if}

    {@render pager()}
  {/if}
</article>

{#if t.atoms && !t.quizzes}
  <aside class="toc" aria-label="Na této stránce">
    <h2>Na této stránce</h2>
    <ul>
      {#each t.atoms as a (a.id)}
        <li><a href="#a-{a.id}" class={{ on: spyOn === "a-" + a.id }}>{a.title}</a></li>
      {/each}
      {#if tasks.length}<li><a href="#ukoly-{t.id}" class={{ on: spyOn === "ukoly-" + t.id }}>Úkoly</a></li>{/if}
      {#if combos.length}<li><a href="#spojeni-{t.id}" class={{ on: spyOn === "spojeni-" + t.id }}>Spojení</a></li>{/if}
    </ul>
  </aside>
{/if}
