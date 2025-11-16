# Semantic Dada Sonifier — Starter Project

This project is a minimal, stable base for the Semantic Dada Sonifier pipeline.  
It contains:

- Clean project structure  
- Requirements  
- VS Code task  
- Git ignore rules  
- A starter Python script at `src/generate_sound.py`

## Run it

Prereqs (Ubuntu):
- Python 3.11+ recommended
- For full audio engine, install system libs, then pyo in your venv

Setup and run:

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip wheel setuptools
pip install -r requirements.txt

# If pyo install fails, see the install notes printed by the program
python generate_sound.py
```

Keybindings inside the window:
- Type text and press Enter to sonify it
- b: quick beep test (verifies audio path)
- m: toggle master mute

Sliders:
- VOICE (TTS) volume
- DRONE ambient bed
- SEMANTIC chordal/tonal layer
- PROCESS model-driven layer

## pyo install notes (Linux)

The program will print instructions if `pyo` is missing. In short:

```bash
sudo apt-get update
sudo apt-get install -y \
	build-essential python3-dev libasound2-dev libjack-jackd2-dev \
	portaudio19-dev libportaudio2 libportaudiocpp0 liblo-dev \
	libsndfile1-dev libsamplerate0-dev libfftw3-dev libavcodec-dev \
	libavformat-dev libavutil-dev libswscale-dev

source venv/bin/activate
pip install pyo
```

If you use system Python instead, you can try:

```bash
sudo apt-get install python3-pyo
```

Note: a venv created without `--system-site-packages` won’t see system packages.

## Optional: Ollama integration
If `ollama` is installed and a local model (e.g. tinyllama) is available, the PROCESS layer can sonify model responses. This is optional.

## Troubleshooting
- No sound: press `b` for a beep; check terminal logs for Audio backend/samplerate.
- ALSA/PortAudio device mismatch: let us know; we can expose device selection on boot.
- CPU meter shows 0: install `psutil` or ignore; a random estimate will be displayed otherwise.

