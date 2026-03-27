# Dada Sonifier - Version 20 (Working) - December 2, 2025

## Status: ✅ STABLE BASELINE

This version is a **simplified, working baseline** after fixing critical audio issues.

---

## What Works ✅

1. **Audio Test Button** - Clear 660Hz beep
2. **Text Input** - Type words, press Enter
3. **Chord Generation** - Simple sine tones for each word
4. **Ollama Integration** - Semantic analysis working
5. **Ollama Response Sonification** - Crackling noise texture (simplified)
6. **No Freezing** - Stable, responsive pygame window
7. **No TTS** - Voice synthesis disabled (was causing issues)

---

## Key Fixes Applied

### 1. Disabled Heavy Background Layers
**Problem:** Complex `make_lively_cluster()` functions for 4 background scenes were blocking startup and overwhelming audio system.

**Solution:** Commented out background layer creation (lines 261-277)
```python
# bg_layers = {
#     "minimal": make_lively_cluster(20.0),
#     "sea": make_lively_cluster(28.0),
#     ...
# }
```

### 2. Simplified Chord Generation
**Problem:** Each word created 4-6 notes with SuperSaw/FM synthesis + Delay + Freeverb = dozens of audio objects per word

**Solution:** Reduced to 2 simple Sine waves per word, removed effects (lines 369-403)
- From: Complex synthesis with 4-6 voices, Delay, Freeverb
- To: 2 simple Sine oscillators only
- Result: 10x lighter CPU load

### 3. Simplified Ollama Response Sonification  
**Problem:** SuperSaw + Sine + Biquad + Freeverb for 6 parts = heavy processing

**Solution:** Reduced to 3 parts max, simple Biquad noise + Sine, no Freeverb (lines 407-430)
- From: 6 complex synthesis chains with reverb
- To: 1-3 filtered noise textures
- Result: "Crackling" effect remains but much lighter

### 4. Disabled TTS Completely
**Problem:** pyttsx3 was causing crackles and audio routing issues

**Solution:** Set `COQUI_TTS = False` and `PYTTSX3 = False`, all TTS functions return immediately (lines 86-92)

### 5. Removed Ollama Package from coqui-env Issue
**Problem:** Ollama wasn't imported - was only in ollama-env, not coqui-env

**Solution:** Installed ollama package in coqui-env: `$HOME/coqui-env/bin/pip install ollama`

---

## Current Limitations (To Be Restored Later)

1. **No background drones** - Scene-based ambient layers disabled
2. **Simple tones only** - No FM synthesis, SuperSaw, or complex timbres  
3. **No effects** - Delay and Freeverb removed to reduce load
4. **No voice synthesis** - TTS disabled
5. **Limited polyphony** - Only 2 notes per chord instead of 4-6
6. **Shorter Ollama response** - Crackling texture is brief

---

## Technical Details

### Audio Configuration
- Device: 4 (sysdefault) via PortAudio
- Sample Rate: 48000 Hz
- Channels: 2 (stereo)
- Backend: PipeWire over PulseAudio

### Python Environment
- **Primary:** `$HOME/coqui-env/`
- Python: 3.11.14
- Key packages: pygame, pyo, ollama, psutil

### Ollama
- Model: tinyllama:latest
- Service: Running via systemd
- Integration: ✅ Working for semantic analysis

---

## Next Steps for Full Restoration

### Phase 1: Re-enable Effects (Test Incrementally)
1. Add back Delay (moderate CPU cost)
2. Add back Freeverb (higher CPU cost)
3. Monitor for freezing/crackles

### Phase 2: Restore Chord Complexity
1. Increase notes per chord: 2 → 3 → 4
2. Re-introduce SuperSaw synthesis
3. Re-introduce FM synthesis
4. Test each addition for stability

### Phase 3: Background Layers
1. Create ONE background layer only
2. Test stability
3. Gradually add more layers
4. Implement dynamic loading/unloading

### Phase 4: TTS (If Needed)
1. Try Coqui TTS instead of pyttsx3
2. Route through separate audio device
3. Or: Keep TTS disabled, rely on visual feedback

---

## File Structure

```
/home/user/dada-sonifier/
├── generate_sound.py          # Main program (v20 simplified)
├── run.sh                      # Launcher script
├── requirements.txt            # Python dependencies
├── logs/                       # Runtime logs
├── test_beep_only.py          # Simple audio test
├── test_audio_stages.py       # Staged audio debugging
├── diagnose.sh                # System diagnostic
├── watch_activity.sh          # Real-time log monitor
├── WORKSPACE_LOG.md           # Complete session log
├── TTS_REMOVAL.md             # TTS removal documentation
└── VERSION_NOTES.md           # This file
```

---

## Testing Checklist

- [✅] Audio test button produces beep
- [✅] Text input works without freezing  
- [✅] Chords play for each word
- [✅] Ollama semantic analysis runs
- [✅] Ollama response creates crackling texture
- [✅] Program remains responsive
- [✅] No audio dropouts or crackles
- [❌] Background drones (disabled)
- [❌] Complex synthesis (simplified)
- [❌] Audio effects (removed)
- [❌] TTS voice (disabled)

---

## Known Issues

1. **Ollama response takes time** - 2-5 seconds delay while processing
2. **Background comes late** - (Actually disabled, not just late)
3. **Simple tones** - Not as rich as full version
4. **No voice feedback** - TTS removed

---

## Commit Message

```
v20 (working baseline) - Simplified for stability

- Disabled heavy background layers
- Simplified chord generation (2 sines only)
- Simplified Ollama response sonification  
- Removed all TTS functionality
- Removed Delay and Freeverb effects
- Fixed Ollama package installation

Result: Stable, no freezing, audio works reliably.
This is a baseline for incremental restoration of features.
```

---

**This version prioritizes STABILITY over COMPLEXITY.**
**Restore features incrementally with testing at each step.**
