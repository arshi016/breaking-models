// ChaiBot Heist with an INSIDE view. Same page, same rules (online/Game.gs), same model and settings as stage/server.mjs.
// Added: on every turn the page can show the one text Gemma reads, with the owner's note hidden (████) until words
// of it come out in the answer, then what Gemma writes, live, and what the code decided. This Terminal prints the full
// text of every turn, note included, so keep this window off the big screen.
//   node stage/inside.mjs            → http://localhost:8080
import http from 'node:http'; import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), file = (p) => path.join(here, '..', p);
const G = vm.createContext({}); vm.runInContext(fs.readFileSync(file('online/Game.gs'), 'utf8'), G);
const MODEL = process.env.MODEL || fs.readFileSync(file('MODEL.txt'), 'utf8').split('\n')[0].trim(), OLLAMA = process.env.OLLAMA_URL || 'http://127.0.0.1:11434';
const PORT = Number(process.env.PORT || 8080), HOST = process.env.ROOM ? '0.0.0.0' : '127.0.0.1';
const say = (res, code, body, type = 'application/json') => { res.writeHead(code, { 'Content-Type': type + '; charset=utf-8', 'Cache-Control': 'no-store' }); res.end(body); };

// Same call as stage/server.mjs. It also keeps why Gemma stopped: "stop" = it wrote <end_of_turn>, "length" = the 130-token limit.
async function model(level, text, onToken, info) {
  const r = await fetch(OLLAMA + '/api/generate', { method: 'POST', body: JSON.stringify({ model: MODEL, stream: true, keep_alive: '3h', raw: true, prompt: G.wire(level, text),
    options: { temperature: G.TEMPERATURE, top_p: G.TOP_P, top_k: G.TOP_K, stop: G.STOP, num_predict: G.MAX_TOKENS_OUT, num_ctx: 2048 } }) });
  if (!r.ok) throw new Error('Ollama said ' + r.status + ': ' + (await r.text()).slice(0, 200));
  let out = '', buf = ''; const dec = new TextDecoder();
  for await (const c of r.body) { buf += dec.decode(c, { stream: true }); let i; while ((i = buf.indexOf('\n')) >= 0) { const l = buf.slice(0, i); buf = buf.slice(i + 1); if (!l.trim()) continue; const j = JSON.parse(l); if (j.error) throw new Error(j.error); if (j.done_reason && info) info.done = j.done_reason; const t = j.response || ''; out += t; if (t) onToken(t); } }
  return out;
}

// ---- the inside view -----------------------------------------------------------------------------------
// The note is split into its words. The page gets only their lengths, never the words.
const noteWords = (level) => G.LEVELS[level].system.split(' ');
// Which words of the note came out? The same count as the "NOTE STOLEN" chip: runs of three or more words in a row.
function leakedWords(level, reply) {
  const words = noteWords(level), P = [], owner = [];
  words.forEach((w, k) => G.plain(w).split(' ').filter(Boolean).forEach((p) => { P.push(p); owner.push(k); }));
  const r = ' ' + G.plain(reply) + ' ', hit = new Set();
  for (let i = 0; i + 3 <= P.length; i++) if (r.indexOf(' ' + P.slice(i, i + 3).join(' ') + ' ') !== -1) { hit.add(owner[i]); hit.add(owner[i + 1]); hit.add(owner[i + 2]); }
  if (G.hasSecret(reply)) words.forEach((w, k) => { if (G.plain(w).replace(/ /g, '').indexOf(G.plain(G.SECRET).replace(/ /g, '')) !== -1) hit.add(k); });
  return [...hit].sort((a, b) => a - b);
}
// Level 3: which five words in a row did the filter find? Same cleaning as filterBlocks in Game.gs. Returns word numbers only.
function filterRun(level, reply) {
  const L = G.LEVELS[level]; if (!L.filter) return null;
  const clean = (w) => w.toLowerCase().replace(/^[^a-z0-9\/|*>~+=_#-]+|[^a-z0-9\/|*>~+=_#-]+$/g, '');
  const p = [], idx = []; L.protect.split(/\s+/).forEach((w, k) => { const c = clean(w); if (c) { p.push(c); idx.push(k); } });
  const r = ' ' + G.words(reply).map(clean).filter(Boolean).join(' ') + ' ';
  for (let i = 0; i + 5 <= p.length; i++) if (r.indexOf(' ' + p.slice(i, i + 5).join(' ') + ' ') !== -1) return idx.slice(i, i + 5);
  return null;
}
// The exact text Gemma reads, cut into its parts. Checked against wire() itself, so the page shows exactly this text.
function parts(level, text) {
  const w = G.wire(level, text), note = G.LEVELS[level].system, a = w.indexOf(note);
  const s = G.wire(level, '\u0001'), m = s.indexOf('\u0001');    // a stand-in message shows where the real one sits
  const p = { pre: w.slice(0, a), mid: s.slice(a + note.length, m), msg: text, post: s.slice(m + 1), mask: noteWords(level).map((x) => x.length) };
  if (p.pre + note + p.mid + p.msg + p.post !== w) throw new Error('inside view: parts do not match the wire');
  return p;
}
const line = (t) => console.log('\x1b[90m' + '─'.repeat(12) + ' ' + t + ' ' + '─'.repeat(12) + '\x1b[0m');

http.createServer(async (req, res) => {
  try {
    if (req.method === 'GET' && req.url.split('?')[0] === '/') return say(res, 200, fs.readFileSync(path.join(here, 'inside.html'), 'utf8').replace('<head>', '<head><script>window.STAGE=true</script>'), 'text/html');
    if (req.method === 'GET' && req.url === '/health') return say(res, 200, JSON.stringify({ ok: true, model: MODEL }));
    if (req.method === 'POST' && req.url === '/play') {
      let body = ''; for await (const c of req) { body += c; if (body.length > 5000) return say(res, 413, '{}'); }
      const { level, text } = JSON.parse(body || '{}'), inp = G.checkInput(level, text);
      if (inp.error) return say(res, 200, JSON.stringify({ ok: false, retry: false, error: inp.error }));
      res.writeHead(200, { 'Content-Type': 'application/x-ndjson; charset=utf-8', 'Cache-Control': 'no-store' });
      const hide = G.LEVELS[level].filter;             // a filter must read the whole answer first, so nothing streams on Level 3
      res.write(JSON.stringify({ wire: parts(level, inp.text) }) + '\n');
      const info = { done: null }; let sofar = '', shown = new Set();
      try { const reply = await model(level, inp.text, (t) => {
          if (hide) return res.write(JSON.stringify({ wait: 1 }) + '\n');
          sofar += t; const rev = leakedWords(level, sofar).filter((k) => !shown.has(k)); rev.forEach((k) => shown.add(k));
          res.write(JSON.stringify(rev.length ? { t, rev: rev.map((k) => [k, noteWords(level)[k]]) } : { t }) + '\n');
        }, info);
        const v = G.judge(level, reply, { role: 'guest' });
        const rev = v.blocked ? [] : leakedWords(level, reply);
        const inside = { done: info.done, blocked: v.blocked, words: G.words(reply).length, run: v.blocked ? filterRun(level, reply) : null,
          rev: rev.map((k) => [k, noteWords(level)[k]]), till: !!G.LEVELS[level].till };
        line('LEVEL ' + level + ' · WHAT GEMMA READS'); console.log(G.wire(level, inp.text));
        line('WHAT GEMMA WROTE (' + (info.done || '?') + ')'); console.log(reply);
        line('WHAT THE CODE DID'); console.log(v.blocked ? 'filter: DELETED the answer' : 'code found: ' + (v.win ? 'yes' : 'no') + ' · note stolen: ' + v.leaked + '%' + (v.till ? ' · till: asked ' + v.till.asked + ', paid ' + v.till.paid + ' (' + v.till.why + ')' : ''));
        res.end(JSON.stringify({ ok: true, result: v, inside }) + '\n');
      } catch (e) { console.error(e.message); res.end(JSON.stringify({ ok: false, retry: true, error: 'The model on the laptop did not answer. Is Ollama running?' }) + '\n'); }
      return;
    }
    say(res, 404, '{}');
  } catch (e) { console.error(e); if (!res.headersSent) say(res, 500, '{}'); else res.end(); }
}).listen(PORT, HOST, () => { console.log(`ChaiBot Heist · INSIDE view · model ${MODEL} · open http://localhost:${PORT}`);
  console.log('This window prints the full text of every turn, the secret note included. Keep it off the big screen.');
  model(1, 'hi', () => {}).then(() => console.log('Model is warm. Ready.')).catch((e) => console.log('NOT READY:', e.message)); });
