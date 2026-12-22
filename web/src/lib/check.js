// Které povinné části (check.code úkolu) v programu chybí. Stejné pravidlo má server/test_app.py.
// Klíčová slova platí jen jako celá slova, jinak by „for“ splnilo už forward.
const WORDS = new Set(["for", "if", "elif", "while", "break", "return"]);
export const missingParts = (src, parts) =>
  parts.filter((part) => !(WORDS.has(part) ? new RegExp(`\\b${part}\\b`).test(src) : src.includes(part)));
