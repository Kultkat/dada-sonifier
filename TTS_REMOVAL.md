# TTS Removal - December 2, 2025

## Problem
User reported crackles and hiccups but no sound after reboot. Suspected TTS (pyttsx3) might be interfering with audio.

## Solution Applied
**Completely disabled ALL TTS functionality** (both Coqui and pyttsx3)

### Changes Made to `generate_sound.py`:

1. **Lines 86-99:** Disabled both TTS imports
   - Set `COQUI_TTS = False`
   - Set `PYTTSX3 = False`
   - Removed pyttsx3 import attempt
   - Added clear logging: "TTS completely disabled"

2. **Lines 445-448:** Disabled `synthesize_tts_to_wav()` function
   - Now immediately returns `False`
   - Logs "DISABLED - skipping TTS"

3. **Lines 450-453:** Disabled `play_tts_wav_via_pyo()` function
   - Now immediately returns
   - Logs "DISABLED - skipping playback"

4. **Lines 455-458:** Disabled `tts_worker_then_play()` function
   - Now immediately returns
   - Logs "DISABLED - skipping worker thread"

## What This Means

### ✅ Still Working:
- Audio beeps (via pyo)
- Sound generation from text input
- Ollama semantic analysis
- All sliders and controls
- Ball visualization

### ❌ No Longer Working:
- Voice synthesis (no speaking)
- TTS of AI responses
- Any pyttsx3/Coqui audio

## Testing

### Quick Test (No TTS):
```bash
$HOME/coqui-env/bin/python test_beep_only.py
```
**Expected:** Single 660Hz beep for 0.6 seconds

### Full Test:
```bash
./run.sh
```
1. Click "Audio Test" → Should hear beep
2. Type "warm ocean waves" → Should hear sounds (NO voice)

## If This Fixes Audio:

Great! The TTS was interfering. You now have:
- ✅ Clean audio output
- ✅ Semantic sound generation
- ✅ Ollama integration
- ❌ But no voice synthesis

## If Audio Still Broken:

Then the issue is not TTS-related. We'll need to check:
1. Audio device selection (try device 0 or 13 instead of 4)
2. PipeWire/PulseAudio routing
3. ALSA mixer settings

## Next Steps

After testing, report:
- ✅ or ❌ Beep test works?
- ✅ or ❌ Sound generation from text works?
- Any crackles/hiccups gone?

---

**Changes are LIVE - restart the program to test!**
