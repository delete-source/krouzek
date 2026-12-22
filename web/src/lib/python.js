// Spouštění Pythonu přes Skulpt (načtený v main.js) a české rady k chybám.

// Bez standardní knihovny (druhý skript) by spadl i první import.
export const pythonReady = () => typeof Sk !== "undefined" && !!Sk.builtinFiles;

const readFile = (f) => {
  if (Sk.builtinFiles?.files[f] === undefined) throw new Error("Soubor nenalezen: " + f);
  return Sk.builtinFiles.files[f];
};

// Spustí program. output(text) dostává výstup print, input(prompt) vrací odpověď (i Promise),
// stopped() se ptá, jestli uživatel nezmáčkl Zastavit. execLimit v ms hlídá nekonečný cyklus při ověřování.
export function runPython(src, { output, input, stopped, execLimit = null }) {
  Sk.configure({
    output,
    read: readFile,
    inputfun: input,
    inputfunTakesPrompt: true,
    __future__: Sk.python3,
    yieldLimit: 100,
    execLimit,
  });
  return Sk.misceval.asyncToPromise(() => Sk.importMainWithBody("<stdin>", false, src, true), {
    "*": () => {
      if (stopped()) throw new Error("STOP");
    },
  });
}

// Jen kontrola syntaxe, nic nespouští. Vrací chybu, nebo null.
export function compileError(src) {
  try {
    Sk.configure({ __future__: Sk.python3 });
    Sk.compile(src, "main.py", "exec");
    return null;
  } catch (err) {
    return err;
  }
}

// Rozloží chybu ze Skulptu na typ, zprávu a číslo řádku.
export function pyErrorInfo(err) {
  const text = String(err);
  const type = err.tp$name || (text.match(/^(\w+)/) || [])[1] || "Error";
  let msg = "";
  try {
    msg = String(Sk.ffi.remapToJs(err.args)[0] ?? "");
  } catch {}
  if (!msg) msg = text.replace(/^\w+:\s*/, "");
  msg = msg.replace(/ on line \d+$/, "");
  const line = err.traceback?.[0]?.lineno ?? (Number((text.match(/on line (\d+)/) || [])[1]) || null);
  return { type, msg, line };
}

// Česká rada k chybě Pythonu. Hláška zůstává anglicky jako v opravdovém Pythonu.
export function hintFor(type, msg) {
  let m;
  switch (type) {
    case "NameError":
      m = msg.match(/name '(.+?)'/);
      return `Python nezná jméno ${m ? `„${m[1]}“` : ""}. Je to překlep, nebo proměnnou používáš dřív, než ji vytvoříš?`;
    case "SyntaxError":
      return "Python nerozumí zápisu. Zkontroluj uvozovky, závorky a dvojtečku na konci if, for, while a def. Chyba bývá i o řádek výš.";
    case "IndentationError":
      return "Špatné odsazení. Řádky pod if, for, while a def musí být odsazené o 4 mezery, všechny stejně.";
    case "TypeError":
      if (/concatenate|unsupported operand/.test(msg))
        return "Spojuješ text a číslo. Číslo převeď na text přes str(), nebo text na číslo přes int().";
      if (/not callable/.test(msg))
        return "Voláš se závorkami něco, co není funkce. Nepřepsal jsi třeba print proměnnou?";
      return "Hodnota má jiný typ, než Python čeká (text místo čísla nebo naopak).";
    case "ValueError":
      m = msg.match(/: '(.*)'$/);
      return m ? `int() dostal „${m[1]}“ a to není celé číslo.` : "Funkce dostala hodnotu, se kterou neumí pracovat.";
    case "ZeroDivisionError":
      return "Dělíš nulou. To v matematice ani v Pythonu nejde.";
    case "IndexError":
      return "Takový prvek v seznamu není. Pozor, počítá se od 0, poslední je seznam[-1].";
    case "AttributeError":
      m = msg.match(/attribute '(.+?)'/);
      return `Tahle hodnota nemá ${m ? `„${m[1]}“` : "takovou metodu"}. Je to překlep v názvu?`;
    case "KeyError":
      return "Takový klíč ve slovníku není.";
    default:
      return "";
  }
}

// Vše, co výpis chyby v konzoli potřebuje: jako v Pythonu (soubor, řádek, kód, typ: zpráva) a česká rada.
export function errorReport(err, src) {
  const { type, msg, line } = pyErrorInfo(err);
  return {
    type,
    msg,
    line,
    traceback: !/SyntaxError|IndentationError/.test(type),
    codeLine: line ? (src.split("\n")[line - 1] ?? "").trim() : "",
    hint: hintFor(type, msg),
  };
}
