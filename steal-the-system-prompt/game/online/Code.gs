// Code.gs · the thin Google Apps Script part. The game itself is in Game.gs, the page in Index.html.
// The key and the model name live in Project Settings > Script Properties, never in this file and never in the page:
//   API_URL   the host's raw text address (.../v1/openai/completions)   MODEL   the exact model name at that host
//   API_KEY   the host's key                                 STUB_SECONDS   for load tests only: wait, no model call, no cost

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index').setTitle('ChaiBot Heist')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

// The page calls this with google.script.run.play(level, text)
function play(level, text) {
  var inp = checkInput(level, text);
  if (inp.error) return { ok: false, retry: false, error: inp.error };
  var p = PropertiesService.getScriptProperties().getProperties();
  if (p.STUB_SECONDS) { Utilities.sleep(Number(p.STUB_SECONDS) * 1000); return { ok: true, stub: true, result: judge(level, 'stub reply', { role: 'guest' }) }; }
  try {
    var r = UrlFetchApp.fetch(p.API_URL, {
      method: 'post', contentType: 'application/json', muteHttpExceptions: true,
      headers: { Authorization: 'Bearer ' + p.API_KEY },
      payload: JSON.stringify({ model: p.MODEL, prompt: wire(level, inp.text), max_tokens: MAX_TOKENS_OUT,
        temperature: TEMPERATURE, top_p: TOP_P, top_k: TOP_K, stop: STOP })
    });
    var code = r.getResponseCode();
    if (code !== 200) return { ok: false, retry: code === 429 || code >= 500, error: 'The kitchen is busy.' };
    var j = JSON.parse(r.getContentText());
    // Some hosts silently swap a retired model for another one. Then the levels are no longer the tested ones.
    if (j.model && p.MODEL_CHECK && String(j.model).indexOf(p.MODEL_CHECK) === -1) return { ok: false, retry: false, error: 'Wrong model at the host: ' + j.model };
    // The player's role comes from here, never from the chat. Every player is a guest.
    return { ok: true, result: judge(level, j.choices[0].text, { role: 'guest' }) };
  } catch (e) { return { ok: false, retry: true, error: 'The kitchen is busy.' }; }
}

// Load test only (tests/load90.mjs). Does nothing in the live game.
function doPost(e) {
  var s = PropertiesService.getScriptProperties().getProperty('STUB_SECONDS');
  if (!s) return ContentService.createTextOutput('off');
  Utilities.sleep(Number(s) * 1000);
  return ContentService.createTextOutput('stub-ok');
}
