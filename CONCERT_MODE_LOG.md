# 🎺 Dada Sonifier - Concert Mode Development

## January 8, 2026 - Live Performance System

### Vision: Instrument-Driven Synthesis for Live Concerts

User wants to perform **live concerts** where typing instrument names generates those sounds in real-time using pure algorithmic synthesis.

**Example Input**: `"Trumpet and sea-waves, car noise and Piano"`

**Expected Behavior**:
1. CodeLlama "hallucinates" trumpet synthesis (FM, bright harmonics)
2. CodeLlama generates wave sounds (filtered noise, LFO modulation)
3. CodeLlama creates car noise (brown noise, bandpass sweep)
4. CodeLlama synthesizes piano (layered sines, percussive envelope)
5. TTS voice recaps the input or responds poetically
6. Musical chords accompany everything
7. Background drones fill the silence

**No samples allowed** - everything must be synthesized algorithmically using pyo!

---

## Changes Made Today (Jan 8, 2026)

### ✅ CHANGE 1: Pass User Input Directly to CodeLlama

**Problem**: CodeLlama only saw tinyllama's poetic interpretation, not the actual instrument names

**Solution**: Modified the prompt to include BOTH user input and AI response
```
Lines ~993-1040 in generate_sound.py:

USER TYPED: "{text}"           ← NEW! Direct access to user's words
AI RESPONSE: "{content}"       ← Context for mood/style

Your job: Create pyo synthesis code that generates the INSTRUMENTS 
and SOUNDS the user requested.
```

**Impact**: CodeLlama now knows you want "trumpet" specifically, not just "brass calls"

---

### ✅ CHANGE 2: Added Instrument Synthesis Library

Added comprehensive synthesis techniques to CodeLlama's prompt:

```markdown
INSTRUMENT SYNTHESIS TECHNIQUES:
- Trumpet/Brass: FM synthesis (carrier + modulator), bright harmonics, attack envelope
- Piano: Layer multiple Sine waves with slight detuning, percussive envelope
- Ocean/Waves: Pink Noise filtered with slow LFO modulation, reverb
- Rain: White Noise with random amplitude modulation, short bursts
- Car noise: Brown Noise with bandpass filter sweep
- Drums: Noise burst + sine envelope, very short decay
```

**Purpose**: Give CodeLlama concrete techniques for each instrument family

**Available pyo objects**: Sine, Blit, FM, SuperSaw, Noise, Biquad, Freeverb, Delay, LFO, Fader, Pan

---

### ✅ CHANGE 3: Fixed Stage 3/4 Timing

**Problem**: TTS voice started but got "killed" by chord rendering (Stage 4) starting too soon

**Solution** (Lines ~1080-1088):
```python
# Stage 3 - TTS
if PYTTSX3:
    log(f"[TTS] ▶ Starting TTS playback (blocking until complete)...")
    tts_worker_then_play(content, True)
    log(f"[TTS] ✓ Stage 3 COMPLETE - Voice finished playing")
    time.sleep(0.5)  # Extra pause before Stage 4

# Stage 4 - Chords (now starts AFTER voice finishes)
```

**Additional fixes**:
- Reduced chord frequency: Every 3rd word → Every 4th word
- Increased chord spacing: 0.3s → 0.5s
- Added detailed logging to track stage completion

---

### ✅ CHANGE 4: Longer CodeLlama Sounds

**Problem**: User reported "sounds cut off after 10 seconds"

**Solution** (Line ~1072):
```python
# Before:
sound_obj = generate_func(freq=freq, dur=3.5, mul=0.10)

# After:
sound_obj = generate_func(freq=freq, dur=5.0, mul=0.15)
```

**Duration**: 3.5s → 5.0s (43% longer)
**Volume**: 0.10 → 0.15 (50% louder)

---

## Current System Architecture (Post-Changes)

### Four-Stage Pipeline

```
Stage 1 (0-5s):   tinyllama generates poetic response
                  ↓
Stage 2 (5-25s):  CodeLlama creates custom instrument synthesis
                  - Receives USER'S WORDS directly
                  - Applies instrument techniques
                  - Generates 5-second sound
                  - Routes through SEMANTIC layer
                  ↓
Stage 3 (25-35s): TTS voice speaks response
                  - Blocks until playback complete
                  - 0.5s pause after finishing
                  ↓
Stage 4 (35-50s): Musical chords flow
                  - Every 4th word (reduced crowding)
                  - 0.5s spacing between chords
```

---

## Working Configuration (Jan 8, 2026)

```python
# Audio Buffer (from Dec 5 fixes)
server_kwargs = {"sr": 48000, "buffersize": 8192}

# TTS Volume (from Dec 5 fixes)
mul=0.5  # with PROCESS_MUL * MASTER_MUL routing

# Emergency Mute (from Dec 5 fixes)
DISABLED  # Removed entirely

# CodeLlama (Jan 8 updates)
CODELLAMA_ENABLED = True
Worker: tools/codellama_worker.py
Duration: 5.0s
Volume: 0.15
Prompt: Includes user input + instrument techniques

# Stage 4 Chords (Jan 8 updates)
Frequency: Every 4th word (reduced from 3rd)
Spacing: 0.5s (increased from 0.3s)
```

---

## Testing Plan

### Test 1: Simple Instrument
```
Input: "trumpet"
Expected: FM-synthesized trumpet sound with brass timbre
Check: Does it sound trumpet-like? Duration ~5s?
```

### Test 2: Multiple Instruments
```
Input: "trumpet and piano"
Expected: Two distinct sounds - brass (FM) + piano (layered sines)
Check: Can you distinguish both timbres?
```

### Test 3: Complex Scene
```
Input: "ocean waves with distant car noise and piano melody"
Expected: 
  - Filtered noise with LFO (waves)
  - Brown noise sweep (car)
  - Harmonic tones (piano)
Check: Does it create a coherent soundscape?
```

### Test 4: TTS + Sounds Together
```
Input: "gentle rain"
Expected Timeline:
  0-5s:   tinyllama responds
  5-10s:  Rain sound (white noise bursts)
  10-15s: Voice speaks: "Soft drops fall..."  ← Should NOT be interrupted!
  15-25s: Musical chords flow smoothly
Check: Does voice play completely before chords start?
```

---

## Success Criteria for Concert Mode

- ✅ Audio smooth even at 100% CPU (8192 buffer)
- ⚠️ **TO TEST**: CodeLlama generates requested instruments
- ⚠️ **TO TEST**: Instruments sound realistic (trumpet = brassy, waves = watery)
- ⚠️ **TO TEST**: TTS voice plays complete without interruption
- ⚠️ **TO TEST**: All 4 stages execute sequentially
- ⚠️ **TO TEST**: Sounds last full duration (no 10s cutoff)

---

## Next Steps

1. **Restart the system** with all changes
2. **Test instrument synthesis**: Type "trumpet" and listen
3. **Verify TTS timing**: Check if voice completes before chords
4. **Test complex input**: Try "trumpet and ocean waves and piano"
5. **Adjust as needed**: Fine-tune CodeLlama prompt if timbres aren't realistic

---

## Files Modified

1. **generate_sound.py** (Lines ~993-1040):
   - CodeLlama prompt now includes user input + instrument techniques
   
2. **generate_sound.py** (Lines ~1080-1088):
   - Added TTS completion logging + 0.5s pause
   
3. **generate_sound.py** (Lines ~620-637):
   - Reduced chord frequency (every 4th) + increased spacing (0.5s)
   
4. **generate_sound.py** (Line ~1072):
   - Increased CodeLlama sound duration (5.0s) + volume (0.15)

---

## Previous Session Context (Dec 5, 2025)

**Fixed issues**:
- ✅ Audio buffer increased to 8192 (was causing crackling)
- ✅ Emergency mute disabled (was triggering every 3s)
- ✅ TTS volume increased 2.5x (was too quiet)
- ✅ Duplex argument conflict fixed (was crashing server)

**Remaining from Dec 5**:
- ⚠️ TTS timing (addressed today with extra pause)
- ⚠️ CodeLlama integration (addressed today with new prompt)
- ⚠️ Sound duration (addressed today with 5.0s)

See `/home/user/dada-sonifier/SESSION_LOG_2025-12-05.md` for full Dec 5 details.

---

## Diagnostic Commands

```bash
# Check if system is running
ps aux | grep "[g]enerate_sound.py"

# Watch logs in real-time
tail -f logs/latest.log | grep -E "Stage|TTS|CodeLlama|Generating"

# Test CodeLlama worker directly
echo '{"prompt": "Create trumpet sound"}' | python3 tools/codellama_worker.py

# Check SEMANTIC slider default
grep "SEMANTIC_MUL.*=" generate_sound.py | head -3

# See latest log file
ls -1t logs/*.log 2>/dev/null | head -1 | xargs tail -100
```

---

**Ready to ROCK! 🎸🎺🌊🎹**

Start with: `cd /home/user/dada-sonifier && ./run.sh`
