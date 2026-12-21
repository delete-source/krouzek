<script>
  import { app } from "../lib/state.svelte.js";
  import { logoutStudent } from "../lib/play.svelte.js";

  let dlg = $state();

  export function open() {
    if (app.student) dlg.showModal();
  }
</script>

<dialog bind:this={dlg} aria-labelledby="acct-title">
  <h2 id="acct-title">Účet: {app.student}</h2>
  <p>
    Odznaky a body najdeš v Žebříčku. Zapomenutý PIN nebo heslo ti nastaví učitel. Na školním počítači se na konci
    odhlas.
  </p>
  <div class="row">
    <button class="btn" onclick={logoutStudent}>Odhlásit</button>
    <a class="btn btn-primary" href="#zebricek" onclick={() => dlg.close()}>Žebříček</a>
  </div>
</dialog>
