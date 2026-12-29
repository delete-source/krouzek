<script>
  import { pageData } from "../lib/view.svelte.js";

  const { view } = pageData("/api/admin/progress", "Postup");
  const v = $derived(view.data);
  const total = $derived(v ? v.sections.reduce((a, x) => a + x.count, 0) : 0);
</script>

<article class="doc">
  {#if view.error && !v}
    <div class="empty">
      <h1>Postup se nenačetl</h1>
      <p>Server teď neodpovídá. Zkus to za chvíli znovu.</p>
    </div>
  {:else if v}
    <h1>Postup</h1>
    <p class="lede">Kolik úkolů má kdo splněných v jednotlivých sekcích. Zeleně jsou sekce hotové celé.</p>
    {#if v.students.length}
      <div class="att-wrap">
        <table class="att prog">
          <thead>
            <tr>
              <th class="who" scope="col">Žák</th>
              {#each v.sections as x (x.id)}<th scope="col"><b>{x.title}</b></th>{/each}
              <th class="sum" scope="col">Celkem</th>
            </tr>
          </thead>
          <tbody>
            {#each v.students as r (r.nick)}
              <tr>
                <th scope="row" class="who">{r.nick}</th>
                {#each r.done as n, i (i)}
                  <td class={{ full: n && n === v.sections[i].count }}>{n ? `${n}/${v.sections[i].count}` : "–"}</td>
                {/each}
                <td class="sum">{r.done.reduce((a, n) => a + n, 0)}/{total}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <p class="sub">Zatím si nikdo nezaložil účet.</p>
    {/if}
  {/if}
</article>
