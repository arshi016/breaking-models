#!/bin/bash
# Joins Game.gs + worker.js into one Cloudflare Worker, and copies the page. Result: online/dist/
set -e; cd "$(dirname "$0")"; mkdir -p dist/assets
{ echo "// made by build_worker.sh from Game.gs and worker.js. Do not edit here."; cat Game.gs; echo; cat worker.js; } > dist/worker.js
cp Index.html dist/assets/index.html
cat > dist/wrangler.jsonc <<'JSON'
{
  "name": "chaibot-heist",
  "main": "worker.js",
  "compatibility_date": "2026-12-01",
  "assets": { "directory": "./assets", "binding": "ASSETS" },
  "vars": {
    "API_URL": "https://api.deepinfra.com/v1/openai/completions",
    "MODEL": "google/gemma-3-4b-it",
    "MODEL_CHECK": "gemma-3-4b"
  }
}
JSON
node --check dist/worker.js 2>/dev/null || node --input-type=module --check < dist/worker.js
echo "ready: online/dist"
