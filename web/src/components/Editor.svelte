<script>
  // Editor kódu: textarea s průhledným textem, pod ní zvýraznění a vlnky pod chybami.
  // Navíc čísla řádků, našeptávač, párové závorky, Tab/Shift+Tab a odsazení po Enteru.
  import { tick } from "svelte";
  import { esc, highlight } from "../lib/text.js";
  import { lintWarnings } from "../lib/lint.js";
  import { pythonReady, compileError, pyErrorInfo, hintFor } from "../lib/python.js";
  import { play, setCode, run, verify } from "../lib/play.svelte.js";

  let code = $state(),
    gutter = $state(),
    hl = $state(),
    sq = $state(),
    acEl = $state();

  export const focus = () => code?.focus({ preventScroll: true });

  const lineCount = $derived(play.code.split("\n").length);

  // ---------- vlnky a varování ----------
  let found = $state([]);
  function lint() {
    const src = play.code,
      n = src.split("\n").length;
    const list = lintWarnings(src);
    if (play.runErr) list.push(play.runErr);
    // Sk.configure by běžícímu programu přepsalo výstup, proto syntaxi kontrolujeme jen mimo běh.
    else if (!play.running && pythonReady() && src.trim()) {
      const err = compileError(src);
      if (err) {
        const { type, line } = pyErrorInfo(err);
        const at = Math.min(line || n, n);
        if (!list.some((f) => f.line === at && f.kind === "e"))
          list.push({ line: at, kind: "e", text: hintFor(type, "") || type });
      }
    }
    found = list.sort((a, b) => (a.kind === b.kind ? a.line - b.line : a.kind === "e" ? -1 : 1));
  }
  // Po psaní počkat 500 ms; chyba z běhu programu se ukáže hned.
  $effect(() => {
    play.code;
    const now = !!play.runErr;
    const timer = setTimeout(lint, now ? 0 : 500);
    return () => clearTimeout(timer);
  });

  const squiggles = $derived.by(() => {
    const marks = new Map();
    for (const f of found) if (marks.get(f.line) !== "e") marks.set(f.line, f.kind);
    return (
      play.code
        .split("\n")
        .map((l, i) => {
          const k = marks.get(i + 1),
            ind = l.match(/^ */)[0];
          return k && l.trim() ? esc(ind) + `<span class="${k}">${esc(l.slice(ind.length))}</span>` : esc(l);
        })
        .join("\n") + "\n"
    );
  });

  function syncScroll() {
    if (!code) return;
    gutter.scrollTop = hl.scrollTop = sq.scrollTop = code.scrollTop;
    hl.scrollLeft = sq.scrollLeft = code.scrollLeft;
  }
  $effect(() => {
    play.code;
    found;
    tick().then(syncScroll);
  });

  // Po úpravě přes setRangeText převzít hodnotu textarey.
  function changed() {
    tip = null;
    setCode(code.value);
    suggest();
  }

  // ---------- párové závorky a uvozovky ----------
  const PAIRS = { "(": ")", "[": "]", "{": "}", '"': '"', "'": "'" };
  const CLOSERS = new Set([")", "]", "}", '"', "'"]);
  function autoPair(e) {
    // AltGr (česká klávesnice) hlásí Ctrl+Alt, ten pustit dál
    if ((e.ctrlKey || e.metaKey) && !e.altKey) return false;
    const { selectionStart: a, selectionEnd: b, value: v } = code;
    const prev = v[a - 1] || "",
      next = v[b] || "";
    const apply = () => {
      e.preventDefault();
      changed();
      return true;
    };
    // smazat prázdný pár naráz: (|) → |
    if (e.key === "Backspace" && a === b && PAIRS[prev] === next && next) {
      code.setRangeText("", a - 1, a + 1, "end");
      return apply();
    }
    if (e.key.length !== 1) return false;
    // zavírací znak, který už za kurzorem je, jen přeskočit
    if (CLOSERS.has(e.key) && a === b && next === e.key) {
      code.selectionStart = code.selectionEnd = a + 1;
      e.preventDefault();
      acClose();
      return true;
    }
    const close = PAIRS[e.key];
    if (!close) return false;
    // označený text obalit: Ahoj → "Ahoj"
    if (a !== b) {
      code.setRangeText(e.key + v.slice(a, b) + close, a, b, "end");
      code.setSelectionRange(a + 1, b + 1);
      return apply();
    }
    const isQuote = e.key === close;
    // uvozovku nepárovat uprostřed slova (např. apostrof)
    if (isQuote && (/\w/.test(prev) || /\w/.test(next))) return false;
    if (!isQuote && /\w/.test(next)) return false;
    code.setRangeText(e.key + close, a, b, "end");
    code.selectionStart = code.selectionEnd = a + 1;
    return apply();
  }

  // ---------- našeptávač ----------
  // Jen to, co se na kroužku probírá; plus jména, která žák v programu sám vytvořil.
  const AC_WORDS = [
    ["print", "funkce", "()"],
    ["input", "funkce", "()"],
    ["int", "funkce", "()"],
    ["str", "funkce", "()"],
    ["float", "funkce", "()"],
    ["len", "funkce", "()"],
    ["range", "funkce", "()"],
    ["round", "funkce", "()"],
    ["sum", "funkce", "()"],
    ["min", "funkce", "()"],
    ["max", "funkce", "()"],
    ["abs", "funkce", "()"],
    ["if", "příkaz"],
    ["elif", "příkaz"],
    ["else", "příkaz"],
    ["while", "příkaz"],
    ["for", "příkaz"],
    ["in", "příkaz"],
    ["def", "příkaz"],
    ["return", "příkaz"],
    ["import", "příkaz"],
    ["break", "příkaz"],
    ["continue", "příkaz"],
    ["and", "příkaz"],
    ["or", "příkaz"],
    ["not", "příkaz"],
    ["True", "hodnota"],
    ["False", "hodnota"],
    ["None", "hodnota"],
    ["random", "modul"],
    ["turtle", "modul"],
  ];
  const AC_AFTER_DOT = {
    random: ["randint", "choice", "shuffle", "random"],
    turtle: ["Turtle", "done"],
    "*": [
      "append",
      "upper",
      "lower",
      "split",
      "replace",
      "count",
      "forward",
      "backward",
      "left",
      "right",
      "color",
      "speed",
      "penup",
      "pendown",
      "goto",
      "circle",
      "shape",
      "pensize",
    ],
  };
  let acItems = $state([]),
    acIndex = $state(0),
    acPos = $state({ left: 4, top: 0 });
  let acStart = 0,
    charW = 0;

  function acClose() {
    acItems = [];
  }

  function suggest() {
    const pos = code.selectionStart;
    const before = code.value.slice(0, pos);
    const line = before.slice(before.lastIndexOf("\n") + 1);
    // v komentáři a v textu v uvozovkách nenašeptávat
    if (line.includes("#") || (line.split('"').length - 1) % 2 || (line.split("'").length - 1) % 2) return acClose();
    const m = line.match(/([A-Za-z_]\w*)\.(\w*)$/) || line.match(/()([A-Za-z_]\w*)$/);
    if (!m) return acClose();
    const [, obj, word] = m;
    if ((!obj && word.length < 2) || (obj && !word.length)) return acClose();
    let pool;
    if (obj)
      pool = (AC_AFTER_DOT[obj] || AC_AFTER_DOT["*"]).map((w) => [w, AC_AFTER_DOT[obj] ? "funkce" : "metoda", "()"]);
    else {
      const own = new Set(
        code.value
          .replace(/#.*$/gm, "")
          .replace(/(["'])(?:\\.|(?!\1).)*\1/g, "")
          .match(/\b[A-Za-z_]\w+\b/g) || [],
      );
      const known = new Set(AC_WORDS.map(([w]) => w));
      pool = [...AC_WORDS, ...[...own].filter((w) => !known.has(w) && w !== word).map((w) => [w, "tvoje jméno"])];
    }
    const items = pool.filter(([w]) => w.toLowerCase().startsWith(word.toLowerCase()) && w !== word).slice(0, 6);
    if (!items.length) return acClose();
    acStart = pos - word.length;
    acIndex = 0;
    acItems = items;
    place(line.length - word.length, before.split("\n").length);
  }

  // Seznam pod kurzorem; když se dolů nevejde, nad ním.
  // Rozměry textu v editoru: výška řádku, šířka znaku (písmo je neproporcionální) a vnitřní okraje.
  function metrics() {
    const cs = getComputedStyle(code);
    if (!charW) {
      const ctx = document.createElement("canvas").getContext("2d");
      ctx.font = cs.font;
      charW = ctx.measureText("m").width;
    }
    return { lh: parseFloat(cs.lineHeight), top: parseFloat(cs.paddingTop), left: parseFloat(cs.paddingLeft) };
  }

  async function place(col, row) {
    const { lh, top, left } = metrics();
    const x = left + col * charW - code.scrollLeft;
    const y = top + row * lh - code.scrollTop + 4;
    await tick();
    if (!acEl) return;
    acPos = {
      left: Math.max(4, Math.min(x, code.clientWidth - acEl.offsetWidth - 8)),
      top: y + acEl.offsetHeight > code.clientHeight ? y - lh - acEl.offsetHeight - 8 : y,
    };
  }

  function acAccept(i = acIndex) {
    const [w, , paren] = acItems[i];
    code.setRangeText(w + (paren || ""), acStart, code.selectionStart, "end");
    if (paren) code.selectionStart = code.selectionEnd = code.selectionStart - 1; // kurzor do závorek
    acClose();
    setCode(code.value);
    code.focus();
  }

  function acKey(e) {
    if (!acItems.length) return false;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      acIndex = (acIndex + (e.key === "ArrowDown" ? 1 : acItems.length - 1)) % acItems.length;
      return true;
    }
    if (e.key === "Tab" && !e.shiftKey) {
      e.preventDefault();
      acAccept();
      return true;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      acClose();
      return true;
    }
    if (e.key === "Enter" || e.key === "ArrowLeft" || e.key === "ArrowRight") acClose();
    return false;
  }

  // ---------- klávesy ----------
  function onkeydown(e) {
    tip = null;
    if (acKey(e) || autoPair(e)) return;
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      if (!e.shiftKey) run();
      else if (play.task?.check) verify();
      return;
    }
    if (e.key === "Tab") {
      e.preventDefault();
      const v = code.value,
        a = code.selectionStart,
        b = code.selectionEnd;
      const multi = v.slice(a, b).includes("\n");
      if (!e.shiftKey && !multi) code.setRangeText("    ", a, b, "end");
      else {
        // celé řádky výběru; výběr končící na začátku řádku ho nezahrne
        const s = v.lastIndexOf("\n", a - 1) + 1,
          end = multi && v[b - 1] === "\n" ? b - 1 : b;
        const ls = v.slice(s, end).split("\n");
        const moved = ls.map((l) => (e.shiftKey ? l.replace(/^ {1,4}/, "") : l ? "    " + l : l));
        if (multi) code.setRangeText(moved.join("\n"), s, end, "select");
        else {
          const cut = ls[0].length - moved[0].length;
          code.setRangeText(moved[0], s, s + ls[0].length, "start");
          code.selectionStart = code.selectionEnd = Math.max(s, a - cut);
        }
      }
      setCode(code.value);
    } else if (e.key === "Enter") {
      // zachová odsazení a po dvojtečce přidá 4 mezery
      e.preventDefault();
      const s = code.selectionStart,
        before = code.value.slice(0, s);
      const line = before.slice(before.lastIndexOf("\n") + 1);
      let ind = line.match(/^ */)[0];
      if (/:\s*$/.test(line)) ind += "    ";
      code.setRangeText("\n" + ind, s, code.selectionEnd, "end");
      setCode(code.value);
    }
  }

  // ---------- bublina nad vlnkou ----------
  // Vlnky leží pod textareou, proto se řádek a sloupec pod myší dopočítají z její pozice.
  let tip = $state(null);
  function hover(e) {
    if (acItems.length) return (tip = null);
    const { lh, top, left } = metrics(),
      r = code.getBoundingClientRect();
    const row = Math.floor((e.clientY - r.top + code.scrollTop - top) / lh);
    const col = (e.clientX - r.left + code.scrollLeft - left) / charW;
    const text = play.code.split("\n")[row] ?? "";
    const here = found.filter((f) => f.line === row + 1);
    // jen nad podtrženým textem, ne nad odsazením nebo prázdným místem za koncem řádku
    if (!here.length || col < text.match(/^ */)[0].length || col > text.trimEnd().length) return (tip = null);
    const below = top + (row + 1) * lh - code.scrollTop + 6;
    tip = {
      items: here,
      left: Math.max(4, Math.min(e.clientX - r.left, code.clientWidth - 330)),
      // u spodního okraje editoru se bublina otočí nad řádek
      top: below + 60 > code.clientHeight ? below - lh - 12 : below,
      up: below + 60 > code.clientHeight,
    };
  }

  const first = $derived(found[0]);
</script>

<!-- Skulpt se může donačíst až po otevření editoru: load počká na něj a syntaxe se zkontroluje znovu. -->
<svelte:window onload={lint} />

<div class="editor">
  <!-- prettier-ignore -->
  <div class="gutter" bind:this={gutter} aria-hidden="true">{Array.from({ length: lineCount }, (_, i) => i + 1).join("\n")}</div>
  <div class="edit-wrap">
    <pre bind:this={hl} aria-hidden="true">{@html highlight(play.code) + "\n"}</pre>
    <pre id="sq" bind:this={sq} aria-hidden="true">{@html squiggles}</pre>
    <textarea
      id="code"
      bind:this={code}
      value={play.code}
      spellcheck="false"
      autocapitalize="off"
      autocomplete="off"
      aria-label="Kód v Pythonu"
      role="combobox"
      aria-autocomplete="list"
      aria-controls="ac"
      aria-expanded={acItems.length > 0}
      aria-activedescendant={acItems.length ? "ac-" + acIndex : undefined}
      oninput={changed}
      {onkeydown}
      onblur={acClose}
      onclick={acClose}
      onmousemove={hover}
      onmouseleave={() => (tip = null)}
      onscroll={() => {
        tip = null;
        syncScroll();
        if (acItems.length) suggest();
      }}></textarea>
    <ul
      class="ac"
      id="ac"
      role="listbox"
      aria-label="Návrhy"
      bind:this={acEl}
      hidden={!acItems.length}
      style:left="{acPos.left}px"
      style:top="{acPos.top}px"
    >
      {#each acItems as [w, kind], i (w)}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <li
          id="ac-{i}"
          role="option"
          aria-selected={i === acIndex}
          onmousedown={(e) => {
            e.preventDefault();
            acAccept(i);
          }}
        >
          {w}<span>{kind}</span>
        </li>
      {/each}
      <li class="ac-help" role="presentation">Tab vloží · Esc zavře</li>
    </ul>
    {#if tip}
      <div class={["sq-tip", { up: tip.up }]} role="tooltip" style:left="{tip.left}px" style:top="{tip.top}px">
        {#each tip.items as f, i (i)}<p class={f.kind}>{f.text}</p>{/each}
      </div>
    {/if}
  </div>
</div>
<div class="lint {first?.kind ?? ''}" aria-live="polite" hidden={!first}>
  {#if first}<b>Řádek {first.line}:</b>
    {first.text}{#if found.length > 1}{" "}<span>(a {found.length - 1} další)</span>{/if}{/if}
</div>
