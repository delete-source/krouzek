// Omezení výpisu v konzoli: nekonečný cyklus s print by jinak zahltil stránku.
export const OUT_MAX = 20_000; // znaků ve všech položkách dohromady
const NOTE = "Starší výpis je pryč, vidíš jen jeho konec.\n";

// Nechá jen konec výpisu, nahoru dá poznámku. Položky mění na místě a vrací počet znaků, který zbyl.
export function trimOutput(items) {
  let size = 0;
  for (let i = items.length - 1; i >= 0; i--) {
    const len = items[i].t === "text" && items[i].text !== NOTE ? items[i].text.length : 0;
    if (size + len <= OUT_MAX) {
      size += len;
      continue;
    }
    items[i].text = items[i].text.slice(len - (OUT_MAX - size));
    items.splice(0, i, { t: "text", cls: "hint", text: NOTE });
    return OUT_MAX;
  }
  return size;
}
