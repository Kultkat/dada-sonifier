# Ollama Sound Designer

Use Ollama/CodeLlama to generate custom sound synthesis algorithms!

## 🚀 Quick Start

### 1. Install a Better Model (Recommended)

For better code generation, install CodeLlama:

```bash
ollama pull codellama:7b
# or
ollama pull deepseek-coder:6.7b
```

### 2. Generate a Library of Sounds

```bash
$HOME/coqui-env/bin/python ollama_sound_designer.py --batch
```

This will create 8 custom sounds in `sounds/` directory:
- `cosmic_bell.py` - Ethereal metallic bell
- `forest_rain.py` - Gentle rain drops
- `brass_fanfare.py` - Triumphant trumpet
- `deep_drone.py` - Massive sub-bass
- `crystal_chime.py` - High delicate chime
- `ocean_wave.py` - Rolling wave texture
- `glitch_stutter.py` - Digital glitches
- `warm_pad.py` - Soft synth pad

### 3. Interactive Design

```bash
$HOME/coqui-env/bin/python ollama_sound_designer.py --interactive
```

Design custom sounds by describing them in natural language!

## 🎵 Test Generated Sounds

Each sound is a standalone Python file you can test:

```bash
$HOME/coqui-env/bin/python sounds/cosmic_bell.py
```

## 🔧 Integrate into Dada Sonifier

Once you have sounds you like, import them into `generate_sound.py`:

```python
from sounds.cosmic_bell import generate_cosmic_bell
from sounds.brass_fanfare import generate_brass_fanfare

# Then use in execute_sound_commands():
if 'bell' in cmd:
    src = generate_cosmic_bell(freq=base_freq, dur=dur, mul=0.08)
elif 'trumpet' in cmd or 'brass' in cmd:
    src = generate_brass_fanfare(freq=base_freq, dur=dur, mul=0.08)
```

## 📊 Model Comparison

| Model | Size | Speed | Quality | Best For |
|-------|------|-------|---------|----------|
| tinyllama:latest | 637 MB | ⚡⚡⚡ | ⭐⭐ | Quick ideas |
| codellama:7b | 3.8 GB | ⚡⚡ | ⭐⭐⭐⭐ | **Code generation** |
| deepseek-coder:6.7b | 3.8 GB | ⚡⚡ | ⭐⭐⭐⭐ | Technical synthesis |
| llama3.2:3b | 2 GB | ⚡⚡⚡ | ⭐⭐⭐ | Balanced |

## 💡 Example Workflow

1. **Generate sounds with Ollama:**
   ```bash
   python ollama_sound_designer.py --batch
   ```

2. **Test the best ones:**
   ```bash
   python sounds/cosmic_bell.py
   python sounds/brass_fanfare.py
   ```

3. **Ask Ollama to improve them:**
   ```bash
   echo "Improve this sound to be more ethereal:" | cat - sounds/cosmic_bell.py | ollama run codellama:7b
   ```

4. **Integrate into main program:**
   - Copy function to `generate_sound.py`
   - Add to `execute_sound_commands()`
   - Test with Ollama prompts!

## 🎨 Custom Sound Ideas

Try asking Ollama to design:
- "Alien spacecraft engine"
- "Crackling fireplace with pops"
- "Wind through canyon"
- "Industrial machinery rhythm"
- "Ethereal choir pad"
- "Laser blast sci-fi"
- "Thunder with rain"
- "Bubbling underwater"

## 🐛 Troubleshooting

**Generated code doesn't work?**
- Review the code in `sounds/`
- Fix syntax errors manually
- Ask Ollama to regenerate: "Make this more stable"

**Sounds too quiet/loud?**
- Adjust the `mul` parameter (0.05-0.2 typically)

**Want different synthesis approach?**
- Edit prompt in `ollama_sound_designer.py`
- Add more specific instructions about FM, additive, subtractive, etc.

## 🚀 Advanced: Sound Design Collaboration

Ask Ollama to analyze and improve existing sounds:

```bash
ollama run codellama:7b "Review this pyo synthesis code and suggest improvements for more organic texture: $(cat sounds/forest_rain.py)"
```

Have a conversation about sound design:

```bash
ollama run codellama:7b
>>> How can I make a more realistic trumpet sound with pyo?
>>> What synthesis technique works best for ocean waves?
>>> Explain FM synthesis for creating bell-like sounds
```
