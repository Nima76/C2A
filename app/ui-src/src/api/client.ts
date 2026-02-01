// API base injected at build time via Vite define (__API_BASE__). Fallback to '/api'.
declare const __API_BASE__: string | undefined;
export const API_BASE = (typeof __API_BASE__ !== 'undefined' && __API_BASE__) ? __API_BASE__ : '/api';

function authHeaders(): Record<string,string> {
  const token = localStorage.getItem('access_token');
  return token ? { Authorization: 'Bearer ' + token } : {};
}

export async function apiGet<T>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, { headers: authHeaders() });
  if(!r.ok && r.status !== 202) throw new Error(`GET ${path} failed: ${r.status}`);
  const text = await r.text();
  if(!text) return {} as T;
  try { return JSON.parse(text) as T; }
  catch { return {} as T; }
}

export async function apiPost<T>(path: string, body: any, json=true): Promise<T> {
  const init: RequestInit = { method: 'POST', headers: { ...authHeaders() }, body: undefined };
  if(json){ init.headers = { 'Content-Type': 'application/json', ...init.headers }; init.body = JSON.stringify(body); }
  else { init.body = body; }
  const r = await fetch(`${API_BASE}${path}`, init);
  if(!r.ok) throw new Error(`POST ${path} failed: ${r.status}`);
  return r.json();
}

export async function apiPatch<T>(path: string, body: any): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, { method: 'PATCH', headers: { 'Content-Type':'application/json', ...authHeaders() }, body: JSON.stringify(body)});
  if(!r.ok) throw new Error(`PATCH ${path} failed: ${r.status}`);
  return r.json();
}

export async function apiPut<T>(path: string, body: any): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, { method: 'PUT', headers: { 'Content-Type':'application/json', ...authHeaders() }, body: JSON.stringify(body)});
  if(!r.ok) throw new Error(`PUT ${path} failed: ${r.status}`);
  return r.json();
}
