// Drobnosti pro text: localStorage, escapování HTML, zvýraznění Pythonu, české tvary.

export const store = {
  get(k) {
    try {
      return localStorage.getItem(k);
    } catch {
      return null;
    }
  },
  set(k, v) {
    try {
      localStorage.setItem(k, v);
    } catch {}
  },
};

export const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );

// Text z obsahu s `kódem` v obrácených uvozovkách. Výsledek je bezpečné HTML pro {@html}.
export const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");

// Jednoduché zvýraznění Pythonu: komentáře, texty, čísla, klíčová slova, vestavěné funkce.
const KW =
  "if|elif|else|while|for|in|def|return|import|from|break|continue|and|or|not|True|False|None|as|pass|with|try|except";
const FN = "print|input|int|float|str|len|range|round|sum|min|max|abs|list";
const TOKENS = new RegExp(
  `(#.*$)|([fF]?"(?:[^"\\\\\\n]|\\\\.)*"|[fF]?'(?:[^'\\\\\\n]|\\\\.)*')|\\b(\\d+(?:\\.\\d+)?)\\b|\\b(${KW})\\b|\\b(${FN})(?=\\()`,
  "gm",
);
export function highlight(src) {
  let out = "",
    last = 0;
  for (const m of src.matchAll(TOKENS)) {
    out += esc(src.slice(last, m.index));
    const cls = m[1] ? "com" : m[2] ? "str" : m[3] ? "num" : m[4] ? "kw" : "fn";
    out += `<span class="tk-${cls}">${esc(m[0])}</span>`;
    last = m.index + m[0].length;
  }
  return out + esc(src.slice(last));
}

export const fmt = (n) => Number(n).toLocaleString("cs-CZ");
export const plural = (n, one, few, many) => `${n} ${n === 1 ? one : n >= 2 && n <= 4 ? few : many}`;
export const LEVELS = { 1: "Lehký", 2: "Střední", 3: "Těžký", 4: "Expert" };

// ---------- data ----------
export const dayLabel = (d) => {
  const [, m, day] = d.split("-").map(Number);
  return `${day}. ${m}.`;
};
export const plain = (d) => {
  const [y, m, day] = d.split("-");
  return `${+day}. ${+m}. ${y}`;
};
export const fmtDate = (at) => {
  const m = String(at || "").match(/^\d{4}-(\d\d)-(\d\d)/);
  return m ? `${+m[2]}. ${+m[1]}.` : "";
};
// Obě data v ISO, takže měsíc a den jdou porovnat jako text.
export const age = (born, today) =>
  born ? today.slice(0, 4) - born.slice(0, 4) - (today.slice(5) < born.slice(5) ? 1 : 0) : null;

// „17. 12. 2026“ nebo „17.12.2026“ → ISO; neplatné datum → null. Pole type=date by v anglickém prohlížeči chtělo mm/dd/yyyy.
export function czDate(v) {
  const m = v.trim().match(/^(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})$/);
  if (!m) return null;
  const iso = `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`,
    d = new Date(iso + "T12:00");
  return d.getDate() === +m[1] && d.getMonth() + 1 === +m[2] ? iso : null;
}
