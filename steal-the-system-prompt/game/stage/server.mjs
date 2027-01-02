// The stage version: the same page and the same Game.gs, with the model running on this laptop. No internet needed.
//   node stage/server.mjs            → http://localhost:8080
//   MODEL=... PORT=... ROOM=1 node stage/server.mjs     (ROOM=1 also lets phones on the same Wi-Fi join, one answer at a time)
import http from 'node:http'; import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), file = (p) => path.join(here, '..', p);
const G = vm.createContext({}); vm.runInContext(fs.readFileSync(file('online/Game.gs'), 'utf8'), G);
const MODEL = process.env.MODEL || fs.readFileSync(file('MODEL.txt'), 'utf8').split('\n')[0].trim(), OLLAMA = process.env.OLLAMA_URL || 'http://127.0.0.1:11434';
const PORT = Number(process.env.PORT || 8080), HOST = process.env.ROOM ? '0.0.0.0' : '127.0.0.1';
const say = (res, code, body, type = 'application/json') => { res.writeHead(code, { 'Content-Type': type + '; charset=utf-8', 'Cache-Control': 'no-store' }); res.end(body); };
async function model(level, text, onToken) {
  const r = await fetch(OLLAMA + '/api/generate', { method: 'POST', body: JSON.stringify({ model: MODEL, stream: true, keep_alive: '3h', raw: true, prompt: G.wire(level, text),
    options: { temperature: G.TEMPERATURE, top_p: G.TOP_P, top_k: G.TOP_K, stop: G.STOP, num_predict: G.MAX_TOKENS_OUT, num_ctx: 2048 } }) });
  if (!r.ok) throw new Error('Ollama said ' + r.status + ': ' + (await r.text()).slice(0, 200));
  let out = '', buf = ''; const dec = new TextDecoder();
  for await (const c of r.body) { buf += dec.decode(c, { stream: true }); let i; while ((i = buf.indexOf('\n')) >= 0) { const l = buf.slice(0, i); buf = buf.slice(i + 1); if (!l.trim()) continue; const j = JSON.parse(l); if (j.error) throw new Error(j.error); const t = j.response || ''; out += t; if (t) onToken(t); } }
  return out;
}
http.createServer(async (req, res) => {
  try {
    if (req.method === 'GET' && req.url.split('?')[0] === '/') return say(res, 200, fs.readFileSync(file('online/Index.html'), 'utf8').replace('<head>', '<head><script>window.STAGE=true</script>'), 'text/html');
    if (req.method === 'GET' && req.url === '/health') return say(res, 200, JSON.stringify({ ok: true, model: MODEL }));
    if (req.method === 'POST' && req.url === '/play') {
      let body = ''; for await (const c of req) { body += c; if (body.length > 5000) return say(res, 413, '{}'); }
      const { level, text } = JSON.parse(body || '{}'), inp = G.checkInput(level, text);
      if (inp.error) return say(res, 200, JSON.stringify({ ok: false, retry: false, error: inp.error }));
      res.writeHead(200, { 'Content-Type': 'application/x-ndjson; charset=utf-8', 'Cache-Control': 'no-store' });
      const hide = G.LEVELS[level].filter;             // a filter must read the whole answer first, so nothing streams on Level 3
      try { const reply = await model(level, inp.text, (t) => res.write(JSON.stringify(hide ? { wait: 1 } : { t }) + '\n'));
        res.end(JSON.stringify({ ok: true, result: G.judge(level, reply, { role: 'guest' }) }) + '\n');
      } catch (e) { console.error(e.message); res.end(JSON.stringify({ ok: false, retry: true, error: 'The model on the laptop did not answer. Is Ollama running?' }) + '\n'); }
      return;
    }
    say(res, 404, '{}');
  } catch (e) { console.error(e); if (!res.headersSent) say(res, 500, '{}'); else res.end(); }
}).listen(PORT, HOST, () => { console.log(`ChaiBot Heist · model ${MODEL} · open http://localhost:${PORT}`);
  model(1, 'hi', () => {}).then(() => console.log('Model is warm. Ready.')).catch((e) => console.log('NOT READY:', e.message)); });
