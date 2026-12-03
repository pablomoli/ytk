export const HUB = "http://localhost:6969";

async function post(fetchImpl, path, body) {
  const res = await fetchImpl(`${HUB}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    // Body may be empty or not JSON; status alone decides.
  }
  if (!res.ok) {
    // FastAPI validation errors (422) put a list in detail, not a string.
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : `HTTP ${res.status}`);
  }
  return data;
}

/**
 * Queue the URLs in the hub, then start their ingest tagged with the basket name.
 * Never throws; the caller keeps the basket unless ok is true.
 * @param {string[]} urls
 * @param {string} tag
 * @param {typeof fetch} [fetchImpl]
 * @returns {Promise<{ok: true, sentUrls: string[], started: number} | {ok: false, error: string}>}
 */
export async function sendToHub(urls, tag, fetchImpl = fetch) {
  try {
    await post(fetchImpl, "/api/queue/add", { urls });
    const out = await post(fetchImpl, "/api/ingest", { urls, tags: [tag], thought: "" });
    return { ok: true, sentUrls: urls, started: out?.started ?? 0 };
  } catch (e) {
    return { ok: false, error: e?.message || String(e) };
  }
}
