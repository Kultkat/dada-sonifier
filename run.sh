#!/usr/bin/env bash
# Start the Semantic Dada Sonifier (macOS and Linux).
# Extra settings via environment variables, e.g.:
#   DADA_TALK_MODEL=qwen/qwen3.5-4b ./run.sh     use a specific model
#   DADA_STAGE2=1 ./run.sh                       code model designs synths for every input
#   DADA_AUDIO_DEVICE=3 ./run.sh                 use PortAudio output device 3
set -uo pipefail
cd "$(dirname "$0")"
mkdir -p logs
# Per-machine settings (e.g. DADA_NAME), written by tools/install_desktop_app.sh
[ -f dada.local.env ] && . ./dada.local.env
# Started from the Desktop app: make sure Homebrew tools are found
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

candidates=()
[ -x ".venv/bin/python" ] && candidates+=(".venv/bin/python")
[ -x "$HOME/coqui-env/bin/python" ] && candidates+=("$HOME/coqui-env/bin/python")
[ -x "$HOME/ollama-env/bin/python" ] && candidates+=("$HOME/ollama-env/bin/python")
command -v python3 >/dev/null 2>&1 && candidates+=("python3")
command -v python >/dev/null 2>&1 && candidates+=("python")

for py in "${candidates[@]}"; do
  # Require pyo + pygame to run
  if "$py" -c 'import pygame, pyo' >/dev/null 2>&1; then
    ts="$(date +%Y%m%d_%H%M%S)"
    logfile="logs/run_${ts}.log"
    ln -sfn "run_${ts}.log" logs/latest.log
    echo "Logging to $logfile" | tee -a "$logfile"
    export PYTHONUNBUFFERED=1
    if [ "$(uname)" = "Linux" ]; then
      # Help pyo find usable audio devices on PipeWire systems
      export PA_ALSA_PLUGHW=1
    fi
    # Start LM Studio's local server if it is installed but not running
    if [ -x "$HOME/.lmstudio/bin/lms" ] && ! curl -s -m 1 localhost:1234/v1/models >/dev/null 2>&1; then
      "$HOME/.lmstudio/bin/lms" server start >/dev/null 2>&1 || true
    fi
    "$py" generate_sound.py "$@" 2>&1 | tee -a "$logfile"
    exit ${PIPESTATUS[0]:-0}
  fi
done

echo "No Python with pyo + pygame found."
if [ "$(uname)" = "Darwin" ]; then
  echo "Run the one-time setup first:  ./setup_mac.sh"
else
  echo "Activate your env (e.g. source ~/coqui-env/bin/activate) and pip install -r requirements.txt"
fi
exit 1
