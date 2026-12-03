#!/bin/bash
# Double-click to run the Treasure Valley + Snake River model in your browser.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/share/fnm/aliases/default/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1; then
  if [ ! -d node_modules ]; then
    echo "First run: installing build tools (about a minute)..."
    npm install || { echo "Install failed. Falling back to the ready-built copy."; NO_NODE=1; }
  fi
  if [ -z "$NO_NODE" ]; then
    echo "Starting the live model at http://localhost:5173  (close this window to stop)"
    (sleep 3; open "http://localhost:5173/") &
    exec npm run dev
  fi
fi
if command -v python3 >/dev/null 2>&1 && [ -d dist ]; then
  echo "Node.js not available. Serving the ready-built copy at http://localhost:8765"
  echo "(Settings and river data are in dist/config and dist/data. Close this window to stop.)"
  (sleep 2; open "http://localhost:8765/") &
  cd dist && exec python3 -m http.server 8765 --bind 127.0.0.1
fi
echo "Neither Node.js nor python3 was found. Install Node.js 22 from https://nodejs.org and run this again."
read -r -p "Press Return to close."
