// Varování k typickým chybám začátečníků. Vrací [{ line, kind: "e" | "w", text }].
export function lintWarnings(src) {
  const ls = src.split("\n").map((l) => l.replace(/"[^"]*"|'[^']*'/g, '""').replace(/#.*/, ""));
  const found = [],
    texts = new Set();
  const add = (i, kind, text) => found.push({ line: i + 1, kind, text });
  ls.forEach((l, i) => {
    const ind = l.match(/^ */)[0].length;
    if (l.trim() && ind % 4) add(i, "w", "Odsazení má být násobek 4 mezer.");
    if (/^\s*(if|elif|while)\b/.test(l) && /(^|[^=!<>])=($|[^=])/.test(l))
      add(i, "e", "V podmínce porovnávej pomocí ==. Jedno = jen ukládá do proměnné.");
    // proměnné s textem z input(), dokud se nepřepíšou
    const m = l.match(/^\s*(\w+)\s*=\s*input\(/);
    if (m) texts.add(m[1]);
    else texts.delete((l.match(/^\s*(\w+)\s*=[^=]/) || [])[1]);
    for (const v of texts) {
      const n = `(\\b${v}\\s*([-+*/%<>]=?|==)\\s*\\d|\\d\\s*([-+*/%<>]=?|==)\\s*${v}\\b)`;
      if (new RegExp(n).test(l)) {
        add(i, "w", `${v} je text z input(). Na počítání a porovnání s číslem ho převeď přes int().`);
        break;
      }
    }
    if (/^\s*while\s+True\s*:/.test(l)) {
      let brk = false;
      for (let j = i + 1; j < ls.length; j++) {
        if (!ls[j].trim()) continue;
        if (ls[j].match(/^ */)[0].length <= ind) break;
        if (/\b(break|return)\b/.test(ls[j])) brk = true;
      }
      if (!brk) add(i, "w", "Cyklus while True nemá break, takže nikdy neskončí.");
    }
  });
  return found;
}
