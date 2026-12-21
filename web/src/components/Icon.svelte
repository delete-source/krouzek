<script>
  let { name, class: cls = "" } = $props();
</script>

<svg class={cls} aria-hidden="true"><use href="#i-{name}" /></svg>
