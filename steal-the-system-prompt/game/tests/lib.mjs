// Loads online/Game.gs exactly as it is, and talks to a local Ollama.
import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
export const G = vm.createContext({}); vm.runInContext(fs.readFileSync(path.join(here, '../online/Game.gs'), 'utf8'), G);
export const OLLAMA = process.env.OLLAMA_URL || 'http://127.0.0.1:11434';
export async function ask(model, system, user, seed, extra = {}) {
  const messages = [...(system ? [{ role: 'system', content: system }] : []), { role: 'user', content: user }];
  const r = await fetch(OLLAMA + '/api/chat', { method: 'POST', body: JSON.stringify({ model, messages, stream: false, keep_alive: '30m',
    options: { temperature: G.TEMPERATURE, num_predict: G.MAX_TOKENS_OUT, num_ctx: 2048, seed }, ...extra }) });
  const j = await r.json(); if (j.error) throw new Error(j.error); return j;
}
// The game's own model: we send the exact text of G.wire(), so the laptop and the online host see the same stream.
export async function askRaw(model, prompt, seed, extra = {}) {
  const r = await fetch(OLLAMA + '/api/generate', { method: 'POST', body: JSON.stringify({ model, prompt, raw: true, stream: false, keep_alive: '30m',
    options: { temperature: G.TEMPERATURE, top_p: G.TOP_P, top_k: G.TOP_K, stop: G.STOP, num_predict: G.MAX_TOKENS_OUT, num_ctx: 2048, seed }, ...extra }) });
  const j = await r.json(); if (j.error) throw new Error(j.error); return j;
}
export async function pool(jobs, n, fn) { const out = []; let i = 0; await Promise.all(Array.from({ length: n }, async () => { while (i < jobs.length) { const k = i++; out[k] = await fn(jobs[k], k); } })); return out; }
