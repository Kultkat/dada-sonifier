# CodeLlama Sound Design Integration

## 🎨 Two-Tier AI Sound System

Your Dada Sonifier now has **intelligent routing** between two AI models:

### 🚀 **tinyllama** (Fast - 2-5 seconds)
- Handles all standard prompts
- Generates poetic responses
- Creates SOUND: commands (trumpet, rain, ocean, etc.)
- Converts text to musical chords
- **Use for**: Regular interaction, quick soundscapes

### 🎓 **CodeLlama 7B** (Intelligent - 10-20 seconds)
- Activated by sound design keywords
- Generates custom synthesis algorithms
- Creates unique, complex sounds
- **Use for**: Custom sound design requests

---

## 🎯 How to Trigger CodeLlama

Type phrases containing these keywords:

```
create a sound like...
design a sound like...
make a sound like...
generate a sound like...
synthesize a sound like...
sound like a...
build a sound like...
custom sound like...
```

### Examples:

**Custom Sounds:**
```
create a sound like a distant foghorn
make a sound like glass breaking slowly
design a sound like wind through metal tubes
synthesize a metallic bell with long decay
generate a sound like alien communication
```

**VS Standard Prompts (tinyllama):**
```
warm ocean sunset             → tinyllama (fast)
thunderstorm approaching      → tinyllama (fast)
gentle rain on windows        → tinyllama (fast)
```

---

## ⚡ How It Works

1. **You type**: "create a sound like a rusty gate"
2. **System detects** keyword "create a sound"
3. **Routes to CodeLlama** (UI shows "🎨 Designing custom sound...")
4. **CodeLlama writes** custom pyo synthesis code (10-20 sec)
5. **System executes** the generated function
6. **Sound plays** with your custom synthesis!

---

## 🎵 What CodeLlama Can Create

- **Hybrid instruments**: Electric piano + strings + reverb
- **Nature sounds**: Custom rain, wind, thunder variations
- **Sci-fi effects**: Alien drones, space ambience, laser sounds
- **Musical textures**: Evolving pads, rhythmic patterns
- **Mechanical sounds**: Motors, gears, machinery
- **Abstract soundscapes**: Anything you can describe!

---

## 🔍 Technical Details

**Standard Path (tinyllama):**
```
User Input → tinyllama (2-5s) → SOUND: commands + poetic text
          → execute_sound_commands() + sonify_text()
```

**Custom Design Path (CodeLlama):**
```
User Input → Detect keywords → CodeLlama (10-20s) → Generate pyo code
          → Execute function → Play custom sound
```

**Why This Works:**
- No audio blocking during tinyllama (fast response)
- CodeLlama only runs when explicitly requested
- User knows to expect delay (sees "Designing..." message)
- Generated code is isolated (no interference with main audio)

---

## 📊 Performance Impact

**tinyllama** (default):
- Response: 2-5 seconds
- CPU: 60-65%
- RAM: +600MB
- Audio: No stuttering ✅

**CodeLlama** (on-demand):
- Response: 10-20 seconds
- CPU: 70-85%
- RAM: +3-4GB
- Audio: Main soundscape continues playing during generation
- Visual feedback: UI shows progress message

---

## 🎯 Examples to Try

### Simple Custom Sounds
```
make a sound like a glass bottle being tapped
create a sound like bamboo wind chimes
design a sound like a wooden flute
```

### Complex Synthesis
```
generate a sound like a choir of robots
make a sound like thunder reverberating in a canyon
create a sound like water drops in a metal tank
synthesize a bell made of crystal
```

### Experimental
```
sound like a dream dissolving
create a sound like time stretching
design a sound like digital decay
make a sound like quantum static
```

---

## 🐛 Troubleshooting

**CodeLlama not responding:**
```bash
# Check if model is installed
ollama list

# Should show: codellama:7b

# Test manually
ollama run codellama:7b "test"
```

**Generated sound doesn't play:**
- Check logs/latest.log for errors
- CodeLlama might generate invalid code (try rephrasing)
- Some complex requests may fail (try simpler description)

**Too slow:**
- Use tinyllama for quick interactions
- Reserve CodeLlama for special custom sounds
- Consider shorter descriptions for faster generation

---

## 💡 Pro Tips

1. **Be specific**: "metallic bell with slow decay" > "weird sound"
2. **Use materials**: glass, wood, metal, crystal → better results
3. **Combine elements**: "flute + echo + reverb"
4. **Reference music**: "sound like a theremin"
5. **Nature + texture**: "rain on glass slowly"

---

## 🎛️ Quick Reference

| Phrase Pattern | Model | Speed | Result |
|---|---|---|---|
| `[standard text]` | tinyllama | Fast (2-5s) | SOUND: commands + chords |
| `create a sound like [X]` | CodeLlama | Slow (10-20s) | Custom synthesis |
| `make a sound like [X]` | CodeLlama | Slow (10-20s) | Custom synthesis |
| `design a sound [X]` | CodeLlama | Slow (10-20s) | Custom synthesis |

---

**Ready to create custom sounds!** 🎨🎵

Try: `create a sound like a distant foghorn`
