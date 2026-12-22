export const API =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? "http://localhost:8000" : "");
export async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await response.json();
  if (!response.ok)
    throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}
export const getHealth = () =>
  request("/api/health", { signal: AbortSignal.timeout(5000) });
export const getModels = () =>
  request("/api/models", { signal: AbortSignal.timeout(13000) });
export const getConversations = () => request("/api/conversations");
export const getConversation = (id) => request(`/api/conversations/${id}`);
export const getPlugins = () => request("/api/plugins");
export const togglePlugin = (id, enabled) =>
  request(`/api/plugins/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ enabled }),
  });
export const runPlugin = (id, payload) =>
  request(`/api/plugins/${id}/run`, {
    method: "POST",
    body: JSON.stringify({ payload }),
  });
export async function stream(payload, signal, onEvent) {
  const response = await fetch(API + "/api/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
  return readStream(response, onEvent);
}
export async function installVision(signal, onEvent) {
  const response = await fetch(API + "/api/vision/install", {
    method: "POST",
    headers: { "X-Nexus-Install": "gemma3:4b" },
    signal,
  });
  return readStream(response, onEvent);
}
async function readStream(response, onEvent) {
  if (!response.ok) {
    const err = await response.json();
    throw Error(
      typeof err.detail === "string"
        ? err.detail
        : "Check question length, attachment and model.",
    );
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) throw Error("Connection closed early. Please retry.");
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      const item = JSON.parse(line);
      if (item.error) throw Error(item.error);
      if (item.cid || item.installed) return item;
      onEvent(item);
    }
  }
}
