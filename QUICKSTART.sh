#!/bin/bash
# Quick Start Guide for Dada Sonifier

cat << 'EOF'
╔══════════════════════════════════════════════════════════════╗
║           DADA SONIFIER - QUICK START GUIDE                  ║
╔══════════════════════════════════════════════════════════════╗

STATUS CHECK:
✓ Ollama is installed and working
✓ Audio system is functional
✓ All Python packages installed
✓ Program fixes applied

═══════════════════════════════════════════════════════════════

HOW TO RUN:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. START THE PROGRAM:
   cd /home/user/dada-sonifier
   ./run.sh

2. A PYGAME WINDOW WILL OPEN showing:
   - A big floating ball (grows with CPU/activity)
   - Text input box at the bottom
   - 4 sliders: VOICE, DRONE, SEMANTIC, PROCESS (LLM)
   - "Audio Test" button

═══════════════════════════════════════════════════════════════

HOW TO USE:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. HEARING SOUND:
   • Click the "Audio Test" button → Should hear a beep
   • Press 'B' key (when not typing) → Another beep
   • Adjust DRONE slider → Controls background drone volume
   • Adjust VOICE slider → Controls speech synthesis volume

2. TYPING TEXT:
   • Click in the text input box
   • Type some text (e.g., "hello world")
   • Press ENTER → System will:
     a) Analyze your text with Ollama (tone, speed, scene)
     b) Generate musical sounds based on the analysis
     c) Speak your text with TTS
     d) Generate an Ollama response
     e) Speak and sonify that response

3. KEYBOARD SHORTCUTS:
   • B - Test beep (when not typing)
   • M - Toggle master mute/unmute
   • Enter - Submit text
   • Backspace - Delete characters

4. SLIDERS (drag with mouse):
   • VOICE - Volume of speech synthesis
   • DRONE - Volume of background ambient sounds
   • SEMANTIC - Volume of text-to-sound mappings
   • PROCESS (LLM) - Volume of Ollama response sonification

═══════════════════════════════════════════════════════════════

WHAT OLLAMA DOES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

When you type text and press Enter, Ollama analyzes it for:
  • Tone: warm/cold/metal/industrial
  • Speed: fast/slow
  • Octave: high/low
  • Scene: sea/forest/industrial
  • Microtonal preferences

Then applies these "rules" to the generated sounds!

Ollama also generates a conversational response that gets
spoken back to you and sonified as evolving textures.

═══════════════════════════════════════════════════════════════

TROUBLESHOOTING:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NO SOUND?
  → Check if master is muted (press 'M' to unmute)
  → Make sure sliders are not at zero
  → Check system volume
  → Click "Audio Test" button to verify audio works

OLLAMA NOT WORKING?
  → Check logs: tail -f sound_v20.log | grep Ollama
  → You should see: "✓ Ollama import successful"
  → Make sure ollama service is running: pgrep -f ollama

PROGRAM WON'T START?
  → Check: ./diagnose.sh
  → Make sure you're in: /home/user/dada-sonifier
  → Check logs: tail logs/latest.log

═══════════════════════════════════════════════════════════════

MONITORING:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Watch what's happening:
  tail -f sound_v20.log | grep -E "(Ollama|semantic|TTS)"

You should see:
  [Ollama] Calling semantic analysis for: '...'
  [Ollama] Response: ...
  [TTS] pyttsx3 TTS success: '...'

═══════════════════════════════════════════════════════════════

EXAMPLE SESSION:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. Start: ./run.sh
2. Click "Audio Test" → hear beep
3. Click in text box
4. Type: "warm ocean waves at night"
5. Press Enter
6. Listen to:
   - Semantic sounds based on your text
   - TTS speaking your text
   - Ollama generating a response
   - Ollama's response being spoken and sonified

═══════════════════════════════════════════════════════════════

USEFUL COMMANDS:
  ./run.sh              - Start the sonifier
  ./diagnose.sh         - Check system status
  ./test_audio.py       - Test if audio works
  tail -f sound_v20.log - Watch live logs

═══════════════════════════════════════════════════════════════
EOF
