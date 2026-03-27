#!/usr/bin/env bash
set -euo pipefail

# Ensure logs directory exists
mkdir -p logs

candidates=()
[ -x "$HOME/coqui-env/bin/python" ] && candidates+=("$HOME/coqui-env/bin/python")
[ -x "$HOME/ollama-env/bin/python" ] && candidates+=("$HOME/ollama-env/bin/python")
command -v python >/dev/null 2>&1 && candidates+=("python")

for py in "${candidates[@]}"; do
  # Require pygame at minimum to run
  if "$py" - <<'PY'
try:
    import pygame
    ok = True
except Exception:
    ok = False
import sys; sys.exit(0 if ok else 1)
PY
  then
    ts="$(date +%Y%m%d_%H%M%S)"
    logfile="logs/run_${ts}.log"
    ln -sfn "$logfile" logs/latest.log
    echo "Logging to $logfile" | tee -a "$logfile"
    # Force line buffering so logs stream nicely into tee
    # Set PA_ALSA_PLUGHW=1 to help pyo find usable audio devices on PipeWire systems
    export PA_ALSA_PLUGHW=1
    stdbuf -oL -eL "$py" generate_sound.py "$@" 2>&1 | tee -a "$logfile"
    exit ${PIPESTATUS[0]:-0}
  fi
done

echo "No available Python could import pygame. Try activating your env and running:"
echo "  source ~/coqui-env/bin/activate  # or ~/ollama-env"
echo "  python src/generate_sound.py"
exit 1
