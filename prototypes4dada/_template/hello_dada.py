"""hello_dada.py - the smallest Dada sonifier.

Type a phrase -> you hear a sound made from its letters -> the local AI model
answers -> your Mac speaks the answer.

Run from the main project folder:
    .venv/bin/python prototypes4dada/<your-name>/hello_dada.py "your words here"
"""
import os
import subprocess
import sys
import time

# make the project's helpers importable (llm_backend.py lives two folders up)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
os.environ.setdefault("PYO_GUI_WX", "0")

import llm_backend                       # talks to the model in LM Studio / Ollama
from pyo import Server, Sine, Fader, Freeverb

TEXT = " ".join(sys.argv[1:]) or "a whale sings in a tunnel"
SYSTEM = "Answer with one short, strange, poetic sentence about sound."

# --- 1. Start the audio engine (MIDI off: it crashes on macOS) -------------
s = Server(audio="portaudio", nchnls=2, duplex=0)
s.deactivateMidi()
s.boot()
s.start()

# --- 2. A sound from the letters: every letter becomes a pitch ------------
env = Fader(fadein=0.3, fadeout=1.5, dur=4).play()
freqs = [110 + (ord(c.lower()) - 96) * 22 for c in TEXT if c.isalpha()][:6]
tones = [Sine(freq=f, mul=0.05) * env for f in freqs]
room = Freeverb(sum(tones), size=0.9, bal=0.5).mix(2).out()
print("Sound from the letters:", [round(f) for f in freqs])

# --- 3. Ask the model -------------------------------------------------------
print("Model:", llm_backend.describe())
reply = llm_backend.chat("talk", [
    {"role": "system", "content": SYSTEM},
    {"role": "user", "content": TEXT},
], max_tokens=80)
answer = reply.text or "The machine is silent today."
print(f"Answer ({reply.seconds:.1f}s): {answer}")
if reply.thinking:
    print(f"(it was thinking first: {len(reply.thinking)} characters)")

# --- 4. Speak the answer with the Mac's voice -------------------------------
subprocess.run(["say", "-v", "Samantha", answer])

time.sleep(1)
s.stop()
time.sleep(0.3)
s.shutdown()
sys.stdout.flush()
os._exit(0)   # exit right away (avoids a pyo cleanup crash on macOS)
