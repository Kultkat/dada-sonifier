# prototypes4dada

This is your playground. Everyone makes **their own subfolder** here and
experiments with sound, language and AI, using the Semantic Dada Sonifier
as a starting point.

## Start

1. Make a folder with your name (no spaces), for example `prototypes4dada/anna/`.
2. Copy the template into it:
   ```bash
   cp -r prototypes4dada/_template prototypes4dada/anna
   ```
3. Run it from the main folder:
   ```bash
   .venv/bin/python prototypes4dada/anna/hello_dada.py "a whale sings in a tunnel"
   ```
   You hear a sound, the local AI model answers, and your Mac speaks the answer.

## Ideas

- Change the sound in `hello_dada.py`: other oscillators, longer, louder, noisier.
- Change the question you ask the model (the `SYSTEM` text).
- Let the model's answer change the sound (pitch from word length, rhythm from commas ...).
- Copy a piece of `generate_sound.py` (the big program) and bend it.

## Useful things already in the project

| What | Where |
|---|---|
| Talk to whatever model is loaded in LM Studio | `llm_backend.chat("talk", messages)` in `llm_backend.py` |
| The full instrument (drone, chords, voice, mixer) | `generate_sound.py`, start with `./run.sh` |
| Sound objects (Sine, FM, Noise, Freeverb, ...) | the [pyo documentation](https://belangeo.github.io/pyo/) |
| Voices on the Mac | `say -v '?'` in the Terminal |

## Rules

- Only change files in **your own folder**. The rest belongs to everyone.
- Save your work with git (ask if you are unsure):
  ```bash
  git add prototypes4dada/anna
  git commit -m "anna: whale tunnel experiment"
  ```
- Keep the volume low when you start a new sound.
