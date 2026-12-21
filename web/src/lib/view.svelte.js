// Data stránky Žebříček, Docházka nebo Postup: načíst při otevření a po každé změně na serveru.
import { getJson } from "./api.js";
import { app } from "./state.svelte.js";

// skip(): vrací true, když učitel zrovna něco vyplňuje a stránka se nemá překreslit.
export function pageData(url, title, skip = () => false) {
  const view = $state({ data: null, error: false });
  let seq = 0;
  async function reload() {
    const mine = ++seq;
    try {
      const v = await getJson(url);
      if (mine === seq && !skip()) {
        view.data = v;
        view.error = false;
      }
    } catch {
      if (mine === seq) view.error = true;
    }
  }
  $effect(() => {
    document.title = `${title} · Python kroužek`;
    app.reloads;
    reload();
    return () => seq++; // po odchodu ze stránky pozdní odpověď zahodit
  });
  // Data z POST jsou čerstvější než případné načítání, které ještě běží: to zneplatnit.
  const set = (v) => {
    seq++;
    view.data = v;
    view.error = false;
  };
  return { view, reload, set };
}
