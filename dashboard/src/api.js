function buildUrl(path, { projectId, query } = {}) {
  const url = new URL(path, window.location.origin);
  if (projectId) url.searchParams.set("project", projectId);
  if (query && typeof query === "object") {
    for (const [k, v] of Object.entries(query)) {
      if (v === undefined || v === null) continue;
      url.searchParams.set(k, String(v));
    }
  }
  return url.toString();
}

export async function apiGetJson(path, { projectId, query } = {}) {
  const resp = await fetch(buildUrl(path, { projectId, query }));
  const text = await resp.text();
  const data = text ? JSON.parse(text) : null;
  if (!resp.ok) throw new Error(data?.error || `HTTP ${resp.status}`);
  return data;
}

export async function apiGetText(path, { projectId, query } = {}) {
  const resp = await fetch(buildUrl(path, { projectId, query }));
  const text = await resp.text();
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return text;
}

export async function apiPostJson(path, body, { projectId, query } = {}) {
  const resp = await fetch(buildUrl(path, { projectId, query }), {
    method: "POST",
    headers: { "content-type": "application/json; charset=utf-8" },
    body: JSON.stringify(body ?? {})
  });
  const text = await resp.text();
  const data = text ? JSON.parse(text) : null;
  if (!resp.ok) throw new Error(data?.error || `HTTP ${resp.status}`);
  return data;
}

