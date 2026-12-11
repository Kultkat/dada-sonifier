# Semantic Dada Sonifier

Type text and the program turns it into sound live: a drone, chords made from
your words, a synthesized voice, and synth sounds designed by a local AI model
(Ollama). Everything is synthesized with pyo. **What it is and how it works:**
see [ABOUT.md](ABOUT.md).

## Run it

```bash
cd /home/user/dada-sonifier
./run.sh
```

`run.sh` picks the first Python that has pygame (`~/coqui-env`, then
`~/ollama-env`, then the system Python), sets `PA_ALSA_PLUGHW=1` for audio, and
logs to `logs/run_<timestamp>.log` (`logs/latest.log` is the newest).
After a reboot, `./start_after_reboot.sh` also starts Ollama and tests audio.

### Setting up a fresh environment

Prereqs (Ubuntu): Python 3.11+, the pyo system libraries (see below), and
optionally [Ollama](https://ollama.com) with `tinyllama` and `codellama:7b`.

```bash
python3 -m venv ~/coqui-env
source ~/coqui-env/bin/activate
pip install --upgrade pip wheel setuptools
pip install -r requirements.txt
pip install ollama          # optional, for the AI stages

# If pyo install fails, see the install notes printed by the program
./run.sh
```

## Using the Interface

### Text Input
- Type evocative text and press Enter to generate sounds
- The AI will respond conversationally (may ask questions for clarity)
- Each interaction uses a different voice (10 English voices rotate)

### Buttons (Lower Right)
- **Audio Test**: Verify audio is working (660Hz beep)
- **Record**: Start recording audio output to WAV file
- **Stop Rec**: Stop recording
- **◄ Voice / Voice ►**: Manually cycle through TTS voices
- **♪ Chords OFF/ON**: Toggle chord generation from AI responses
  - **RED (OFF)**: Clean audio, no buffer underruns (default)
  - **GREEN (ON)**: Musical chords, may cause clicking on long responses

### Keyboard Shortcuts
- **b**: Quick beep test (when not typing)
- **m**: Toggle master mute

### Volume Sliders (Left Side)
- **VOICE (TTS)**: Controls text-to-speech volume
- **BACKGROUND DRONE**: Ambient atmospheric layer
- **SEMANTIC (Input)**: Chords generated from your typed words
- **PROCESS (Response)**: AI response layer volume

## pyo install notes (Linux)

The program will print instructions if `pyo` is missing. In short:

```bash
sudo apt-get update
sudo apt-get install -y \
	build-essential python3-dev libasound2-dev libjack-jackd2-dev \
	portaudio19-dev libportaudio2 libportaudiocpp0 liblo-dev \
	libsndfile1-dev libsamplerate0-dev libfftw3-dev libavcodec-dev \
	libavformat-dev libavutil-dev libswscale-dev

source ~/coqui-env/bin/activate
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

