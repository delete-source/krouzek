<script>
  import Icon from "./Icon.svelte";
  import { toastState } from "../lib/toast.svelte.js";
</script>

<div class={["toast", { on: toastState.on }]} role="status" aria-live="polite">
  <Icon name="check" /><span>{toastState.text}</span>
</div>
