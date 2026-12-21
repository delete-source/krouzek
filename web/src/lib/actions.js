// Svelte akce: prvek dostane fokus hned po vložení do stránky.
export function focusOnMount(node) {
  node.focus({ preventScroll: true });
}
