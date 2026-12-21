<script>
  import { tick } from "svelte";
  import { api } from "../lib/api.js";
  import { toast } from "../lib/toast.svelte.js";
  import { load } from "../lib/state.svelte.js";

  let dlg = $state(),
    passEl = $state();
  let pass = $state(""),
    msg = $state(""),
    busy = $state(false);

  export async function open() {
    pass = msg = "";
    dlg.showModal();
    await tick();
    passEl.focus();
  }

  export async function logout() {
    try {
      await api("/api/admin/logout");
      toast("Odhlášeno");
      await load();
    } catch (err) {
      toast(err.message);
    }
  }

  async function submit(e) {
    e.preventDefault();
    busy = true;
    try {
      await api("/api/admin/login", { password: pass });
      dlg.close();
      toast("Přihlášeno jako učitel");
      await load();
    } catch (err) {
      msg = err.message;
      passEl.select();
    }
    busy = false;
  }
</script>

<dialog bind:this={dlg} aria-labelledby="login-title">
  <h2 id="login-title">Přihlášení učitele</h2>
  <p>Učitel odemyká sekce. Žákům se odemknou hned, bez obnovení stránky.</p>
  <form onsubmit={submit}>
    <input
      class="field"
      bind:this={passEl}
      bind:value={pass}
      type="password"
      placeholder="Heslo učitele"
      aria-label="Heslo učitele"
      autocomplete="current-password"
      required
    />
    <p class="msg" role="alert">{msg}</p>
    <div class="row">
      <button class="btn" type="button" onclick={() => dlg.close()}>Zrušit</button>
      <button class="btn btn-primary" type="submit" disabled={busy}>Přihlásit</button>
    </div>
  </form>
</dialog>
