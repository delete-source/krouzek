<script>
  import { SvelteSet } from "svelte/reactivity";
  import Icon from "./Icon.svelte";
  import Badge from "./Badge.svelte";
  import { api } from "../lib/api.js";
  import { BADGES } from "../lib/badges.js";
  import { fmtDate, plural } from "../lib/text.js";
  import { toast } from "../lib/toast.svelte.js";
  import { pageData } from "../lib/view.svelte.js";
  import { app } from "../lib/state.svelte.js";

  // Učitel zrovna píše důvod odznaku: nepřekreslovat.
  const { view, reload } = pageData(
    "/api/board",
    "Žebříček",
    () => !!document.activeElement?.closest?.("[data-award]"),
  );
  const open = new SvelteSet();
  const admin = $derived(!!app.data?.admin);
  const b = $derived(view.data);

  // Stejné body = stejné místo.
  const place = (r) => b.rows.findIndex((x) => x.points === r.points) + 1;
  const shelf = (r) =>
    Object.keys(BADGES)
      .map((k) => [k, r.badges.filter((x) => x.kind === k).length])
      .filter(([, n]) => n);

  async function action(body, done) {
    try {
      await api("/api/admin/account", body);
      toast(done);
    } catch (err) {
      toast(err.message);
    }
    reload();
  }

  function award(e, nick) {
    e.preventDefault();
    const form = e.currentTarget,
      note = form.elements.note.value.trim();
    form.querySelector("button").disabled = true;
    form.elements.note.blur();
    action({ action: "award", nick, note }, `Odznak za aktivitu: ${nick}`);
  }

  function unaward(nick, badge) {
    if (confirm(`Odebrat odznak žákovi ${nick}?`)) action({ action: "unaward", nick, badge }, "Odznak odebraný");
  }

  function reset(nick) {
    const secret = prompt(`Nový PIN (4 číslice) nebo heslo (aspoň 8 znaků) pro ${nick}:`);
    if (secret) action({ action: "reset", nick, secret }, "Nastaveno. Řekni ho žákovi.");
  }

  function remove(nick) {
    if (confirm(`Smazat účet ${nick}? Zmizí ze žebříčku i s odznaky za aktivitu. Vrátit to nejde.`))
      action({ action: "delete", nick }, "Účet smazaný");
  }

  const toggle = (nick) => (open.has(nick) ? open.delete(nick) : open.add(nick));
</script>

<article class="doc">
  {#if view.error && !b}
    <div class="empty">
      <h1>Žebříček se nenačetl</h1>
      <p>Server teď neodpovídá. Zkus to za chvíli znovu.</p>
    </div>
  {:else if b}
    <h1>Žebříček</h1>
    <p class="lede">
      Body jsou za odznaky z opakování a za aktivitu na lekci. Kdo jich bude mít na konci kurzu nejvíc, dostane pohár
      Mistra Pythonu. Splněné úkoly body nedávají, ale vidíš je u každého jména.
    </p>
    <ul class="legend" aria-label="Kolik bodů dává který odznak">
      {#each Object.keys(BADGES) as k (k)}<li>
          <Badge kind={k} />{BADGES[k][1]} <b>{plural(b.weights[k], "bod", "body", "bodů")}</b>
        </li>{/each}
    </ul>
    {#if b.rows.length}
      <ol class="ranks" aria-label="Pořadí žáků">
        {#each b.rows as r, i (r.nick)}
          {const p = $derived(place(r))}
          {const isOpen = $derived(open.has(r.nick))}
          <li class={{ me: r.nick === app.student }}>
            <button class="rank-row" aria-expanded={isOpen} aria-controls="rk-{i}" onclick={() => toggle(r.nick)}>
              <span class="rk {r.points && p <= 3 ? 'p' + p : ''}">{r.points ? p + "." : "–"}</span>
              <span class="nm">
                {r.nick}{#if r.nick === app.student}<span class="you">ty</span>{/if}
              </span>
              <span class="shelf">
                <span title="Splněné úkoly"><Icon name="check" />{r.tasks}</span>
                {#each shelf(r) as [k, n] (k)}<span title={BADGES[k][1]}>
                    <Badge kind={k} />{n > 1 ? "×" + n : ""}
                  </span>{/each}
              </span>
              <span class="pts">{r.points}<small>b.</small></span>
              <Icon name="chev" />
            </button>
            <div class="rank-more" id="rk-{i}" hidden={!isOpen}>
              {#if r.badges.length}
                <ul class="badge-list">
                  {#each r.badges as x, j (x.id ?? j)}
                    <li>
                      <Badge kind={x.kind} /><span>{BADGES[x.kind][1]}: {x.label}</span>
                      {#if admin && x.id}<button class="linkbtn" onclick={() => unaward(r.nick, x.id)}>
                          Odebrat
                        </button>{/if}
                      <time>{fmtDate(x.at)}</time>
                    </li>
                  {/each}
                </ul>
              {:else}
                <p class="none">Zatím bez odznaků.</p>
              {/if}
              <p class="none">Splněné úkoly: <b>{r.tasks}</b></p>
              {#if admin}
                <form class="tools" data-award onsubmit={(e) => award(e, r.nick)}>
                  <input
                    class="field"
                    name="note"
                    maxlength="80"
                    placeholder="Za co je odznak za aktivitu"
                    aria-label="Za co je odznak za aktivitu pro {r.nick}"
                    required
                  />
                  <button class="btn"><Icon name="star" />Udělit odznak</button>
                </form>
                <div class="tools">
                  <button class="btn" onclick={() => reset(r.nick)}>Nový PIN nebo heslo</button>
                  <button class="btn btn-ghost btn-danger" onclick={() => remove(r.nick)}>Smazat účet</button>
                </div>
              {/if}
            </div>
          </li>
        {/each}
      </ol>
    {:else}
      <p class="sub">Zatím tu nikdo není.</p>
    {/if}
  {/if}
</article>
