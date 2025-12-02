#!/bin/bash
# Quick restart script for Dada Sonifier after reboot

echo "╔════════════════════════════════════════════════════╗"
echo "║     DADA SONIFIER - POST-REBOOT STARTUP            ║"
echo "╔════════════════════════════════════════════════════╗"
echo

# Check if Ollama is running
if pgrep -f "ollama serve" > /dev/null; then
    echo "✓ Ollama service is running"
else
    echo "⚠ Starting Ollama service..."
    ollama serve > /dev/null 2>&1 &
    sleep 2
    if pgrep -f "ollama serve" > /dev/null; then
        echo "✓ Ollama started"
    else
        echo "✗ Ollama failed to start - may need manual start"
    fi
fi

echo
echo "Testing system audio..."
if speaker-test -t sine -f 440 -c 2 -l 1 > /dev/null 2>&1; then
    echo "✓ System audio test passed!"
else
    echo "⚠ System audio may still have issues"
fi

echo
echo "Starting Dada Sonifier..."
cd /home/user/dada-sonifier
./run.sh &

sleep 3
echo
echo "✓ Dada Sonifier should be starting..."
echo "  - Pygame window should appear"
echo "  - Click 'Audio Test' button to test sound"
echo "  - Type text and press Enter to test Ollama"
echo
echo "To monitor activity: ./watch_activity.sh"
echo "To stop: pkill -f generate_sound.py"
echo
