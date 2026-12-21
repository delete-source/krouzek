<script>
  import { tick } from "svelte";
  import IconSprite from "./components/IconSprite.svelte";
  import Icon from "./components/Icon.svelte";
  import Gate from "./components/Gate.svelte";
  import Sidebar from "./components/Sidebar.svelte";
  import TopicPage from "./components/TopicPage.svelte";
  import Board from "./components/Board.svelte";
  import Progress from "./components/Progress.svelte";
  import Attendance from "./components/Attendance.svelte";
  import Notes from "./components/Notes.svelte";
  import Playground from "./components/Playground.svelte";
  import TeacherLogin from "./components/TeacherLogin.svelte";
  import AccountDialog from "./components/AccountDialog.svelte";
  import Stage from "./components/Stage.svelte";
  import Toast from "./components/Toast.svelte";
  import { app, loadError, loadSafely, loadProgress, refreshMe, route } from "./lib/state.svelte.js";
  import { play, openFree, closePlay } from "./lib/play.svelte.js";
  import { stage, closeStage } from "./lib/quiz.svelte.js";
  import { store } from "./lib/text.js";

  let login, account;

  const topic = $derived(app.data?.topics.find((t) => t.id === app.current));

  // ---------- světlý / tmavý režim ----------
  const darkQuery = matchMedia("(prefers-color-scheme: dark)");
  let systemDark = $state(darkQuery.matches);
  let theme = $state(document.documentElement.dataset.theme);
  darkQuery.addEventListener("change", (e) => (systemDark = e.matches));
  const dark = $derived((theme || (systemDark ? "dark" : "light")) === "dark");
  function toggleTheme() {
    theme = dark ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    store.set("krouzek-theme", theme);
  }

  // ---------- posun stránky po změně sekce nebo kotvy ----------
  let lastPage = null;
  $effect(() => {
    const page = app.current,
      anchor = app.anchor;
    tick().then(() => {
      if (anchor) document.getElementById(anchor)?.scrollIntoView({ block: "start" });
      else if (page !== lastPage) window.scrollTo({ top: 0 });
      lastPage = page;
    });
  });

  // ---------- klávesy ----------
  function onkeydown(e) {
    if (e.key === "Escape") {
      if (stage.id) return closeStage();
      closePlay();
      app.sideOpen = false;
      app.notesOpen = false;
    }
    const typing =
      /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) ||
      document.querySelector("dialog[open]") ||
      app.gate;
    if (typing || e.metaKey || e.ctrlKey || e.altKey || stage.id) return;
    if (e.key === "p" || e.key === "P") {
      e.preventDefault();
      openFree();
    }
    if ((e.key === "n" || e.key === "N") && app.data?.admin) {
      e.preventDefault();
      app.notesOpen = !app.notesOpen;
    }
  }

  function onhashchange() {
    app.sideOpen = false;
    route();
  }

  async function teacherButton() {
    if (app.data?.admin) return login.logout();
    login.open();
  }

  refreshMe()
    .then(loadProgress)
    .catch(() => {})
    .finally(loadSafely);
</script>

<svelte:window {onkeydown} {onhashchange} />

<IconSprite />
<Gate onteacher={() => login.open()} />

<header class="top">
  <button
    class="btn btn-ghost menu-btn"
    aria-label="Otevřít seznam sekcí"
    aria-controls="side"
    aria-expanded={app.sideOpen}
    onclick={() => (app.sideOpen = true)}
  >
    <Icon name="menu" />
  </button>
  <a class="brand" href="#/"><Icon name="mark" />Python kroužek</a>
  <span class="spacer"></span>
  {#if app.data?.admin}
    <span class="teacher-pill">Režim učitele</span>
    <button
      class="btn"
      aria-controls="notes"
      aria-expanded={app.notesOpen}
      onclick={() => (app.notesOpen = !app.notesOpen)}
    >
      <Icon name="notes" /><span class="label">Poznámky</span> <kbd>N</kbd>
    </button>
  {/if}
  <button
    class="btn btn-ghost icon-btn"
    aria-label={dark ? "Přepnout na světlý režim" : "Přepnout na tmavý režim"}
    onclick={toggleTheme}
  >
    <Icon name={dark ? "sun" : "moon"} />
  </button>
  <button class="btn" aria-label="Playground" onclick={() => openFree()}>
    <Icon name="code" /><span class="label">Playground</span> <kbd>P</kbd>
  </button>
</header>

<div class="shell">
  <Sidebar onaccount={() => account.open()} onteacher={teacherButton} />
  <main class="page">
    {#if !app.data}
      <article class="doc">
        {#if loadError.on}
          <div class="empty">
            <Icon name="lock" />
            <h1>Obsah se nenačetl</h1>
            <p>Server teď neodpovídá. Zkusím to znovu za pár sekund.</p>
          </div>
        {:else}
          <div class="skeleton" style="width:40%;height:34px"></div>
          <div class="skeleton" style="width:80%"></div>
          <div class="skeleton" style="width:65%"></div>
        {/if}
      </article>
    {:else if app.current === "zebricek"}
      <Board />
    {:else if app.current === "dochazka"}
      <Attendance />
    {:else if app.current === "postup"}
      <Progress />
    {:else if topic}
      {#key topic.id}
        <TopicPage {topic} />
      {/key}
    {/if}
  </main>
</div>

<Notes {topic} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div
  class="scrim"
  class:on={play.open || app.sideOpen}
  onclick={() => {
    closePlay();
    app.sideOpen = false;
  }}
></div>

<Playground />
<TeacherLogin bind:this={login} />
<AccountDialog bind:this={account} />
<Stage />
<Toast />
