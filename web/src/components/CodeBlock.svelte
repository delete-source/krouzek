<script>
  import Icon from "./Icon.svelte";
  import { highlight } from "../lib/text.js";
  import { toast } from "../lib/toast.svelte.js";
  import { openFree } from "../lib/play.svelte.js";

  let { src } = $props();
  let pre = $state();

  async function copy() {
    try {
      await navigator.clipboard.writeText(src);
      toast("Zkopírováno");
    } catch {
      // bez práv ke schránce aspoň označit, ať jde zkopírovat ručně
      const r = document.createRange();
      r.selectNodeContents(pre);
      getSelection().removeAllRanges();
      getSelection().addRange(r);
    }
  }
</script>

<div class="code">
  <pre bind:this={pre}><code>{@html highlight(src)}</code></pre>
  <div class="tools">
    <button class="btn" onclick={copy}><Icon name="copy" />Kopírovat</button>
    <button class="btn" onclick={() => openFree(src)}><Icon name="play" />Zkusit</button>
  </div>
</div>
