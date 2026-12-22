// POST s JSON tělem. Chybu ze serveru vrací jako Error s českou hláškou a HTTP kódem ve status.
export async function api(path, body, init) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
    ...init,
  });
  let payload = {};
  try {
    payload = await r.json();
  } catch {}
  if (!r.ok) throw Object.assign(new Error(payload.error || "Něco se pokazilo."), { status: r.status });
  return payload;
}

// GET bez cache. Při chybě vyhodí výjimku.
export async function getJson(url) {
  const r = await fetch(url, { cache: "no-store" });
  const v = await r.json();
  if (!r.ok) throw new Error(v.error || r.status);
  return v;
}
