# 🎵 Dada Sonifier - Quick Reference (Jan 8, 2026)

## 🚀 Starting the System
```bash
cd /home/user/dada-sonifier
./run.sh
```

## 🎛️ New Features (Jan 8, 2026)

### ♪ Chord Toggle Button
**Location:** Bottom right corner, below voice selectors

**States:**
- 🔴 **RED = "♪ Chords OFF"** (Default)
  - Clean audio, no underruns
  - Only TTS voice + background drone
  - Recommended for stability
  
- 🟢 **GREEN = "♪ Chords ON"**
  - Musical chord accompaniment
  - May cause clicking on long responses
  - Use only if you like the rhythmic effect

**How to use:** Just click the button to toggle!

### 🗣️ Voice Cycling
- 10 English voices automatically rotate
- Each response uses a different voice
- Adds variety and character
- Manual control: **◄ Voice** / **Voice ►** buttons

### 💬 Conversational AI
- AI asks questions when your input is vague
- Short, engaging responses (max 80 tokens)
- More personality (temperature=0.85)
- Try typing just "ocean" - it will ask what you want to know!

### ✨ TTS Effects
- Beautiful reverb for spaciousness
- Subtle delay for depth
- No feedback loops or chirping
- Volume: 0.7 (allows headroom)

## 🎹 Controls Reference

### Buttons (Bottom Right)
```
[Audio Test]     - Test beep (660Hz)
[○ Record]       - Start recording
[■ Stop Rec]     - Stop recording
[◄ Voice]        - Previous voice
[Voice ►]        - Next voice
[♪ Chords OFF]   - Toggle chords ← NEW!
```

### Volume Sliders (Left Side)
```
VOICE (TTS)         - Speech volume
BACKGROUND DRONE    - Ambient layer
SEMANTIC (Input)    - Your typed words' chords
PROCESS (Response)  - AI response volume
```

### Keyboard Shortcuts
```
Enter   - Send text to AI
b       - Beep test (when not typing)
m       - Master mute toggle
```

## 🎯 Recommended Settings

### For Clean Audio (No Underruns)
```
Chords: OFF (Red button)
VOICE: 70-100%
BACKGROUND DRONE: 50-80%
SEMANTIC: 30-50%
PROCESS: 60-80%
```

### For Full Musical Experience
```
Chords: ON (Green button)
VOICE: 50-70%
BACKGROUND DRONE: 40-60%
SEMANTIC: 40-60%
PROCESS: 40-60%
Note: May hear clicking on long responses
```

## 🧪 Testing

### Quick Test Sequence
1. Click **Audio Test** → Should hear beep ✅
2. Type "ocean" → Press Enter
3. AI asks question → Voice speaks with reverb ✅
4. Hear drone + chords (if enabled) ✅
5. Try different voice (click Voice ►) ✅
6. Toggle chords (click button) → Color changes ✅

### Expected Behavior
- **Input:** You type text
- **Stage 1:** AI generates response (1-3 seconds)
- **Stage 2:** TTS voice speaks (rotating voices)
- **Stage 3:** Chords play (if enabled)
- **Background:** Drone plays throughout

## 🐛 Troubleshooting

### "Chords button doesn't work"
- Make sure pygame window is focused
- Click directly on button (red/green area)
- Check logs for `[CHORDS]` messages

### "Still hearing underruns with chords OFF"
- That's impossible! Report immediately.
- Chords OFF = zero chord generation
- Check button is actually RED

### "Voice sounds dry/boring"
- This shouldn't happen - reverb is always on
- Check VOICE slider isn't at 0%
- Check PROCESS slider is above 50%

### "AI gives long answers despite limits"
- Rare, but can happen
- Response is truncated at 120 chars
- If too long, report and we can reduce further

## 📊 Performance

### System Requirements
- CPU: Any modern processor
- RAM: 2GB+ recommended  
- Audio: PipeWire/PulseAudio
- Buffer: 8192 samples (stable)

### Resource Usage
- **Chords OFF:** Low CPU (~10-20%)
- **Chords ON:** Medium CPU (~30-50%)
- **Many simultaneous sounds:** May spike to 70%
- **Buffer underruns:** Only with chords ON + long response

## 🎨 Visual Feedback

### Multi-Layer Ball (Center)
- **Orange glow:** Background drone active
- **Blue glow:** Your input chords playing
- **Cyan glow:** AI response processing
- **Larger ball:** More activity/volume
- **Multiple layers blend:** All sounds playing

### Button Colors
- **Cyan/Blue:** Audio Test, Record buttons
- **Red/Gray:** Stop Record
- **Purple:** Voice selectors
- **Red/Green:** Chord toggle ← Key indicator!

## 💡 Pro Tips

1. **Start with chords OFF** - Get familiar with clean audio first
2. **Try different voices** - Find ones you like (10 available)
3. **Ask vague questions** - "music?" → AI asks what kind!
4. **Adjust VOICE slider** - Find perfect reverb mix
5. **Enable chords selectively** - Toggle on for favorite interactions
6. **Use short inputs** - Better responses than long paragraphs

## 📝 Log Files

### Check Activity
```bash
cd /home/user/dada-sonifier
tail -f logs/run_*.log | grep -E "(CHORDS|TTS|Stage)"
```

### Recent Issues
```bash
grep -i "error\|underrun\|xrun" logs/run_*.log | tail -20
```

## 🎵 Example Interactions

### Conversational
```
You: "sound"
AI: "What kind of sound interests you? Natural? Musical? Industrial?"
[Voice plays with reverb, no chords]
```

### Evocative
```
You: "thunderstorm in forest at night"
AI: "Deep rumbling through ancient trees, rain pattering on leaves."
[Voice plays, chords accompany if enabled]
```

### Question
```
You: "ocean"
AI: "What aspect of the ocean? The waves? The depths? The creatures?"
[Asks for clarification since input was vague]
```

## ✅ Session Checklist

- [ ] System started successfully
- [ ] Audio Test produces beep
- [ ] Chord button visible (bottom right)
- [ ] Button toggles color (red ↔ green)
- [ ] Voice speaks with reverb
- [ ] Different voice each time
- [ ] No underruns with chords OFF
- [ ] Sliders control volume
- [ ] AI responds conversationally

---

**Last Updated:** January 8, 2026, 21:30
**Status:** Production Ready ✅
**Chords Default:** OFF (red)
**Voices:** 10 rotating
**Effects:** Reverb + Delay enabled

**Quick Start:** `cd /home/user/dada-sonifier && ./run.sh` 🚀
