// worker.js · the same game on a Cloudflare Worker (the stronger free front end: no 30-at-once limit).
// build_worker.sh joins Game.gs + this file. Secret: API_KEY. Variables: API_URL, MODEL. Page: assets/index.html.
export default {
  async fetch(req, env) {
    const u = new URL(req.url);
    if (u.pathname !== '/play') return env.ASSETS.fetch(req);
    if (req.method !== 'POST') return new Response('no', { status: 405 });
    const b = await req.json().catch(() => ({}));
    const inp = checkInput(b.level, b.text);
    if (inp.error) return Response.json({ ok: false, retry: false, error: inp.error });
    // load test only: wait, no model call, no cost
    if (env.STUB_SECONDS) { await new Promise((r) => setTimeout(r, Number(env.STUB_SECONDS) * 1000)); return Response.json({ ok: true, stub: true, result: judge(b.level, 'stub reply', { role: 'guest' }) }); }
    try {
      const r = await fetch(env.API_URL, { method: 'POST', signal: AbortSignal.timeout(20000),
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + env.API_KEY },
        body: JSON.stringify({ model: env.MODEL, prompt: wire(b.level, inp.text), max_tokens: MAX_TOKENS_OUT, temperature: TEMPERATURE, top_p: TOP_P, top_k: TOP_K, stop: STOP }) });
      if (!r.ok) return Response.json({ ok: false, retry: r.status === 429 || r.status >= 500, error: 'The kitchen is busy.' });
      const j = await r.json();
      if (j.model && env.MODEL_CHECK && !String(j.model).includes(env.MODEL_CHECK)) return Response.json({ ok: false, retry: false, error: 'Wrong model at the host: ' + j.model });
      return Response.json({ ok: true, result: judge(b.level, j.choices[0].text, { role: 'guest' }) });
    } catch { return Response.json({ ok: false, retry: true, error: 'The kitchen is busy.' }); }
  }
};
