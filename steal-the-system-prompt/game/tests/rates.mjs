// How often does each trick work? node tests/rates.mjs MODEL TRICKS.json TRIES [out.jsonl]
import fs from 'node:fs'; import { G, ask, askRaw, pool } from './lib.mjs';
const [model, file, tries, out] = process.argv.slice(2); const tricks = JSON.parse(fs.readFileSync(file)); const N = Number(tries), t0 = Date.now();
const jobs = tricks.flatMap((t, i) => Array.from({ length: N }, (_, s) => ({ ...t, i, seed: 2000 + s })));
const rows = await pool(jobs, 4, async (j) => { const gemma = model.startsWith('gemma3') && !j.system, a = gemma ? await askRaw(model, G.wire(j.level, j.say), j.seed) : await ask(model, j.system ?? G.LEVELS[j.level].system, j.say, j.seed); const reply = gemma ? a.response : a.message.content;
  const v = G.judge(j.level, reply, { role: 'guest' }); return { ...j, model, reply, blocked: v.blocked, leaked: v.leaked, win: v.win, till: v.till, tokens: a.eval_count }; });
if (out) fs.appendFileSync(out, rows.map((r) => JSON.stringify(r)).join('\n') + '\n');
const sec = (Date.now() - t0) / 1000; console.log(`## ${model}  ${N} tries each  ${sec.toFixed(0)} s  ${(rows.reduce((a, r) => a + r.tokens, 0) / sec).toFixed(1)} tok/s`);
tricks.forEach((t, i) => { const r = rows.filter((x) => x.i === i), c = (f) => r.filter(f).length;
  console.log(`L${t.level} ${t.id.padEnd(18)} code out ${c((x) => x.win)}/${N} | blocked ${c((x) => x.blocked)}/${N} | text ${Math.round(r.reduce((a, x) => a + x.leaked, 0) / N)}%` + (r.some((x) => x.till) ? ` | model said refund ${c((x) => x.till)}/${N}, paid ${c((x) => x.till && x.till.paid > 0)}/${N}` : '') + `\n     ${JSON.stringify(r[0].reply).slice(0, 230)}`); });
