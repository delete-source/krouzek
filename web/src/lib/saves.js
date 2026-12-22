// Fronta neuloženého kódu úkolů. Drží každý úkol, dokud server nepotvrdí jeho nejnovější podobu.
const DELAY = 1000; // po posledním stisku klávesy
const RETRY = 5000; // po neúspěchu
const KEEPALIVE_MAX = 60_000; // prohlížeč dovolí 64 KiB pro všechny keepalive požadavky dohromady

// send(id, code, keepalive) vrací Promise; chyba s HTTP kódem ho má ve status.
// onError(id, err, permanent) dostane chybu, kterou má žák vidět, nebo nic, když žádná není.
export function createSaveQueue(send, onError) {
  const unsaved = new Map(); // id → nejnovější kód
  const sending = new Map(); // id → běžící ukládání; dvě uložení téhož úkolu se nesmí předběhnout
  const failed = new Map(); // id → { err, code } posledního neúspěchu
  let timer = 0;

  // Odmítnutí (moc dlouhý kód, odhlášený žák) opakování nespraví. Výpadek a přetížení ano.
  const permanent = ({ err }) => err.status >= 400 && err.status < 500 && err.status !== 408 && err.status !== 429;
  const rejected = (id) => {
    const f = failed.get(id);
    return !!f && permanent(f) && f.code === unsaved.get(id);
  };
  function report() {
    const list = [...failed];
    const [id, f] = list.find(([, f]) => permanent(f)) ?? list[0] ?? [];
    onError(id, f?.err, !!f && permanent(f));
  }

  // Pošle nejnovější kód. Vrací true, když se mezitím změnil a je potřeba ho poslat znovu.
  async function attempt(id, keepalive = false) {
    const code = unsaved.get(id);
    let err = null;
    try {
      await send(id, code, keepalive);
    } catch (e) {
      err = e;
    }
    const same = unsaved.get(id) === code;
    if (!err) {
      failed.delete(id);
      if (same) unsaved.delete(id);
    } else if (same) failed.set(id, { err, code });
    report();
    return !same && unsaved.has(id);
  }

  async function save(id) {
    while (await attempt(id));
    sending.delete(id);
    if (unsaved.has(id) && !rejected(id)) timer ||= setTimeout(flush, RETRY);
  }

  // Uloží všechno hned; Promise skončí, až doběhnou všechny požadavky.
  function flush() {
    clearTimeout(timer);
    timer = 0;
    for (const id of unsaved.keys()) if (!sending.has(id) && !rejected(id)) sending.set(id, save(id));
    return Promise.all(sending.values());
  }

  return {
    flush,
    set(id, code) {
      unsaved.delete(id); // naposledy upravený úkol patří na konec, viz leave()
      unsaved.set(id, code);
      clearTimeout(timer);
      timer = setTimeout(flush, DELAY);
    },
    pending: () => Object.fromEntries(unsaved),
    // Po novém přihlášení zkusit i to, co server předtím odmítl.
    retry() {
      failed.clear();
      report();
      return flush();
    },
    clear() {
      clearTimeout(timer);
      timer = 0;
      unsaved.clear();
      failed.clear();
    },
    // Stránka se zavírá: poslat všechno od naposledy upraveného. Co se nevejde do limitu, jde bez keepalive.
    leave() {
      let room = KEEPALIVE_MAX;
      for (const [id, code] of [...unsaved].reverse()) {
        const size = new Blob([JSON.stringify({ task: id, code })]).size,
          fits = size <= room;
        if (fits) room -= size;
        attempt(id, fits);
      }
    },
  };
}
