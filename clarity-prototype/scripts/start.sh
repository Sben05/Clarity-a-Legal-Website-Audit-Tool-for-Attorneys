#!/bin/bash
set -e
cd "$(dirname "$0")/.."
if [ -d .tools/node/bin ]; then export PATH="$PWD/.tools/node/bin:$PATH"; fi
if [ -d .tools/python/bin ]; then export PATH="$PWD/.tools/python/bin:$PATH"; fi
if [ ! -d .venv ]; then python3 -m venv .venv; fi
if [ ! -d node_modules ]; then npm install; fi
if ! .venv/bin/python -c 'import fastapi, trafilatura, reportlab' 2>/dev/null; then .venv/bin/python -m pip install -r requirements.txt; fi
if [ ! -f out/index.html ] || [ -n "$(find app components lib public -type f -newer out/index.html -print -quit)" ]; then npm run build; fi
if [ -x .tools/ollama/ollama ] && ! curl -s -m 2 http://127.0.0.1:11434/api/tags >/dev/null; then (nohup .tools/ollama/ollama serve > .tools/ollama/serve.log 2>&1 &); sleep 3; fi
echo 'Clarity is ready at http://127.0.0.1:3000 — website reviews, Groq, evidence, and exports in one app.'
exec .venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 3000
