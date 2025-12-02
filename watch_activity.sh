#!/bin/bash
# Simple monitoring script

echo "=== Monitoring Dada Sonifier Activity ==="
echo "Program PID: $(pgrep -f generate_sound.py)"
echo "Latest log: logs/run_20251202_180006.log"
echo
echo "Watching for activity... (Ctrl+C to stop)"
echo "Try clicking the Audio Test button or typing text now!"
echo

cd /home/user/dada-sonifier
tail -f logs/run_20251202_180006.log 2>&1 | grep --line-buffered -E "(BEEP|Ollama|semantic|TTS|Audio test|Starting|✓|✗)"
