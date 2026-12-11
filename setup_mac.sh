#!/usr/bin/env bash
# One-time setup of the Semantic Dada Sonifier on a Mac (Apple Silicon).
#   ./setup_mac.sh        then        ./run.sh
set -uo pipefail
cd "$(dirname "$0")"

echo "== Semantic Dada Sonifier: Mac setup =="

# 1) Pick a Python that has ready-made pyo + pygame packages (3.13 > 3.12 > 3.11 > 3.10 > Apple's 3.9)
PY=""
for v in 3.13 3.12 3.11 3.10; do
  for p in "/opt/homebrew/bin/python$v" "/usr/local/bin/python$v" \
           "/Library/Frameworks/Python.framework/Versions/$v/bin/python$v"; do
    if [ -x "$p" ]; then PY="$p"; break 2; fi
  done
done
if [ -z "$PY" ]; then
  if /usr/bin/python3 -c 'import sys' >/dev/null 2>&1; then
    PY=/usr/bin/python3
  else
    echo "No Python found. Install the Xcode command line tools (a dialog will open):"
    xcode-select --install
    exit 1
  fi
fi
echo "Using Python: $PY ($("$PY" --version 2>&1))"

# 2) Virtual environment + packages
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv || { echo "Could not create .venv"; exit 1; }
fi
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements-mac.txt || { echo "Package install failed"; exit 1; }

# 3) Quick checks (no sound yet)
.venv/bin/python - <<'PY'
import pyo, pygame
print(f"pyo {pyo.PYO_VERSION}, pygame {pygame.version.ver}: OK")
PY
VOICES=$(say -v '?' | grep -c ' en_')
echo "macOS voices (English): $VOICES"

# 4) Language model (optional - the sonifier also runs without one)
LMS="$HOME/.lmstudio/bin/lms"
if [ -x "$LMS" ]; then
  "$LMS" server start >/dev/null 2>&1 && echo "LM Studio server: running on port 1234"
fi
.venv/bin/python - <<'PY'
import llm_backend
print("Language model:", llm_backend.describe())
PY

echo
echo "Done. Start the sonifier with:  ./run.sh"
echo "(The first time, macOS may ask for permission to use audio - click Allow.)"
