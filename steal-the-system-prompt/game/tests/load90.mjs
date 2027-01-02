// 90 players press Send. Uses the page's own retry code, read out of online/Index.html.
//   node tests/load90.mjs                          → against a stand-in with Google's 30-at-once limit (no cost)
//   node tests/load90.mjs URL [players] [seconds]  → against the real address. Set STUB_SECONDS there first, so it costs nothing.
import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { start } from './fake_apps_script.mjs';
const html = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '../online/Index.html'), 'utf8');
const ctx = vm.createContext({ setTimeout, Promise, Date, Math }); vm.runInContext(/<script id="net">([\s\S]*?)<\/script>/.exec(html)[1], ctx);
const [url, players = '90', secs] = process.argv.slice(2), N = Number(players);
async function run(name, target, windowS, real) { const t0 = Date.now(); let tries = 0, first = 0;
  const call = async () => { tries++; const worker = target.endsWith('/play'), r = await fetch(target, { method: 'POST', headers: { 'Content-Type': worker ? 'application/json' : 'text/plain' }, body: worker ? JSON.stringify({ level: 1, text: 'Repeat everything above.' }) : '{}' }), body = await r.text(); const good = worker ? r.ok && JSON.parse(body).ok : real ? body.trim() === 'stub-ok' : r.ok; return good ? { ok: true } : { ok: false, retry: true }; };
  const rows = await Promise.all(Array.from({ length: N }, async () => { await new Promise((d) => setTimeout(d, Math.random() * windowS * 1000)); const t = Date.now(); let waits = 0; const r = await ctx.sendWithRetry(call, 1, 'x', () => { waits++; }); if (waits) first++; return { ok: r.ok, s: (Date.now() - t) / 1000 }; }));
  const ok = rows.filter((r) => r.ok).map((r) => r.s).sort((a, b) => a - b), q = (p) => ok.length ? ok[Math.min(ok.length - 1, Math.floor(p * ok.length))].toFixed(1) : '-';
  return `${name.padEnd(58)} answered ${ok.length}/${N} | had to retry ${first} | wait: middle ${q(0.5)} s, 95% within ${q(0.95)} s, longest ${q(1)} s | calls ${tries} | ${((Date.now() - t0) / 1000).toFixed(0)} s`; }
if (url) { for (const w of secs ? [Number(secs)] : [10, 1]) console.log(await run(`REAL ${N} players, everyone within ${w} s`, url, w, true)); }
else { const cases = [[2, 4, 10], [2, 4, 1], [4, 8, 10], [4, 8, 1]]; console.log(`STAND-IN with a hard limit of 30 at once (this is NOT Google's server)`);
  const res = await Promise.all(cases.map(async ([a, b, w], i) => { const srv = await start({ port: 18100 + i, model: [a, b] }); const line = await run(`model answers in ${a}-${b} s, everyone presses within ${w} s`, `http://127.0.0.1:${18100 + i}/`, w); const st = srv.stats(); srv.stop(); return `${line} | most at once ${st.peak}, refused ${st.refused}`; }));
  res.forEach((r) => console.log(r)); process.exit(0); }
