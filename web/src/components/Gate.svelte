<script>
  // Brána = přihlášení k účtu žáka. Server bez přihlášení obsah nepošle (401).
  import { tick, untrack } from "svelte";
  import { api } from "../lib/api.js";
  import { toast } from "../lib/toast.svelte.js";
  import { app, loadError, loadSafely } from "../lib/state.svelte.js";

  let { onteacher } = $props();

  let shown = $state(false),
    unlocked = $state(false),
    opening = $state(false);
  let mode = $state("login"),
    kind = $state("pin");
  let nick = $state(""),
    code = $state(""),
    secret = $state(""),
    msg = $state(""),
    bad = $state(false),
    busy = $state(false);
  let nickEl = $state(),
    secretEl = $state();
  const reg = $derived(mode === "register");

  // Ukázat hned; schovat s animací odemčeného zámku.
  $effect(() => {
    const want = app.gate;
    untrack(() => {
      if (want && !shown) {
        shown = true;
        document.body.style.overflow = "hidden";
        tick().then(() => nickEl?.focus());
      } else if (!want && shown && !unlocked) {
        unlocked = true;
        setTimeout(() => (opening = true), 280);
        setTimeout(() => {
          shown = unlocked = opening = false;
          document.body.style.overflow = "";
        }, 1000);
      }
    });
  });

  async function setMode(m) {
    mode = m;
    await tick();
    nickEl.focus();
  }
  async function setKind(k) {
    kind = k;
    await tick();
    secretEl.focus();
  }

  async function submit(e) {
    e.preventDefault();
    busy = true;
    try {
      const r = await api(reg ? "/api/account/register" : "/api/account/login", {
        nick: nick.trim(),
        secret,
        code: reg ? code.trim() : undefined,
      });
      await loadSafely();
      msg = loadError.on ? "Obsah se nenačetl. Zkusím to znovu za pár sekund." : "";
      if (reg) toast(`Účet ${r.nick} je založený`);
    } catch (err) {
      bad = false;
      await tick();
      bad = true;
      msg = err.message;
      secretEl.select();
    }
    busy = false;
  }
</script>

{#if shown}
  <div class="gate" class:unlocked class:opening role="dialog" aria-modal="true" aria-labelledby="gate-title">
    <div class="gate-box">
      <svg class="lock" viewBox="0 0 64 64" aria-hidden="true">
        <path
          class="shackle"
          d="M20 30V20a12 12 0 0 1 24 0v10"
          fill="none"
          stroke="currentColor"
          stroke-width="3"
          stroke-linecap="round"
        />
        <rect x="13" y="29" width="38" height="28" rx="6" fill="none" stroke="currentColor" stroke-width="3" />
        <circle cx="32" cy="41" r="3" fill="currentColor" /><path
          d="M32 43v5"
          stroke="currentColor"
          stroke-width="3"
          stroke-linecap="round"
        />
      </svg>
      <div>
        <h1 id="gate-title">Python kroužek</h1>
        <p>Přihlas se svým účtem z kroužku.</p>
      </div>
      <div class="gate-acct">
        <div class="seg" role="tablist" aria-label="Přihlásit nebo založit účet">
          <button type="button" role="tab" aria-selected={!reg} onclick={() => setMode("login")}>Mám účet</button>
          <button type="button" role="tab" aria-selected={reg} onclick={() => setMode("register")}>Nový účet</button>
        </div>
        <form onsubmit={submit}>
          <input
            class="field"
            bind:this={nickEl}
            bind:value={nick}
            placeholder="Přezdívka"
            aria-label="Přezdívka"
            autocomplete="username"
            maxlength="20"
            autocapitalize="off"
            spellcheck="false"
            required
          />
          {#if reg}
            <input
              class="field"
              bind:value={code}
              placeholder="Kód třídy od učitele"
              aria-label="Kód třídy"
              autocomplete="off"
              autocapitalize="off"
              spellcheck="false"
              required
            />
            <div class="seg" aria-label="Čím se budeš přihlašovat">
              <button type="button" aria-pressed={kind === "pin"} onclick={() => setKind("pin")}>PIN</button>
              <button type="button" aria-pressed={kind === "pass"} onclick={() => setKind("pass")}>Heslo</button>
            </div>
          {/if}
          {#if reg && kind === "pin"}
            <input
              class="field"
              class:bad
              bind:this={secretEl}
              bind:value={secret}
              type="password"
              inputmode="numeric"
              maxlength="4"
              pattern={"\\d{4}"}
              placeholder="PIN, 4 číslice"
              aria-label="PIN"
              autocomplete="new-password"
              required
            />
          {:else if reg}
            <input
              class="field"
              class:bad
              bind:this={secretEl}
              bind:value={secret}
              type="password"
              minlength="8"
              placeholder="Heslo, aspoň 8 znaků"
              aria-label="Heslo"
              autocomplete="new-password"
              required
            />
          {:else}
            <input
              class="field"
              class:bad
              bind:this={secretEl}
              bind:value={secret}
              type="password"
              placeholder="PIN nebo heslo"
              aria-label="PIN nebo heslo"
              autocomplete="current-password"
              required
            />
          {/if}
          <button class="btn btn-primary btn-lg" disabled={busy}>{reg ? "Založit účet" : "Přihlásit"}</button>
          <p class="msg" role="alert">{msg}</p>
        </form>
        {#if reg}<p class="hint">Přezdívka bude vidět v žebříčku, nepiš celé skutečné jméno.</p>{/if}
      </div>
      <button class="linkbtn" onclick={onteacher}>Jsem učitel</button>
    </div>
  </div>
{/if}
