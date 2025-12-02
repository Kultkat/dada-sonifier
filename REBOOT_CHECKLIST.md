# Post-Reboot Testing Checklist
## Quick Start After System Restart

---

## ✅ STEP 1: Navigate to Project
```bash
cd /home/user/dada-sonifier
```

---

## ✅ STEP 2: Use the Automated Startup Script
```bash
./start_after_reboot.sh
```

**What this does:**
1. Checks if Ollama service is running (starts it if needed)
2. Tests system audio with speaker-test
3. Automatically starts Dada Sonifier
4. Opens the pygame window

**OR manually:**
```bash
./run.sh
```

---

## ✅ STEP 3: Test the Audio in Dada Sonifier

### First Test: Click the "Audio Test" Button
- Look for the button in the pygame window
- Click it
- **Expected:** You should hear a 660Hz beep for 0.6 seconds
- **Volume:** Should be loud and clear

### If you hear the beep: ✅ SUCCESS! 
**Audio is working! Proceed to Step 4.**

### If no beep:
**Come back and we'll check the audio device configuration together.**

---

## ✅ STEP 4: Test Ollama Semantic Analysis

### Type some evocative text:
Try one of these examples:
- `warm ocean waves at sunset`
- `thunderstorm in a dark forest`
- `gentle rain on glass windows`
- `bustling city street at night`

### Press Enter

**Expected to happen:**
1. You'll see text processing in the window
2. You'll hear synthesized sounds based on the text
3. You'll hear a TTS voice reading an AI response
4. More sounds will be generated from the AI's response

---

## ✅ STEP 5: Monitor Activity (Optional)

**In a second terminal**, run:
```bash
cd /home/user/dada-sonifier
./watch_activity.sh
```

**You should see:**
- `[BEEP]` events when you click Audio Test
- `[Ollama]` calls when you type text
- `Semantic analysis` results
- `[TTS]` generation events

---

## 🔍 WHAT TO LOOK FOR

### Signs Everything is Working:
- ✅ Beep is audible and loud
- ✅ Sounds play when you type text
- ✅ TTS voice speaks the AI response
- ✅ More sounds play after the voice
- ✅ Watch script shows Ollama activity

### If Audio Test Works but Text Input Doesn't:
- Check `./watch_activity.sh` for errors
- Look for `[Ollama]` calls in the logs
- Check if Ollama service is running: `systemctl status ollama`

---

## 📊 AFTER TESTING: Report Back

**Tell me:**
1. ✅ or ❌ Audio Test button - did you hear the beep?
2. ✅ or ❌ Text input - did sounds play?
3. ✅ or ❌ TTS voice - did you hear speech?
4. ✅ or ❌ Ollama - did you see activity in watch script?

**If anything doesn't work, we'll investigate together!**

---

## 💡 QUICK TROUBLESHOOTING

### No Audio at All:
```bash
# Test system audio
speaker-test -t sine -f 440 -c 2 -l 1

# Check PipeWire/PulseAudio status
pactl info

# Check Ollama is running
systemctl status ollama
```

### Ollama Not Responding:
```bash
# Restart Ollama service
sudo systemctl restart ollama

# Test Ollama
$HOME/coqui-env/bin/python -c "import ollama; print(ollama.chat(model='tinyllama:latest', messages=[{'role':'user','content':'test'}]))"
```

---

**Ready? Time to reboot and test! 🚀**

```bash
sudo reboot
```
