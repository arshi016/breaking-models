// A stand-in for Google's servers: at most CAP runs at once, extra calls fail at once, each run takes overhead + model time.
import http from 'node:http';
export function start({ port, cap = 30, model = [2, 4], overhead = [0.4, 1.5] }) { let now = 0, peak = 0, refused = 0; const rnd = ([a, b]) => a + Math.random() * (b - a);
  const s = http.createServer((q, r) => { q.resume(); q.on('end', async () => { if (now >= cap) { refused++; r.writeHead(500); return r.end('There are too many scripts running simultaneously for this Google user account.'); }
    now++; peak = Math.max(peak, now); await new Promise((d) => setTimeout(d, 1000 * (rnd(overhead) + rnd(model)))); now--; r.writeHead(200, { 'Content-Type': 'application/json' }); r.end(JSON.stringify({ ok: true, result: { reply: 'stub' } })); }); });
  return new Promise((ok) => s.listen(port, '127.0.0.1', () => ok({ stop: () => s.close(), stats: () => ({ peak, refused }) }))); }
