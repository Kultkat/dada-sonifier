#!/bin/bash
# Safe restart script - always kills old instances first

echo "🔴 Stopping any running instances..."
pkill -9 -f "generate_sound.py" 2>/dev/null
sleep 1

echo "🟢 Starting Dada Sonifier..."
./run.sh
