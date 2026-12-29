<script>
  // Docházka (jen učitel): žáci × termíny lekcí, návrhy podle přihlášení na webu, export do CSV.
  import { tick } from "svelte";
  import Icon from "./Icon.svelte";
  import { api } from "../lib/api.js";
  import { age, czDate, dayLabel, plain, plural } from "../lib/text.js";
  import { toast } from "../lib/toast.svelte.js";
  import { pageData } from "../lib/view.svelte.js";

  const ATT = { p: ["check", "přítomen"], o: ["dash", "omluven"], n: ["close", "chybí"] };
  const ATT_NEXT = { "": "p", p: "o", o: "n", n: null };

  // Učitel zrovna vybírá účet: nepřekreslovat.
  const { view, set, reload } = pageData(
    "/api/admin/attendance",
    "Docházka",
    () => !!document.activeElement?.matches?.(".doc select"),
  );
  const v = $derived(view.data);
  const pending = $derived(v ? v.dates.filter((d) => v.suggest[d]?.length) : []);

  const mark = (s, d) => v.marks[d]?.[s.id] || "";
  const suggested = (s, d) => !mark(s, d) && v.suggest[d]?.includes(s.id);
  const weekday = (d) => new Date(d).toLocaleDateString("cs-CZ", { weekday: "short" });

  async function act(body, done) {
    try {
      const next = await api("/api/admin/attendance", body);
      if (document.activeElement?.matches?.(".doc select")) document.activeElement.blur();
      set(next);
      if (done) toast(done);
    } catch (err) {
      toast(err.message);
      reload();
    }
  }

  function link(s, nick) {
    act(
      nick ? { action: "link", id: s.id, nick } : { action: "unlink", id: s.id },
      nick ? `Propojeno s účtem ${nick}` : "Účet odpojený",
    );
  }

  function deleteDate(d) {
    if (confirm(`Zrušit termín ${plain(d)}? Smaže se i docházka zapsaná v ten den.`))
      act({ action: "delete_date", date: d }, "Termín zrušený");
  }

  // Dnešní lekce na očích: tabulku posunout jen když je mimo.
  let wrap = $state();
  $effect(() => {
    if (!v || !wrap) return;
    tick().then(() => {
      const t = wrap.querySelector("thead .today");
      if (t) wrap.scrollLeft = Math.max(0, t.offsetLeft + t.offsetWidth - wrap.clientWidth + 80);
    });
  });

  // ---------- CSV ----------
  function csv() {
    const { dates, students, marks, today } = v;
    // = + - @ na začátku by Excel spustil jako vzorec
    const q = (x) =>
      `"${String(x ?? "")
        .replace(/^[=+\-@]/, "'$&")
        .replace(/"/g, '""')}"`;
    const rows = [
      ["Jméno", "Datum narození", "E-mail rodiče", ...dates.map(plain), "Přítomen"],
      ...students.map((s) => [
        s.name,
        s.born ? plain(s.born) : "",
        s.email,
        ...dates.map((d) => (marks[d]?.[s.id] || "").toUpperCase()),
        dates.filter((d) => marks[d]?.[s.id] === "p").length,
      ]),
    ];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(["﻿" + rows.map((r) => r.map(q).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" }),
    );
    a.download = `dochazka-${today}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ---------- dialog: přidat nebo upravit žáka, přidat termín ----------
  let dlg = $state(),
    form = $state({}),
    dlgKind = $state("student"),
    editing = $state(null),
    msg = $state(""),
    busy = $state(false);

  async function openDialog(kind, s = null) {
    dlgKind = kind;
    editing = s;
    msg = "";
    form =
      kind === "date"
        ? { date: "" }
        : { name: s?.name ?? "", born: s?.born ? plain(s.born) : "", email: s?.email ?? "" };
    dlg.showModal();
    await tick();
    dlg.querySelector("input").focus();
  }

  async function submit(e) {
    e.preventDefault();
    const action = dlgKind === "date" ? "add_date" : editing ? "edit_student" : "add_student";
    const body = { action, ...form };
    if (editing) body.id = editing.id;
    for (const k of ["born", "date"]) {
      if (!body[k]?.trim()) continue;
      const iso = czDate(body[k]);
      if (!iso) {
        msg = "Datum napiš jako den. měsíc. rok, třeba 17. 12. 2026.";
        dlg.querySelector(`[name=${k}]`).focus();
        return;
      }
      body[k] = iso;
    }
    busy = true;
    try {
      const next = await api("/api/admin/attendance", body);
      dlg.close();
      set(next);
      toast({ add_student: `Přidáno: ${body.name}`, edit_student: "Uloženo", add_date: "Termín přidaný" }[action]);
    } catch (err) {
      msg = err.message;
    }
    busy = false;
  }

  function removeStudent(s) {
    if (!confirm(`Smazat žáka ${s.name} i s jeho docházkou? Vrátit to nejde.`)) return;
    dlg.close();
    act({ action: "delete_student", id: s.id }, "Žák smazaný");
  }
</script>

<article class="doc">
  {#if view.error && !v}
    <div class="empty">
      <h1>Docházka se nenačetla</h1>
      <p>Server teď neodpovídá. Zkus to za chvíli znovu.</p>
    </div>
  {:else if v}
    <h1>Docházka</h1>
    <p class="lede">
      Kdo byl v den lekce přihlášený na webu, má čárkovaný návrh. Zapíše se, až ho potvrdíš. Účet žáka propojíš ve
      sloupci Účet. Jména, data narození a e-maily vidíš jen ty.
    </p>
    {#each pending as d (d)}
      <div class="note">
        <Icon name="check" /><span>
          {dayLabel(d)}: {plural(v.suggest[d].length, "návrh", "návrhy", "návrhů")} „přítomen“
        </span>
        <button class="btn btn-primary" onclick={() => act({ action: "confirm", date: d }, `Zapsáno: ${dayLabel(d)}`)}>
          Potvrdit
        </button>
      </div>
    {/each}
    <div class="att-bar">
      <button class="btn btn-primary" onclick={() => openDialog("student")}>Přidat žáka</button>
      <button class="btn" onclick={() => openDialog("date")}><Icon name="cal" />Přidat termín</button>
      <span class="spacer"></span>
      {#if v.students.length}
        <button class="btn btn-ghost" onclick={csv}>Stáhnout CSV</button>
        <button class="btn btn-ghost" onclick={() => print()}>Tisk</button>
      {/if}
    </div>
    <ul class="legend att-legend" aria-label="Stavy docházky">
      {#each Object.entries(ATT) as [k, [ic, label]] (k)}<li data-state={k}><Icon name={ic} />{label}</li>{/each}
      <li>Klik na buňku přepíná stav</li>
    </ul>
    {#if v.students.length}
      <div class="att-wrap" bind:this={wrap}>
        <table class="att">
          <thead>
            <tr>
              <th class="who" scope="col">Žák</th>
              <th class="acc" scope="col">Účet</th>
              {#each v.dates as d (d)}
                <th scope="col" class={{ today: d === v.today }}>
                  {weekday(d)}<b>{dayLabel(d)}</b>
                  <button
                    class="att-x"
                    aria-label="Zrušit termín {plain(d)}"
                    title="Zrušit termín"
                    onclick={() => deleteDate(d)}
                  >
                    <Icon name="close" />
                  </button>
                </th>
              {/each}
              <th class="sum" scope="col">Celkem</th>
            </tr>
          </thead>
          <tbody>
            {#each v.students as s (s.id)}
              {const y = $derived(age(s.born, v.today))}
              <tr>
                <th scope="row" class="who">
                  <div class="att-name">
                    <span>
                      {s.name}{#if y !== null}<small>{y} let</small>{/if}
                    </span>
                    <button
                      class="btn btn-ghost icon-btn"
                      aria-label="Upravit: {s.name}"
                      title="Upravit"
                      onclick={() => openDialog("student", s)}
                    >
                      <Icon name="edit" />
                    </button>
                  </div>
                </th>
                <td class="acc">
                  <select
                    class="field"
                    aria-label="Účet žáka {s.name}"
                    value={s.nick ?? ""}
                    onchange={(e) => link(s, e.currentTarget.value)}
                  >
                    <option value="">bez účtu</option>
                    {#each [s.nick, ...v.accounts].filter(Boolean) as n (n)}<option value={n}>{n}</option>{/each}
                  </select>
                </td>
                {#each v.dates as d (d)}
                  {const st = $derived(mark(s, d))}
                  {const sug = $derived(suggested(s, d))}
                  <td class={{ today: d === v.today }}>
                    <button
                      class={["att-c", { sug }]}
                      data-state={st || undefined}
                      aria-label="{s.name}, {dayLabel(d)}: {st ? ATT[st][1] : sug ? 'návrh přítomen' : 'nezapsáno'}"
                      title={sug ? "Byl ten den přihlášený na webu" : ""}
                      onclick={() => act({ action: "mark", id: s.id, date: d, state: ATT_NEXT[st] })}
                    >
                      {#if st}<Icon name={ATT[st][0]} />{:else if sug}<Icon name="check" />{/if}
                    </button>
                  </td>
                {/each}
                <td class="sum" title="Přítomen / zapsáno">
                  {v.dates.filter((d) => mark(s, d) === "p").length}/{v.dates.filter((d) => mark(s, d)).length}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <p class="sub">Zatím tu nikdo není. Začni tlačítkem Přidat žáka.</p>
    {/if}
  {/if}
</article>

<dialog id="att-dlg" bind:this={dlg} aria-labelledby="att-title">
  {#if dlgKind === "date"}
    <h2 id="att-title">Přidat termín</h2>
    <p>Lekce navíc nebo náhradní termín.</p>
  {:else}
    <h2 id="att-title">{editing ? "Upravit žáka" : "Přidat žáka"}</h2>
    <p>Tyto údaje vidíš jen ty, žákům se neposílají.</p>
  {/if}
  <form onsubmit={submit}>
    {#if dlgKind === "date"}
      <label>
        Datum lekce<input
          class="field"
          name="date"
          bind:value={form.date}
          inputmode="numeric"
          placeholder="17. 12. 2026"
          autocomplete="off"
          required
        />
      </label>
    {:else}
      <label>
        Jméno a příjmení<input
          class="field"
          name="name"
          bind:value={form.name}
          maxlength="60"
          required
          autocomplete="off"
        />
      </label>
      <label>
        Datum narození<input
          class="field"
          name="born"
          bind:value={form.born}
          inputmode="numeric"
          placeholder="17. 12. 2026"
          autocomplete="off"
        />
      </label>
      <label>
        E-mail rodiče<input
          class="field"
          name="email"
          bind:value={form.email}
          type="email"
          maxlength="100"
          autocomplete="off"
        />
      </label>
      {#if editing?.email}<p class="mail"><a href="mailto:{editing.email}">Napsat rodiči</a></p>{/if}
    {/if}
    <p class="acct-msg" role="status">{msg}</p>
    <div class="row">
      {#if editing && dlgKind === "student"}
        <button type="button" class="btn btn-ghost btn-danger" onclick={() => removeStudent(editing)}>
          Smazat žáka
        </button>
        <span class="spacer"></span>
      {/if}
      <button type="button" class="btn" onclick={() => dlg.close()}>Zrušit</button>
      <button class="btn btn-primary" disabled={busy}>{editing && dlgKind === "student" ? "Uložit" : "Přidat"}</button>
    </div>
  </form>
</dialog>
