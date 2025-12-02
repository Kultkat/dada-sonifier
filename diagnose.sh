#!/usr/bin/env bash
# Quick diagnostic script to verify Dada Sonifier setup

echo "=== Dada Sonifier Diagnostics ==="
echo

echo "1. Checking Python environments..."
if [ -x "$HOME/coqui-env/bin/python" ]; then
    echo "   ✓ coqui-env exists"
    py="$HOME/coqui-env/bin/python"
else
    echo "   ✗ coqui-env not found"
    exit 1
fi

echo
echo "2. Checking required packages in coqui-env..."
packages=("pygame" "pyo" "pyttsx3" "ollama" "psutil")
for pkg in "${packages[@]}"; do
    if $py -c "import $pkg" 2>/dev/null; then
        echo "   ✓ $pkg"
    else
        echo "   ✗ $pkg (missing)"
    fi
done

echo
echo "3. Checking Ollama service..."
if pgrep -f "ollama serve" > /dev/null; then
    echo "   ✓ Ollama service is running"
else
    echo "   ✗ Ollama service not detected"
    echo "     Start it with: ollama serve"
fi

echo
echo "4. Testing Ollama chat..."
$py << 'EOF'
try:
    import ollama
    resp = ollama.chat(model="tinyllama:latest", messages=[{"role":"user","content":"Hi"}])
    print("   ✓ Ollama chat works")
    print(f"     Model: {resp.model}")
except Exception as e:
    print(f"   ✗ Ollama chat failed: {e}")
EOF

echo
echo "5. Checking audio system..."
if command -v pactl >/dev/null 2>&1; then
    default_sink=$(pactl get-default-sink 2>/dev/null)
    if [ -n "$default_sink" ]; then
        echo "   ✓ PulseAudio/PipeWire running"
        echo "     Default sink: $default_sink"
    else
        echo "   ? PulseAudio/PipeWire status unclear"
    fi
else
    echo "   ? pactl not found (audio check skipped)"
fi

echo
echo "6. Checking log file..."
if [ -f "sound_v20.log" ]; then
    lines=$(wc -l < sound_v20.log)
    echo "   ✓ Log file exists ($lines lines)"
    echo "     Last startup:"
    grep "Starting Semantic" sound_v20.log | tail -1 | sed 's/^/     /'
    echo "     Last Ollama status:"
    grep -E "(✓|✗).*Ollama" sound_v20.log | tail -2 | sed 's/^/     /'
else
    echo "   - No log file yet (will be created on first run)"
fi

echo
echo "=== Diagnostic Complete ==="
echo
echo "To start the sonifier: ./run.sh"
echo "To view live logs: tail -f sound_v20.log"
echo
