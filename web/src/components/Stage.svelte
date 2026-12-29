<script>
  // Opakování přes celou obrazovku: lobby, otázky s časem, vyhodnocení a stupně vítězů.
  // Stav hry drží server, tady se jen vykresluje a posílají se odpovědi.
  import { tick } from "svelte";
  import Icon from "./Icon.svelte";
  import Badge from "./Badge.svelte";
  import { api, getJson } from "../lib/api.js";
  import { MEDALS } from "../lib/badges.js";
  import { fmt, highlight, inline, plural } from "../lib/text.js";
  import { toast } from "../lib/toast.svelte.js";
  import { app } from "../lib/state.svelte.js";
  import { logoutStudent } from "../lib/play.svelte.js";
  import { stage, closeStage, quizAct } from "../lib/quiz.svelte.js";

  const KEYS = "ABCD";
  let s = $state(null),
    failed = $state(false),
    joinErr = $state("");
  let body = $state();
  const admin = $derived(!!app.data?.admin);
  const screen = $derived(stage.mode === "screen" && admin);

  // ---------- načítání stavu hry ----------
  let seq = 0,
    retry = 0,
    wasPlayer = false;
  async function refresh() {
    const id = stage.id,
      mine = ++seq;
    if (!id) return;
    try {
      const st = await getJson(`/api/quiz?id=${encodeURIComponent(id)}`);
      if (mine !== seq || stage.id !== id) return;
      clearTimeout(retry);
      failed = false;
      // Hra skončila a učitel ji zavřel: hráče vrátit na stránku se seznamem.
      if (st.phase === "closed" && !admin && wasPlayer) {
        wasPlayer = false;
        closeStage();
        toast("Hra skončila");
        return;
      }
      wasPlayer = !!st.me;
      s = st;
    } catch {
      if (mine !== seq) return;
      failed = true;
      clearTimeout(retry);
      retry = setTimeout(refresh, 3000);
    }
  }
  $effect(() => {
    app.quizTick;
    app.student;
    if (stage.id) refresh();
    else {
      s = null;
      seq++;
      clearTimeout(retry);
    }
  });

  // ---------- odpočet otázky ----------
  let left = $state(0),
    raf = 0;
  const timerOn = $derived(s?.phase === "question");
  $effect(() => {
    if (s?.phase !== "question") return;
    const end = performance.now() + s.remaining * 1000;
    const step = () => {
      left = Math.max(0, end - performance.now());
      if (left > 0) raf = requestAnimationFrame(step);
    };
    step();
    return () => cancelAnimationFrame(raf);
  });
  const low = $derived(left < 5000);
  const over = $derived(timerOn && left <= 0 && !admin); // čas vypršel, vyhodnocení pošle server

  // ---------- akce ----------
  const picked = $derived(s?.me && s.me.answer !== null);

  async function answer(choice) {
    if (s?.phase !== "question" || !s.me || s.me.answer !== null || over) return;
    s.me.answer = choice;
    try {
      await api("/api/quiz/answer", { id: stage.id, choice });
    } catch (err) {
      toast(err.message);
    }
    refresh();
  }

  function act(action, e) {
    if (
      action === "close" &&
      (s?.players || s?.phase === "podium") &&
      !confirm(s.phase === "podium" ? "Ukončit hru? Výsledek už je uložený." : "Zrušit hru? Nic se neuloží.")
    )
      return;
    e.currentTarget.disabled = true;
    quizAct(stage.id, action);
  }

  function kick(name) {
    if (confirm(`Odebrat ${name} ze hry?`)) quizAct(stage.id, "kick", name);
  }

  async function join() {
    try {
      await api("/api/quiz/join", { id: stage.id });
    } catch (err) {
      joinErr = err.message;
    }
    refresh();
  }

  function onkeydown(e) {
    const i = "1234".indexOf(e.key);
    if (i >= 0 && !e.target.closest("input")) answer(i);
  }

  // Po změně obrazovky fokus na první volbu nebo tlačítko (projekce jen na plochu).
  const viewKey = $derived(
    s ? [s.phase, s.index, s.me?.answer ?? "", !!s.me, admin, stage.mode, app.student].join("|") : "",
  );
  $effect(() => {
    viewKey;
    tick().then(() => {
      if (!body) return;
      body.scrollTop = 0;
      (screen ? body : body.querySelector(".opt:not(:disabled), .st-actions .btn") || body).focus({
        preventScroll: true,
      });
    });
  });

  // ---------- texty ----------
  const answeredText = (x) => `Odpovědělo ${x.answered} z ${x.players}.`;
  const looksLikeCode = (q, o) => q.code || /[=_"()[\]]|^[\d\s.,+\-*/%]+$/.test(o);
  const status = $derived.by(() => {
    if (s?.phase !== "question") return "";
    if (admin) return answeredText(s);
    if (!s.me) return "Hra už běží, připojit se dá jen v lobby. Můžeš se dívat.";
    if (picked) return `Odpověď je uložená. ${answeredText(s)}`;
    if (over) return "Čas vypršel.";
    return matchMedia("(hover: none)").matches ? "Vyber odpověď." : "Vyber odpověď. Můžeš i klávesou 1 až 4.";
  });
  const phaseStep = $derived(
    s && (s.phase === "question" || s.phase === "reveal") ? `Otázka ${s.index + 1} z ${s.total}` : "",
  );
</script>

{#snippet options(q, mode)}
  {const max = $derived(Math.max(1, ...(s.counts || [0])))}
  <div
    class={[
      "opts",
      { picked: mode !== "reveal" && picked, over: mode !== "reveal" && over, revealed: mode === "reveal" },
    ]}
    role="group"
    aria-label={mode === "reveal" ? "Odpovědi a kolik jich kdo zvolil" : "Odpovědi"}
  >
    {#each q.options as o, i (i)}
      {const right = $derived(mode === "reveal" && i === s.answer)}
      <button
        class={["opt", { sel: s.me?.answer === i, right }]}
        disabled={mode !== "ask" || picked || over}
        aria-label="{KEYS[i]}: {o}{right ? ', správná odpověď' : ''}"
        onclick={() => answer(i)}
      >
        <span class="key" aria-hidden="true">
          {#if right}<Icon name="check" />{:else}{KEYS[i]}{/if}
        </span>
        {#if looksLikeCode(q, o)}<code>{o}</code>{:else}<span>{o}</span>{/if}
        {#if mode === "reveal"}<span class="n">{s.counts[i]}</span><span class="bar" style:--w={s.counts[i] / max}
          ></span>{/if}
      </button>
    {/each}
  </div>
{/snippet}

{#snippet board(rows, from, gains)}
  {#each rows as p, k (p.name)}
    <li class={{ me: s.me?.name === p.name }} style:--i={k}>
      <span class="rk">{from + k + 1}.</span><span class="nm">{p.name}</span><span class="plus">
        {gains && p.gain ? "+" + fmt(p.gain) : ""}
      </span><b>{fmt(p.score)}</b>
    </li>
  {/each}
{/snippet}

{#snippet question(q)}
  <h1 class="st-h">{@html inline(q.q)}</h1>
  {#if q.code}<div class="code"><pre><code>{@html highlight(q.code)}</code></pre></div>{/if}
{/snippet}

{#if stage.id}
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <div
    class={["stage", { screen: stage.mode === "screen" }]}
    role="dialog"
    aria-modal="true"
    aria-labelledby="stage-title"
    tabindex="-1"
    {onkeydown}
  >
    <div class="stage-top">
      <strong id="stage-title">{s?.title || "Opakování"}</strong>
      <span class="stage-step">{phaseStep}</span>
      <span class="stage-me">
        {#if s?.me}{s.me.name} <b>{fmt(s.me.score)}</b>{:else if admin && s?.players != null}{plural(
            s.players,
            "hráč",
            "hráči",
            "hráčů",
          )}{/if}
      </span>
      <button class="btn btn-ghost" onclick={closeStage}>Zavřít</button>
    </div>
    <div class={["stage-timer", { low }]} hidden={!timerOn}>
      <i style:--p={s?.question ? left / (s.question.time * 1000) : 1}></i>
    </div>
    <div class="stage-body" tabindex="-1" bind:this={body}>
      {#if failed}
        <div class="st st-center">
          <h1 class="st-h">Spojení se přerušilo</h1>
          <p class="st-p">Zkouším to znovu.</p>
        </div>
      {:else if !s}
        <!-- čeká se na první stav ze serveru -->
      {:else if s.phase === "locked"}
        <div class="st st-center">
          <h1 class="st-h">Opakování je zamčené</h1>
          <p class="st-p">Učitel ho zatím nepustil. Až ho odemkne, objeví se tady.</p>
        </div>
      {:else if s.phase === "lobby"}
        {#if admin}
          <div class="st st-center">
            <p class="join-url">Otevřete <b>krouzek.deletesource.cz</b> → Opakování → {s.title}</p>
            <div class="big-count" aria-hidden="true">{s.players}</div>
            <p class="big-label">{plural(s.players, "hráč", "hráči", "hráčů").replace(/^\d+ /, "")} v lobby</p>
            <ul class="names">
              {#each s.names as n (n)}<li>
                  <button title="Odebrat ze hry" aria-label="Odebrat {n}" onclick={() => kick(n)}>{n}</button>
                </li>{/each}
            </ul>
            <div class="st-actions">
              <button class="btn btn-ghost btn-xl" data-quiz-act onclick={(e) => act("close", e)}>Zrušit lobby</button>
              <button
                class="btn btn-primary btn-xl"
                data-quiz-act
                disabled={!s.players}
                onclick={(e) => act("start", e)}
              >
                <Icon name="play" />Spustit hru
              </button>
            </div>
          </div>
        {:else if s.me}
          <div class="st st-center">
            <h1 class="st-h">Jsi ve hře, {s.me.name}</h1>
            <p class="st-p">Čekáme, až učitel hru spustí. Rychlá správná odpověď dává víc bodů.</p>
            <ul class="names">
              {#each s.names as n (n)}<li class={{ me: n === s.me.name }}>{n}</li>{/each}
            </ul>
          </div>
        {:else if app.student}
          <!-- Hraje se za účet: medaile se pak připíšou do žebříčku. -->
          <div class="st st-center">
            <h1 class="st-h">{s.title}</h1>
            <p class="st-p">Hraješ za svůj účet. Medaile a odznaky se ti připíšou do Žebříčku.</p>
            <div class="st-actions">
              <button class="btn btn-primary btn-xl" onclick={join}>Připojit se jako {app.student}</button>
            </div>
            <p class="st-p">
              Nejsi {app.student}? <button class="linkbtn" onclick={logoutStudent}>Přihlas se za sebe</button>
            </p>
            <p class="join-err" role="alert">{joinErr}</p>
          </div>
        {:else}
          <div class="st st-center">
            <h1 class="st-h">{s.title}</h1>
            <p class="st-p">Čekáme na hráče.</p>
          </div>
        {/if}
      {:else if s.phase === "question"}
        <div class="st">
          <div class="st-qhead">
            <h1 class="st-h">{@html inline(s.question.q)}</h1>
            <div class={["sec", { low }]} aria-hidden="true">{Math.ceil(left / 1000)}</div>
          </div>
          {#if s.question.code}<div class="code"><pre><code>{@html highlight(s.question.code)}</code></pre></div>{/if}
          {@render options(s.question, !admin && s.me ? "ask" : "wait")}
          <div class="st-actions">
            <p class="st-p" aria-live="polite">{status}</p>
            {#if admin}
              <!-- Správná odpověď pro učitele ještě během otázky (projekce ji skrývá). -->
              {#if s.answer != null}<span class="peek">
                  Správně {KEYS[s.answer]}: {s.question.options[s.answer]}
                </span>{/if}
              <button class="btn btn-xl" data-quiz-act onclick={(e) => act("next", e)}>Ukončit otázku</button>
            {/if}
          </div>
        </div>
      {:else if s.phase === "reveal"}
        <div class="st">
          {#if s.me}
            {#if s.me.answer === null}
              <div class="verdict no"><h1 class="st-h">Čas vypršel</h1></div>
            {:else if s.me.correct}
              <div class="verdict ok">
                <h1 class="st-h">Správně</h1>
                <div class="gain">+{fmt(s.me.gain)} bodů</div>
              </div>
            {:else}
              <div class="verdict no"><h1 class="st-h">Tentokrát ne</h1></div>
            {/if}
            <p class="st-p" style="text-align:center;justify-self:center">
              Jsi <b>{s.me.rank}.</b> z {s.players} · celkem <b>{fmt(s.me.score)}</b> bodů
            </p>
          {:else}
            {@render question(s.question)}
          {/if}
          {@render options(s.question, "reveal")}
          {#if admin}
            <ol class="board" aria-label="Pořadí">{@render board(s.board.slice(0, 5), 0, true)}</ol>
            <div class="st-actions">
              <button class="btn btn-primary btn-xl" data-quiz-act onclick={(e) => act("next", e)}>
                {s.index + 1 >= s.total ? "Ukázat výsledky" : "Další otázka"}
              </button>
            </div>
          {/if}
        </div>
      {:else if s.phase === "podium"}
        <div class="st">
          <h1 class="st-h" style="text-align:center">Výsledky</h1>
          {#if s.me}<p class="st-p" style="text-align:center;justify-self:center">
              Tvoje místo: <b>{s.me.rank}.</b> z {s.players} · <b>{fmt(s.me.score)}</b> bodů
            </p>{/if}
          <div class="podium">
            {#each [1, 0, 2] as i (i)}
              {const p = $derived(s.board[i])}
              {#if p}
                <div class={[`pod p${i + 1}`, { me: s.me?.name === p.name }]}>
                  <span class="pod-name"><Badge kind={MEDALS[i]} />{p.name}</span>
                  <span class="pod-score">{fmt(p.score)} bodů</span>
                  <div class="pod-block" aria-label="{i + 1}. místo">{i + 1}</div>
                </div>
              {:else}
                <div class="pod"></div>
              {/if}
            {/each}
          </div>
          {#if s.board.length > 3}<ol class="board rest" aria-label="Další místa">
              {@render board(s.board.slice(3), 3, false)}
            </ol>{/if}
          {#if admin}
            <div class="st-actions">
              <p class="st-p">Výsledek je uložený, medaile jsou v Žebříčku.</p>
              <button class="btn btn-xl" data-quiz-act onclick={(e) => act("close", e)}>Ukončit hru</button>
              <button class="btn btn-primary btn-xl" data-quiz-act onclick={(e) => act("open", e)}>Hrát znovu</button>
            </div>
          {/if}
        </div>
      {:else if screen}
        <div class="st st-center">
          <h1 class="st-h">{s.title}</h1>
          {#if s.summary}<p class="st-p">{@html inline(s.summary)}</p>{/if}
          <p class="join-url">Za chvíli začínáme. Otevřete <b>krouzek.deletesource.cz</b> → Opakování</p>
        </div>
      {:else if admin}
        <div class="st st-center">
          <h1 class="st-h">Hra není otevřená</h1>
          <p class="st-p">Otevři lobby a žáci se můžou připojit.</p>
          <button class="btn btn-primary btn-xl" data-quiz-act onclick={(e) => act("open", e)}>Otevřít lobby</button>
        </div>
      {:else}
        <div class="st st-center">
          <h1 class="st-h">Učitel zatím hru neotevřel</h1>
          <p class="st-p">Nech tuhle stránku otevřenou. Jakmile hru otevře, můžeš se připojit.</p>
        </div>
      {/if}
    </div>
  </div>
{/if}
