const API = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '');
async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, { ...options, headers: { 'Content-Type': 'application/json', ...(options.headers || {}) } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}
export const getHealth = () => request('/api/health');
export const getModels = () => request('/api/models');
export const getConversations = () => request('/api/conversations');
export const getConversation = id => request(`/api/conversations/${id}`);
export const getPlugins = () => request('/api/plugins');
export const togglePlugin = (id, enabled) => request(`/api/plugins/${id}`, {method:'PATCH', body:JSON.stringify({enabled})});
export const runPlugin = (id, payload) => request(`/api/plugins/${id}/run`, {method:'POST', body:JSON.stringify({payload})});
export const sendChat = (messages, conversationId, model) => request('/api/chat', {method:'POST', body:JSON.stringify({messages, conversation_id:conversationId, model})});
