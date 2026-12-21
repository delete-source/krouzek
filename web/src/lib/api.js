// POST s JSON tělem. Chybu ze serveru vrací jako Error s českou hláškou.
export async function api(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  let payload = {};
  try {
    payload = await r.json();
  } catch {}
  if (!r.ok) throw new Error(payload.error || "Něco se pokazilo.");
  return payload;
}

// GET bez cache. Při chybě vyhodí výjimku.
export async function getJson(url) {
  const r = await fetch(url, { cache: "no-store" });
  const v = await r.json();
  if (!r.ok) throw new Error(v.error || r.status);
  return v;
}
