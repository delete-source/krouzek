<script>
  // Pojmy, které úloha skládá dohromady, s odkazem na jejich vysvětlení.
  import { atomOf } from "../lib/state.svelte.js";

  let { uses } = $props();
</script>

<ul class="uses" aria-label="Skládá pojmy">
  {#each uses as u, k (u)}
    {const hit = $derived(atomOf(u))}
    {#if k}<li class="plus" aria-hidden="true">+</li>{/if}
    <li><a href="#a-{u}" title={hit?.topic.title ?? ""}>{hit?.atom.title ?? u}</a></li>
  {/each}
</ul>
