<script>
  import { BADGES } from "../lib/badges.js";

  let { kind } = $props();
</script>

<svg class="badge {kind}" aria-hidden="true"><use href="#i-{BADGES[kind][0]}" /></svg>
