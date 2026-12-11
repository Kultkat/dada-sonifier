# About the Semantic Dada Sonifier

The **Semantic Dada Sonifier** is an instrument you play by typing. Type a phrase
like *"warm ocean sunset"* or *"trumpet and sea-waves, car noise and piano"*. The
program reads what you typed, writes a short poetic reply with a local AI model,
and turns both into sound in real time: a drone, chords made from your words, a
synthesized voice reading the reply, and new synth sounds that the AI designs
for that moment.

The "Dada" part is intentional. The links between meaning and sound are partly
logical (vowels pick the effects, words become chords) and partly made up by
the AI, so every session sounds different. Everything is **synthesized** with
[pyo](https://github.com/belangeo/pyo). It uses no audio samples.

It is meant for live performance ("concert mode"), exploring sound, and
experiments with listening to language and data.

---

## How it works

Each line you type goes through four stages. They overlap, so the sound builds up
over roughly 30–50 seconds:

| Stage | What happens | Engine | Time |
|---|---|---|---|
| **1. Response** | A small language model analyses your text (tone, speed, octave, scene) and writes a short poetic reply, sometimes with a `SOUND:` hint. If the input is vague, it asks a question back. | Ollama · `tinyllama` | 2–5 s |
| **2. Sound design** | A coding model gets your text *and* the reply, and writes new pyo synthesis code for the instruments and moods you mentioned (e.g. FM brass for "trumpet", filtered noise with an LFO for "waves"). The program then runs that code. | Ollama · `codellama:7b` | 10–20 s |
| **3. Voice** | The reply is spoken by text-to-speech and sent through effects chosen by its letters (E → echo, A → vibrato, I → pitch shift, O → reverb). Each reply uses the next of up to 10 English voices. | pyttsx3 → pyo | real time |
| **4. Chords** | Words become musical chords (every 3rd word of the reply), pausing at punctuation and changing octave. This adds rhythm. | pyo | 10–15 s |

A **background drone** plays the whole time underneath.

### Mixer layers

The window has a slider for each layer, so you can balance them while playing:

- **VOICE (TTS)**: the spoken reply
- **BACKGROUND DRONE**: the ambient bed
- **SEMANTIC (Input)**: chords made from the words *you* typed
- **PROCESS (Response)**: sound made from the AI reply and the AI-designed synths

The window also has a moving ball visual, a CPU meter, **Record** (saves
`recordings/session_<timestamp>.wav`), voice ◄ ► buttons, and a **♪ Chords**
toggle. Chords are off by default because long replies can cause audio crackle.

---

## Running it

```bash
cd /home/user/dada-sonifier
./run.sh
```

`run.sh` looks for a Python that has pygame, checking `~/coqui-env` first, then
`~/ollama-env`, then the system Python. It writes a log to `logs/run_<timestamp>.log`
(`logs/latest.log` always points to the newest one). Ollama has to be running
for the AI stages. `./start_after_reboot.sh` starts Ollama, tests the audio, and
then launches the app.

Without Ollama the program still runs: it falls back to simple heuristics, and
you get the drone, the chords and the sliders without the AI parts.

See [README.md](README.md) for installation, controls and troubleshooting, and
[QUICK_REFERENCE.md](QUICK_REFERENCE.md) for the current feature guide.

---

## Data sonification tools

`src/` also has standalone tools that turn scientific data into sound. They
are related to the [DataSoniPrint](https://github.com/Kultkat/DataSoniPrint) project:

| Script | Purpose |
|---|---|
| `src/ligo_sonifier.py` | Visual + audio app that plays LIGO gravitational-wave strain data; a *DATA SPREAD* slider goes from tonal to raw sound |
| `src/sonify_gw.py` | Plays GWOSC `.hdf5` strain data as audio (direct pitch-shift or spectral mode, `--wav` export) |
| `src/visualize_gw.py` | Spectrogram/waveform plots and a 3D-printable STL terrain made from strain data |
| `src/sonify_csv.py` | Plays a CSV column as pitch (and optionally amplitude); `--demo` for built-in data |
| `src/data_scaler.py` | Library that maps any numeric data to audio events |

---

## Where the code lives

- **Local working copy:** `/home/user/dada-sonifier` (on the Linux workstation)
- **GitHub:** [github.com/Kultkat/dada-sonifier](https://github.com/Kultkat/dada-sonifier).
  The repository is **private**, so only invited collaborators can open it.
- **Branches:**
  - `feat/ligo-sonification`: the current development branch, with the
    four-stage pipeline, concert mode, the data tools and these docs. Changes
    are pushed here.
  - `exp/audio-diag`: the earlier audio-diagnosis branch. It is currently set
    as GitHub's default branch, so it is what you see first on the repo page.
  - `master`: the original baseline.

To get the latest version on another machine (with access to the repo):

```bash
git clone -b feat/ligo-sonification https://github.com/Kultkat/dada-sonifier.git
```

---

## Requirements

- Linux (developed on Ubuntu with PipeWire/ALSA). `run.sh` sets
  `PA_ALSA_PLUGHW=1` so pyo can find the audio device.
- Python 3 with **pyo**, **pygame**, **pyttsx3** (uses espeak voices), and
  optionally **ollama** and **psutil**. See `requirements.txt`.
- [Ollama](https://ollama.com) with the models `tinyllama` and `codellama:7b`
  pulled (`ollama pull tinyllama && ollama pull codellama:7b`).

> **Note:** stage 2 runs Python code written by the language model
> (`exec`). The models run locally, but only run the program with models
> you trust.

---

## Project history

| When | Milestone |
|---|---|
| Oct–Nov 2025 | First versions: pygame + pyo prototype, then sliders, a big ball, live text input (v1–v19) |
| 2 Dec 2025 | **v20 stable baseline**: lighter synthesis, TTS turned off to fix audio crackle |
| 5 Dec 2025 | **Four-stage pipeline**: CodeLlama sound design added, TTS turned back on as a continuous stream |
| 8 Jan 2026 | **Concert mode**: the user's words go straight to CodeLlama, instrument-synthesis library, voice rotation, conversational replies, Chords toggle |
| Mar 2026 | LIGO / CSV data sonification tools (`src/`), CodeLlama worker in a separate process to protect audio |

The detailed logs are [VERSION_NOTES.md](VERSION_NOTES.md),
[FOUR_STAGE_PIPELINE.md](FOUR_STAGE_PIPELINE.md),
[CONCERT_MODE_LOG.md](CONCERT_MODE_LOG.md), and the `SESSION_LOG_*.md` files.

---

*Author: Kaspar König.*
