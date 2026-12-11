#!/usr/bin/env python3
"""
generate_sound_v20.py
Semantic Dada Sonifier — v20 (Big Ball, Mixer sliders, live input, TTS routed through pyo)

Features:
 - Pygame 1000x800 window (big free-floating ball)
 - Live text entry (type in the window, Enter to submit)
 - 4 sliders: DRONE, SEMANTIC, PROCESS, VOICE
 - Voice synthesis with pyttsx3 -> saved WAV -> SfPlayer -> effects chain
 - TTS triggered after semantic analysis; runs in background thread
 - Ollama integration optional (if installed)
 - Safety caps, logging, and smooth SigTo slider transitions
"""

import os
import sys
import time
import math
import random
import re
import threading
import tempfile
import subprocess
import wave
import contextlib
import shutil
from datetime import datetime

# ensure virtualenv active; user should activate manually
# import audio and gui libraries
os.environ.setdefault("PYO_GUI_WX", "0")   # pyo's own GUI is not used: skip the WxPython warning
try:
    import io
    with contextlib.redirect_stdout(io.StringIO()):   # hide pyo's "no WxPython/Tkinter" notice
        import pyo as _pyo_quiet_import
    from pyo import Sig, Server, pa_list_devices, pa_get_default_output, SigTo, Sine, Biquad, Noise, Mix, SfPlayer, Pan, Delay, Freeverb, Fader, FM, SuperSaw, Blit, sndinfo, Harmonizer, Disto, LFO
except Exception as e:
    # Provide actionable instructions instead of a raw traceback
    print("pyo import failed:", e)
    print("\nTo enable the full Semantic Dada Sonifier audio engine, install pyo in the current Python env.")
    print("If you are using the local venv (recommended):")
    print("  1) Install system libs (Ubuntu):")
    print("     sudo apt-get update && sudo apt-get install -y \\")
    print("       build-essential python3-dev libasound2-dev libjack-jackd2-dev \\")
    print("       portaudio19-dev libportaudio2 libportaudiocpp0 liblo-dev \\")
    print("       libsndfile1-dev libsamplerate0-dev libfftw3-dev libavcodec-dev \\")
    print("       libavformat-dev libavutil-dev libswscale-dev")
    print("  2) Activate your venv and pip-install pyo:")
    print("     source venv/bin/activate  # or your env\n     pip install pyo")
    print("Alternatively (system Python): sudo apt-get install python3-pyo (note: not visible in venv unless created with --system-site-packages).\n")
    import sys as _sys
    _sys.exit(1)

try:
    import pygame
except Exception as e:
    print("pygame import failed:", e)
    raise

try:
    import psutil
    PSUTIL = True
except Exception:
    PSUTIL = False

# -------------------------
# Logging helper (must be defined BEFORE imports that use it)
# -------------------------
LOGFILE = "sound_v21.log"
def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}")
    try:
        with open(LOGFILE, "a") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass

log("Starting Semantic Dada Sonifier v21")

# Local language model: any OpenAI-compatible server (LM Studio, Ollama, ...).
# Model-independent: whatever model the machine has loaded is used and sonified.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import llm_backend
OLLAMA_AVAILABLE = llm_backend.available()   # name kept for compatibility: "an LLM is reachable"
LLM_TALK_MODEL = llm_backend.pick_model("talk") or ""
log(f"LLM: {llm_backend.describe()}")
if not OLLAMA_AVAILABLE:
    log("✗ No local LLM server reachable - using heuristics only (start LM Studio's server or Ollama)")

# A stable number derived from the model name: each machine/model gets its own colour
import hashlib
MODEL_SEED = int(hashlib.md5(LLM_TALK_MODEL.encode("utf-8")).hexdigest(), 16) if LLM_TALK_MODEL else random.randint(0, 10**9)

# CODELLAMA STAGE 2: Intelligent sound design (takes 10-30s but worth it!)
# Set DADA_STAGE2=1 to let the code model design extra synths for every input
CODELLAMA_ENABLED = os.environ.get("DADA_STAGE2", "0") == "1"
log(f"CodeLlama Stage 2: {'ENABLED (slow but intelligent)' if CODELLAMA_ENABLED else 'DISABLED (faster response)'}")

# CHORD GENERATION: Toggle LLM response sonification (can cause buffer underruns)
# Set to False to disable chord generation and eliminate underrun "beat"
ENABLE_RESPONSE_CHORDS = True  # ENABLED - LLM responses generate sound (may have minor audio artifacts)
# SPEAK INPUT: say what the user typed, right away, in its own voice (button "Speak input")
SPEAK_INPUT = os.environ.get("DADA_SPEAK_INPUT", "1") != "0"
# Voice effect amount: 0 = dry, 1 = default (clear), 2 = wild
VOICE_FX = float(os.environ.get("DADA_VOICE_FX", "1"))   # FX slider: 0 dry .. 2 wild
LLM_BUSY = {"n": 0, "since": 0.0}   # model requests running now (for the violet ring)

class _llm_busy:
    """with _llm_busy(): ... marks the time the model is working."""
    def __enter__(self):
        if LLM_BUSY["n"] == 0:
            LLM_BUSY["since"] = time.time()
        LLM_BUSY["n"] += 1
    def __exit__(self, *exc):
        LLM_BUSY["n"] = max(0, LLM_BUSY["n"] - 1)
        return False

VOICES_SPEAKING = [0]   # how many spoken voices play right now (for the blue ring)
LAST_FX = [[]]   # effects the last spoken phrase switched on (shown next to the FX slider)
tts_lock = threading.Lock()   # one speech rendering at a time (user voice + model voice)
log(f"Response Chord Generation: {'ENABLED' if ENABLE_RESPONSE_CHORDS else 'DISABLED (no underruns)'}")
# TTS: Enable lightweight pyttsx3 for Ollama responses only (whisper mode)
COQUI_TTS = False

class _MacSayEngine:
    """macOS stand-in for pyttsx3, built on the system `say` command.

    pyttsx3 on macOS writes empty WAV files when called from a background
    thread (which is how the sonifier uses it). `say` is thread-safe, offline,
    and has many English voices. Same methods as pyttsx3, so the rest of the
    program (voice buttons, rotation) works unchanged.
    """
    class _Voice:
        def __init__(self, name, lang):
            self.id = name; self.name = name; self.languages = [lang]

    def __init__(self):
        self._props = {"rate": 120, "volume": 1.0, "voice": None}
        self._jobs = []
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=20).stdout
        self._voices = []
        for line in out.splitlines():
            m = re.match(r"^(.+?)\s+([a-z]{2,3}_[A-Za-z0-9]+)\s+#", line)
            if m:
                self._voices.append(self._Voice(m.group(1).strip(), m.group(2)))

    def setProperty(self, key, value):
        self._props[key] = value

    def getProperty(self, key):
        return self._voices if key == "voices" else self._props.get(key)

    def save_to_file(self, text, filename):
        self._jobs.append((text, filename))

    def runAndWait(self):
        jobs, self._jobs = self._jobs, []
        for text, filename in jobs:
            cmd = ["say", "-r", str(int(self._props.get("rate") or 120)),
                   "--file-format=WAVE", "--data-format=LEI16@48000", "-o", filename]
            if self._props.get("voice"):
                cmd[1:1] = ["-v", str(self._props["voice"])]
            subprocess.run(cmd + ["--", text], capture_output=True, timeout=120)

try:
    if sys.platform == "darwin":
        tts_engine = _MacSayEngine()
    else:
        import pyttsx3
        tts_engine = pyttsx3.init()
    # Configure for whisper mode: slow rate, low volume
    tts_rate = 120  # Slower (default ~200)
    tts_engine.setProperty('rate', tts_rate)
    tts_engine.setProperty('volume', 1.0)   # Full volume for WAV file (we'll control in pyo)
    
    # Get all available voices and filter to English only
    all_voices = tts_engine.getProperty('voices')
    tts_voices = []
    
    # Filter for English voices (look for 'en' or 'english' in language/name)
    for voice in all_voices:
        voice_lang = getattr(voice, 'languages', [])
        voice_name = getattr(voice, 'name', '').lower()
        # Check if it's an English voice
        if (any('en' in str(lang).lower() for lang in voice_lang) or 
            'english' in voice_name or 'en_' in voice_name):
            tts_voices.append(voice)
    
    # If no English voices found, fall back to all voices
    if len(tts_voices) == 0:
        log("⚠️ No English voices found, using all available voices")
        tts_voices = all_voices
    
    # Start voice depends on the model name, so each machine/model has its own voice
    tts_current_voice = MODEL_SEED % len(tts_voices) if tts_voices else 0
    if len(tts_voices) > 0:
        tts_engine.setProperty('voice', tts_voices[tts_current_voice].id)
        log(f"✓ Using voice: {tts_voices[tts_current_voice].name}")
    
    PYTTSX3 = True
    _tts_kind = "macOS say" if sys.platform == "darwin" else "pyttsx3"
    log(f"✓ TTS ({_tts_kind}) enabled - {len(tts_voices)} English voices (from {len(all_voices)} total)")
except Exception as e:
    PYTTSX3 = False
    tts_voices = []
    tts_current_voice = 0
    log(f"✗ pyttsx3 not available: {e}")
print(f"TTS: {'{0} English voices'.format(len(tts_voices)) if PYTTSX3 else 'disabled'}", flush=True)

# -------------------------
# LANGUAGES: the dropdown picks the language the model answers in, and the voices.
# The macOS voices are built in (no download, almost no CPU).
# -------------------------
LANG_NAMES = {"en": "English", "de": "Deutsch", "fr": "Français", "es": "Español",
              "it": "Italiano", "pt": "Português", "nl": "Nederlands", "sv": "Svenska",
              "fi": "Suomi", "pl": "Polski", "tr": "Türkçe", "ru": "Russian",
              "ja": "Japanese", "zh": "Chinese", "ko": "Korean", "mix": "Mix (random)"}
LANG_FOR_PROMPT = {"de": "German", "fr": "French", "es": "Spanish", "it": "Italian",
                   "pt": "Portuguese", "nl": "Dutch", "sv": "Swedish", "fi": "Finnish",
                   "pl": "Polish", "tr": "Turkish", "ru": "Russian", "ja": "Japanese",
                   "zh": "Chinese", "ko": "Korean"}
# The novelty voices SING any text (with English pronunciation): part of every language
SINGERS = ["Good News", "Bad News", "Cellos", "Organ", "Bells"]
_english_voices = list(tts_voices)
voices_by_lang = {}
for _v in (all_voices if PYTTSX3 else []):
    _code = str((getattr(_v, "languages", None) or ["??"])[0])[:2].lower()
    voices_by_lang.setdefault(_code, []).append(_v)
_singer_voices = [v for v in _english_voices if v.name in SINGERS]
LANGUAGES = [c for c in LANG_NAMES if c in voices_by_lang] + ["mix"]
CURRENT_LANG = [os.environ.get("DADA_LANG", "en")]
if CURRENT_LANG[0] not in LANGUAGES:
    CURRENT_LANG[0] = "en"

def voices_for(lang):
    if lang == "en" or lang not in voices_by_lang:
        return list(_english_voices)
    return voices_by_lang[lang] + _singer_voices

def set_language(lang):
    """Switch the reply voices (and the model's answer language)."""
    global tts_current_voice
    CURRENT_LANG[0] = lang
    if lang != "mix":
        tts_voices[:] = voices_for(lang)
        tts_current_voice = MODEL_SEED % len(tts_voices) if tts_voices else 0
    log(f"[LANG] {LANG_NAMES.get(lang, lang)} - {len(tts_voices)} voices")

def reply_language():
    """The language for the next answer ('mix' picks one at random each time)."""
    if CURRENT_LANG[0] == "mix":
        return random.choice([c for c in LANGUAGES if c != "mix"])
    return CURRENT_LANG[0]

def voice_for_reply(lang):
    """In mix mode: a random voice of that language (or a singer); else the rotation."""
    if CURRENT_LANG[0] == "mix":
        return random.choice(voices_for(lang)).id
    return None

if CURRENT_LANG[0] != "en":
    set_language(CURRENT_LANG[0])

# -------------------------
# Boot pyo server (must be before creating audio objects)
# -------------------------
def boot_server_try():
    # Try multiple backends and output devices
    # System is running PipeWire; enumerate PortAudio devices to aid selection.
    s = None
    try:
        devs = pa_list_devices()
        try:
            default_idx = pa_get_default_output()
        except Exception:
            default_idx = None
        log(f"PortAudio devices: {devs} (default_idx={default_idx})")
    except Exception:
        devs = []
        default_idx = None
    # Massive buffer + high latency = pre-buffered audio that survives CPU spikes
    # (override with DADA_BUFSIZE, e.g. 2048 for less latency)
    server_kwargs = {"sr": 48000, "buffersize": int(os.environ.get("DADA_BUFSIZE", "8192"))}
    # Optional: DADA_AUDIO_DEVICE=<PortAudio index> picks a specific output (e.g. an audio interface)
    env_dev = os.environ.get("DADA_AUDIO_DEVICE")
    env_dev = int(env_dev) if env_dev and env_dev.isdigit() else None
    if sys.platform == "darwin":
        # macOS: PortAudio with the system default output (follows the Sound settings).
        # pyo's own "coreaudio" backend crashes intermittently on Apple Silicon, so it is last.
        attempts = [
            ("portaudio", env_dev, 2),
            ("coreaudio", None, 2),
            ("offline", None, 2),
        ]
    else:
        # Linux workstation (PipeWire/ALSA): Device 9 is HDMI, 13 is pulse, 17 is dmix
        attempts = [
            ("portaudio", env_dev if env_dev is not None else 13, 2),  # pulse (speakers), stereo
            ("portaudio", 17, 2),                # Try dmix device, stereo
            ("portaudio", 9, 2),                 # Try HDMI as fallback
            ("alsa", "default", 2),             # ALSA default stereo
            ("alsa", "default", 1),             # ALSA default mono
            ("offline", None, 2),                # Offline mode as last resort (no audio)
        ]

    for backend, device, nchnls in attempts:
        try:
            # Add sr and buffersize for better compatibility
            s = Server(audio=backend, nchnls=nchnls, duplex=0, **server_kwargs)
            # The sonifier uses no MIDI. Initialising it (PortMidi -> CoreMIDI)
            # crashes the whole program on current macOS, so switch it off.
            s.deactivateMidi()
            # device: int for PortAudio index, or string for ALSA name
            if device is not None:
                try:
                    s.setOutputDevice(device)
                    log(f"setOutputDevice({device}) succeeded for {backend}")
                except Exception as e:
                    log(f"setOutputDevice({device}) failed: {e}")
            s.boot()
            # Check if server actually booted
            if not s.getIsBooted():
                log(f"{backend} (device={device}, nchnls={nchnls}) failed to boot (getIsBooted=False)")
                try:
                    s.shutdown()
                except:
                    pass
                s = None
                continue
            s.start()
            log(f"Server booted and started with {backend} (device={device}, nchnls={nchnls})")
            break
        except Exception as e:
            log(f"{backend} (device={device}, nchnls={nchnls}) boot failed: {e}")
            if s:
                try:
                    s.shutdown()
                except:
                    pass
            s = None
    
    if s is None or not s.getIsBooted():
        log("WARNING: All audio backends failed. Trying offline mode for debugging.")
        try:
            s = Server(audio="offline", nchnls=2, duplex=0)
            s.boot()
            s.start()
            log("Server running in OFFLINE mode (no audio output)")
        except Exception as e:
            raise RuntimeError(f"Failed to boot pyo Server with any backend (even offline): {e}")
    
    # Log some server info for diagnostics
    try:
        log(f"Audio backend={s.getAudio()} sr={s.getSamplingRate()} buf={s.getBufferSize()}")
    except Exception:
        pass
    return s

print("About to call boot_server_try()...", flush=True)
s = boot_server_try()
try:
    # Try different methods to get audio backend info
    if hasattr(s, 'getAudio'):
        AUDIO_BACKEND = s.getAudio()
    elif hasattr(s, 'audio'):
        AUDIO_BACKEND = s.audio
    else:
        AUDIO_BACKEND = "portaudio"  # Default assumption based on boot logs
    log(f"✓ Audio backend initialized: {AUDIO_BACKEND}")
except Exception as e:
    AUDIO_BACKEND = "portaudio"
    log(f"✓ Audio backend (assumed): {AUDIO_BACKEND}")
print("Server booted, sleeping 0.1s...", flush=True)

# Brief pause to ensure server is fully ready
time.sleep(0.1)
print("Sleep complete, continuing init...", flush=True)

# Initialize shared effect buses to reduce object count
print("Creating shared effect buses...", flush=True)
try:
    print("Creating SHARED_DELAY...", flush=True)
    SHARED_DELAY = Delay(Sine(0, mul=0), delay=[0.3, 0.37], feedback=0.35, maxdelay=2, mul=0.25)
    print("SHARED_DELAY created, calling .out()...", flush=True)
    SHARED_DELAY.out()
    print("SHARED_DELAY.out() complete.", flush=True)
    
    print("Creating SHARED_REVERB...", flush=True)
    SHARED_REVERB = Freeverb(Sine(0, mul=0), size=0.92, damp=0.55, bal=0.2)
    print("SHARED_REVERB created, calling .out()...", flush=True)
    SHARED_REVERB.out()
    print("SHARED_REVERB.out() complete.", flush=True)
    
    log("✓ Shared effect buses initialized")
except Exception as e:
    log(f"❌ ERROR creating shared effects: {e}")
    import traceback
    traceback.print_exc()
    # Create dummy placeholders to avoid None errors
    SHARED_DELAY = None
    SHARED_REVERB = None

# Recording will be started manually via button
from datetime import datetime
import os
os.makedirs("recordings", exist_ok=True)
log(f"✓ Recording ready (press REC button to start)")

# Quick audio self-test: short beep so we know output works
def _audio_beep():
    try:
        log("[BEEP] Starting beep test...")
        _env = Fader(fadein=0.01, fadeout=0.2, dur=0.6).play()
        sine = Sine(freq=660, mul=0.5 * _env).out()  # Much louder and bypassing MASTER_MUL for testing
        _active.append({"voices":[sine], "env": _env, "end_time": time.time()+1.0})
        log(f"[BEEP] ✓ Beep triggered! Volume=0.5, duration=0.6s, freq=660Hz")
    except Exception as e:
        log(f"[BEEP] ✗ Beep failed: {e}")


# -------------------------
# Global controls (SigTo for smooth transitions)
# -------------------------
# SLIDER RANGE: 0-1.5x (max slider position = 1.5x volume)
SLIDER_MAX = 1.5

print("Creating mixer SigTo controls...", flush=True)
try:
    print("Creating MASTER_MUL...", flush=True)
    MASTER_MUL = SigTo(value=0.6, time=0.05, init=0.6)    # Lower master to prevent clipping when all layers play
    print("✓ MASTER_MUL created", flush=True)
    
    print("Creating DRONE_MUL...", flush=True)
    DRONE_MUL = SigTo(value=1.0, time=0.3, init=1.0)      # Start at 1.0 (middle of 0-1.5 range)
    print("✓ DRONE_MUL created", flush=True)
    
    print("Creating SEMANTIC_MUL...", flush=True)
    SEMANTIC_MUL = SigTo(value=1.0, time=0.3, init=1.0)   # Start at 1.0
    print("✓ SEMANTIC_MUL created", flush=True)
    
    print("Creating PROCESS_MUL...", flush=True)
    PROCESS_MUL = SigTo(value=1.0, time=0.3, init=1.0)    # Start at 1.0
    print("✓ PROCESS_MUL created", flush=True)
    
    print("Creating VOICE_MUL...", flush=True)
    VOICE_MUL = SigTo(value=1.0, time=0.3, init=1.0)      # Start at 1.0
    print("✓ VOICE_MUL created", flush=True)
    
    log("✓ Mixer controls initialized")
    print("✓ All mixer SigTo controls created successfully!", flush=True)
except Exception as e:
    log(f"❌ ERROR creating mixer controls: {e}")
    print(f"❌ ERROR: {e}", flush=True)
    import traceback
    traceback.print_exc()
    raise

print("Setting up constants and dictionaries...", flush=True)

# SHARED EFFECT BUSES - reduces object count dramatically!
# All sounds route through these shared effects instead of creating individual ones
# (Created after server boot at lines 241-242)

# safety - INCREASED for true polyphony (chords + LLM response + background)
MAX_ACTIVE_GROUPS = 12  # Allow more simultaneous sound groups
_active = []

letters_to_midi = {chr(i+97): 60 + i for i in range(26)}
HARD_LETTERS = set("tkpdqrg")
PERC_WORDS = set(["beat","kick","slap","drum","drums","rock","snare","bass","clap","tom"])
POLY_TRIGGERS = set(["mix","blend","combine","together","poly","melt"])

print("Seeding random number generator...", flush=True)
random.seed()
print("Defining make_lively_cluster function...", flush=True)

# -------------------------
# Background drone: multiple lively clusters, each multiplied by DRONE_MUL*MASTER_MUL
# -------------------------
def make_lively_cluster(base_freq, mul_scale=0.01):
    parts = []
    fib_ratios = [0.618, 1.0, 1.618, 2.618, 4.236]
    num_osc = random.randint(6, 10)
    for i in range(1, num_osc+1):
        det = random.uniform(0.96,1.04) * (1 + i*0.0035)
        freq = base_freq * (i + random.uniform(0.3, 1.2)) * det
        osc = Sine(freq=freq, mul=mul_scale/(i+random.uniform(0.5,2.0)))
        # Amplitude LFO with random phase
        lfo_rate = random.uniform(0.001, 0.09) * random.choice(fib_ratios)
        lfo_depth = random.uniform(0.001, 0.09) * random.choice(fib_ratios)
        lfo_phase = random.uniform(0, 2*math.pi)
        lfo = Sine(freq=lfo_rate, phase=lfo_phase, mul=lfo_depth, add=1.0)
        # Pan LFO with random phase
        pan_lfo_rate = random.uniform(0.0007, 0.07) * random.choice(fib_ratios)
        pan_lfo_depth = random.uniform(0.3, 1.0)
        pan_lfo_phase = random.uniform(0, 2*math.pi)
        pan_lfo = Sine(freq=pan_lfo_rate, phase=pan_lfo_phase, mul=pan_lfo_depth, add=random.uniform(0.0,1.0))
        # Clamp pan to [0,1]
        pan_mod = lambda x: max(0.0, min(1.0, x))
        panned = Pan(osc * lfo, pan=pan_mod(pan_lfo))
        parts.append(panned)
    # Add a filtered noise sweep with slow random modulation
    bp = Biquad(Noise(mul=mul_scale*1.2), freq=base_freq * random.uniform(1.5,2.8), q=random.uniform(0.8,2.2))
    sweep_rate = random.uniform(0.002, 0.03) * random.choice(fib_ratios)
    sweep = Sine(freq=sweep_rate, mul=base_freq*random.uniform(0.1,0.25), add=base_freq)
    bp = Biquad(bp, freq=sweep, q=1.2)
    # Mix all parts to stereo robustly
    return Mix(parts, voices=2) + bp

log("[INIT] Creating background layers...")
bg_layers = {}
bg_outputs = {}
bg_drone = None
bg_output = None

# CREATE BACKGROUND DRONE IMMEDIATELY - more interesting varied texture
log("[INIT] Creating varied background drone...")
_drone_started = True

# Create VARIED background drone with randomization
fade_env = Fader(fadein=20.0, fadeout=0.1, dur=999999).play()

# Multiple detuned oscillators with random ratios for MORE PRESENCE
# GLOBAL STATE for drone evolution
drone_base_freq = 38.0 + (MODEL_SEED % 1000) / 100.0  # 38-48 Hz, chosen by the model's name
drone_oscillators = []
drone_lfos = []
drone_sigs = []  # SigTo objects for smooth frequency transitions

for i in range(7):  # 7 oscillators for richer industrial texture
    # Random harmonic relationships
    ratio = random.choice([1.0, 1.5, 2.0, 0.5, 1.618, 2.618, 3.0])  # Musical + golden ratios
    freq = drone_base_freq * ratio * random.uniform(0.97, 1.03)  # More detuning for thickness
    mul = random.uniform(0.04, 0.08) / (i + 1)  # Reduced to prevent clipping - industrial hum
    
    # Create SigTo for smooth frequency transitions
    freq_sig = SigTo(value=freq, time=8.0, init=freq)  # 8 second glide
    drone_sigs.append(freq_sig)
    
    # Random LFO for each oscillator - industrial movement (also stored for evolution)
    lfo_freq = random.uniform(0.008, 0.06)
    lfo_sig = SigTo(value=lfo_freq, time=8.0, init=lfo_freq)  # Smooth LFO speed changes
    lfo = Sine(freq=lfo_sig, mul=random.uniform(0.02, 0.05), add=1.0)
    drone_lfos.append(lfo_sig)
    
    osc = Sine(freq=freq_sig, mul=mul) * lfo
    drone_oscillators.append(osc)

# Add subtle filtered noise for "air conditioning" texture
noise_bp = Biquad(Noise(mul=0.02), freq=drone_base_freq * 2.5, q=1.5)  # Reduced noise volume
drone_oscillators.append(noise_bp)

# Mix with stereo spreading
mixed = Mix(drone_oscillators, voices=2) * fade_env
bg_drone = Pan(mixed, pan=random.uniform(0.3, 0.7))
bg_output = (bg_drone * DRONE_MUL * MASTER_MUL).out()
log(f"[DRONE] Varied background drone started (base={drone_base_freq:.1f}Hz, 7 oscillators)")

# Trigger a short beep to verify audio path on startup
_audio_beep()

current_scene = "minimal"

def evolve_drone():
    """Evolve the background drone - shift pitch and LFO speeds for next level feeling"""
    global drone_base_freq
    
    # Gradually shift base frequency (small steps up or down, creating evolution)
    pitch_shift = random.choice([-0.5, -0.3, 0.3, 0.5, 0.7])  # Semitone-ish steps
    drone_base_freq *= (2.0 ** (pitch_shift / 12.0))  # Musical interval
    
    # Keep frequency in reasonable range
    drone_base_freq = max(35.0, min(55.0, drone_base_freq))
    
    # Update each oscillator's frequency smoothly
    for i, freq_sig in enumerate(drone_sigs):
        ratio = random.choice([1.0, 1.5, 2.0, 0.5, 1.618, 2.618, 3.0])
        new_freq = drone_base_freq * ratio * random.uniform(0.97, 1.03)
        freq_sig.time = 8.0  # 8 second smooth transition
        freq_sig.value = new_freq
    
    # Evolve LFO speeds (faster or slower wobble)
    for lfo_sig in drone_lfos:
        speed_change = random.uniform(0.8, 1.2)  # Subtle speed variation
        new_lfo_freq = lfo_sig.value * speed_change
        new_lfo_freq = max(0.005, min(0.08, new_lfo_freq))  # Keep in range
        lfo_sig.time = 8.0
        lfo_sig.value = new_lfo_freq
    
    log(f"[DRONE] Evolved to next level (base={drone_base_freq:.1f}Hz, shift={pitch_shift:+.1f} semi)")

def start_background_drone():
    """Drone already started - this is for compatibility"""
    log("[DRONE] Already running")

def morph_to_scene(target, strength=0.9, time_sec=2.0):
    global current_scene
    log(f"Morph scene -> {target}")
    current_scene = target
    start_background_drone()  # Ensure drone is started on scene change
    # set general drone multiplier according to scene as simple heuristic
    if target == "minimal": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.55)
    elif target == "sea": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.85)
    elif target == "forest": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.72)
    elif target == "industrial": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.9)

# -------------------------
# Helper functions: pruning, midi->freq
# -------------------------
# Shared echo/reverb bus. It used to be extended with every chord
# (input = input + out) and never shrank: after a few hundred chords the
# audio engine could not keep up and crackled. Now it only carries chords
# that are still sounding.
_fx_sends = []                  # [(pyo out object, end_time)]
_fx_lock = threading.Lock()
_fx_bus = [None]                # keeps the current Mix alive

def _update_fx_bus(force=False):
    if SHARED_DELAY is None or SHARED_REVERB is None:
        return
    with _fx_lock:
        now = time.time()
        alive = [(o, t) for o, t in _fx_sends if t > now]
        if not force and len(alive) == len(_fx_sends):
            return                              # nothing changed
        _fx_sends[:] = alive
        src = Mix([o for o, _ in alive], voices=2) if alive else Sig(0)
        SHARED_DELAY.setInput(src, fadetime=0.05)
        SHARED_REVERB.setInput(src, fadetime=0.05)
        _fx_bus[0] = src

def prune_active():
    now = time.time()
    keep = []
    for g in _active:
        if g.get("end_time", 0) > now:
            keep.append(g)
        else:
            try:
                if g.get("env"):
                    g["env"].stop()
            except Exception:
                pass
    _active[:] = keep
    _update_fx_bus()

def ensure_capacity():
    if len(_active) > MAX_ACTIVE_GROUPS:
        excess = len(_active) - MAX_ACTIVE_GROUPS
        log(f"Pruning {excess} groups")
        for _ in range(excess):
            try:
                old = _active.pop(0)
                if old.get("env"):
                    old["env"].stop()
            except Exception:
                pass

def midi_to_freq_with_cents(midi, cents=0.0):
    base = 440.0 * (2 ** ((midi - 69) / 12.0))
    return max(20.0, base * (2 ** (cents / 1200.0)))

# -------------------------
# Percussion engine
# -------------------------
def play_percussive_hit(kind="kick", pan=None, loud=0.12):
    env = Fader(fadein=0.001, fadeout=0.12, dur=0.14).play()
    if kind in ("kick","bass","boom"):
        sine = Sine(freq=random.uniform(42,80), mul=loud) * env
        noise = Biquad(Noise(mul=loud*0.5), freq=random.uniform(120,320), q=0.6) * env * 0.6
        src = (sine + noise) * SEMANTIC_MUL * MASTER_MUL
    elif kind in ("snare","clap"):
        noise = Biquad(Noise(mul=loud*0.9), freq=random.uniform(2000,4500), q=0.7) * env
        ton = Sine(freq=random.uniform(200,420), mul=loud*0.18) * env
        src = (noise + ton) * SEMANTIC_MUL * MASTER_MUL
    else:
        src = FM(carrier=random.uniform(120,520), ratio=random.uniform(1.5,3.0), index=random.uniform(2,6), mul=loud) * env * SEMANTIC_MUL * MASTER_MUL
    if pan is None: pan = random.random()
    Pan(src, pan=pan).out()
    _active.append({"voices":[src], "env": env, "end_time": time.time()+1.0, "layer": "sem"})

def percussive_sequence(word):
    reps = max(2, min(6, int(len(word)/2)))
    kinds = ["kick","snare","clap","tom","slap"]
    for _ in range(reps):
        play_percussive_hit(kind=random.choice(kinds), pan=random.random(), loud=random.uniform(0.06,0.16))
        time.sleep(0.06 + random.random()*0.12)

# -------------------------
# Chord builder & semantic layer
# -------------------------
def choose_intervals():
    """Return chord intervals - LIMITED to 3-4 notes for polyphony control"""
    r = random.random()
    if r < 0.35: return [0,4,7]        # major triad (3 notes)
    if r < 0.65: return [0,3,7]        # minor triad (3 notes)
    if r < 0.85: return [0,4,7,11]     # maj7 (4 notes)
    return [0,3,7,10]                  # min7 (4 notes)

def build_and_play_chord(word, color="neutral", octave_hint=0, micro=False, tempo_scale=1.0, layer=None):
    """layer: SEMANTIC_MUL for your words (default), PROCESS_MUL for the model's words."""
    layer = SEMANTIC_MUL if layer is None else layer
    prune_active(); ensure_capacity()
    
    # FULL POLYPHONIC VERSION WITH EFFECTS - restored for rich sound
    base_notes = [letters_to_midi.get(c) for c in word.lower() if c in letters_to_midi]
    if not base_notes:
        base_notes = [random.randint(48,72)]
    root_midi = random.choice(base_notes) + 12*( -1 + octave_hint )
    intervals = choose_intervals()
    chord = []
    for iv in intervals:
        midi = root_midi + iv
        cents = random.uniform(-6,6) if micro else 0.0
        chord.append((midi, cents))
    # LONGER DURATION: increased multiplier from 0.45 to 0.8 for longer chords
    base_dur = max(2.0, min(len(word)*0.8, 15.0))
    dur = base_dur / tempo_scale
    bright = max(0.0, min(1.0, (len(word) - 3) / 7.0))     # 3 letters -> 0, 10+ -> 1
    env = Fader(fadein=0.12 + 0.6 * (1 - bright), fadeout=dur*0.45, dur=dur).play()  # soft words swell in
    glide = max(0.5, dur*0.22)
    voices = []
    
    # WORD LENGTH -> TIMBRE: short words are soft (pads, slow attack),
    # long words get brighter and more bell-like (FM bells, plucks).
    #          pluck          pad                  noise  bell             bass  supersaw
    weights = [0.6 * bright, 1.4 * (1 - bright) + 0.2, 0.5, 1.2 * bright ** 2, 0.5, 0.2 + 0.4 * bright]
    for midi_val, cents in chord[:4]:  # Limit to 4 notes to prevent overload
        freq = midi_to_freq_with_cents(midi_val, cents)
        sig = SigTo(value=freq, time=glide, init=freq)
        kind = random.choices(range(6), weights=weights)[0]
        if kind == 0:
            # 1. Plucky string - more harmonics for longer words
            pluck = Blit(freq=sig*random.uniform(0.99,1.01), harms=3 + int(9 * bright), mul=0.04)
            pad = Sine(freq=sig*0.5, mul=0.02)
            src = (pluck + pad) * env * layer * MASTER_MUL
        elif kind == 1:
            # 2. Soft pad - smooth sustain
            s1 = Sine(freq=sig, mul=0.025)
            s2 = Sine(freq=sig*1.01, mul=0.025)  # Slight detune for width
            src = (s1 + s2) * env * layer * MASTER_MUL
        elif kind == 2:
            # 3. Filtered noise texture - atmospheric
            n1 = Biquad(Noise(mul=0.04), freq=sig*random.uniform(1.5,3.0), q=2.5)
            src = n1 * env * layer * MASTER_MUL
        elif kind == 3:
            # 4. FM bell - the longer the word, the more metallic
            src = FM(carrier=sig, ratio=random.uniform(2.1,3.8), index=1.5 + 6.0 * bright, mul=0.04) * env * layer * MASTER_MUL
        elif kind == 4:
            # 5. Dark FM bass - growling only for long words
            src = FM(carrier=sig*0.5, ratio=random.uniform(0.5,1.5), index=1.0 + 3.5 * bright, mul=0.05) * env * layer * MASTER_MUL
        else:
            # 6. Detuned supersaw - thick analog
            src = SuperSaw(freq=sig, detune=random.uniform(0.15,0.45), bal=0.3 + 0.3 * bright, mul=0.035) * env * layer * MASTER_MUL
        panpos = random.random()
        out = Pan(src, pan=panpos).out()
        # Send to the SHARED echo/reverb (only while the chord sounds, see _update_fx_bus)
        _fx_sends.append((out, time.time() + dur + 1.0))
        voices.append({"src": src, "out": out})
    
    _active.append({"voices": voices, "env": env, "end_time": time.time()+dur+1.0,
                    "layer": "proc" if layer is PROCESS_MUL else "sem"})
    _update_fx_bus(force=True)
    log(f"PLAY word='{word}' dur={dur:.2f} root={root_midi} micro={micro} (full polyphonic)")
    # NO SLEEP - allow polyphonic layering!

# -------------------------
# Ollama SOUND GENERATION - parse and execute sound commands!
# -------------------------
def execute_sound_commands(text):
    """Parse Ollama response for SOUND: commands and generate them"""
    import re
    # Find all SOUND: commands
    sound_commands = re.findall(r'SOUND:\s*([^\n]+)', text, re.IGNORECASE)
    
    if not sound_commands:
        log("[OLLAMA-SOUND] No sound commands found")
        return
    
    log(f"[OLLAMA-SOUND] Found {len(sound_commands)} sound commands!")
    
    for cmd in sound_commands:
        cmd = cmd.strip().lower()
        log(f"[OLLAMA-SOUND] Executing: {cmd}")
        
        # Parse frequency if mentioned
        freq_match = re.search(r'(\d+)\s*hz', cmd)
        base_freq = float(freq_match.group(1)) if freq_match else 220.0
        
        # Parse duration if mentioned
        dur = 2.0
        if 'short' in cmd or 'quick' in cmd:
            dur = 0.5
        elif 'long' in cmd or 'sustained' in cmd:
            dur = 4.0
        
        # Generate sound based on description
        env = Fader(fadein=0.1, fadeout=dur*0.4, dur=dur).play()
        
        # Instrument/timbre selection - REDUCED VOLUMES to prevent clipping
        if 'trumpet' in cmd or 'brass' in cmd or 'horn' in cmd:
            # Bright, harmonically rich
            src = Blit(freq=base_freq, harms=10, mul=0.08) * env
        elif 'bell' in cmd or 'chime' in cmd or 'shimmer' in cmd:
            # Bright FM with decay
            src = FM(carrier=base_freq, ratio=3.5, index=8, mul=0.06) * env
        elif 'bass' in cmd or 'deep' in cmd or 'low' in cmd or 'rumble' in cmd:
            # Sub bass with slight detune
            src = SuperSaw(freq=base_freq*0.5, detune=0.05, bal=0.5, mul=0.1) * env
        elif 'rain' in cmd or 'patter' in cmd or 'drops' in cmd:
            # Filtered noise bursts
            src = Biquad(Noise(mul=0.04), freq=base_freq*2, q=2.0) * env
        elif 'string' in cmd or 'violin' in cmd or 'bow' in cmd:
            # Warm saw with slow attack
            src = SuperSaw(freq=base_freq, detune=0.15, bal=0.6, mul=0.05) * env
        elif 'flute' in cmd or 'wind' in cmd or 'airy' in cmd:
            # Sine with filtered noise
            s = Sine(freq=base_freq, mul=0.04)
            n = Biquad(Noise(mul=0.015), freq=base_freq*3, q=1.5)
            src = (s + n) * env
        elif 'drum' in cmd or 'kick' in cmd or 'percuss' in cmd:
            # Short FM sweep downward
            sweep = SigTo(value=base_freq*0.3, time=0.1, init=base_freq*2)
            src = FM(carrier=sweep, ratio=0.5, index=6, mul=0.12) * env
        else:
            # Default: warm sine
            src = Sine(freq=base_freq, mul=0.06) * env
        
        # Apply effects to the source BEFORE output (prevents clicks)
        dly = Delay(src, delay=random.uniform(0.3, 0.6), feedback=0.3, mul=0.6)
        rev = Freeverb(src + dly, size=0.85, damp=0.6, bal=0.4, mul=0.8)
        
        # Mix with effects and apply mixer control
        mixed = (src + dly + rev) * PROCESS_MUL * MASTER_MUL
        
        # Spatialize final output
        pan = Pan(mixed, pan=random.uniform(0.3, 0.7))
        pan.out()
        
        _active.append({"voices": [src, dly, rev, pan], "env": env, "end_time": time.time()+dur+1.5,
                        "layer": "proc"})
        
        time.sleep(0.25)  # Moderate pause between sounds
    
    log(f"[OLLAMA-SOUND] ✓ Generated {len(sound_commands)} sounds!")

# -------------------------
# Model (LLM) sonification - SELECTED WORDS to prevent overload
# -------------------------
def sonify_model_response(resp_text):
    """Sonify LLM response as chords (can be disabled to prevent underruns)"""
    if not resp_text:
        return
    
    # Check if chord generation is enabled
    if not ENABLE_RESPONSE_CHORDS:
        log(f"MODEL_SONIFY: Skipped (chord generation disabled)")
        return
    
    # Extract words from LLM response
    words = [w.strip() for w in resp_text.replace("?","").replace("!","").replace(",","").split() if w.strip() and len(w.strip()) > 2]
    log(f"MODEL_SONIFY: {len(words)} words from LLM response")
    
    # LIMIT: Only sonify every 8th word to prevent audio buffer underruns
    selected_words = words[::8]  # Every 8th word - minimal CPU load, prevents ticking/underruns
    log(f"MODEL_SONIFY: Sonifying {len(selected_words)} selected words (every 8th)")
    
    # Sonify selected words as chords with longer pauses
    for i, word in enumerate(selected_words):
        # Vary the octave for the LLM words
        octave_hint = -1  # One octave lower than user input
        color = "neutral"
        
        # Build and play chord for this word (will layer)
        build_and_play_chord(word, color=color, octave_hint=octave_hint, micro=False, tempo_scale=1.3,
                             layer=PROCESS_MUL)
        
        # Very long delay between words to prevent buffer underruns and ticking
        time.sleep(1.2)  # Increased from 0.8s - gives plenty of time for audio processing

# -------------------------
# TTS: Coqui (preferred) or pyttsx3 -> wav -> SfPlayer -> effects
# -------------------------

# Global Coqui model (lazy init)
_coqui_model = None

def get_coqui_model():
    return None  # Coqui TTS disabled

def synthesize_tts_to_wav(text, filename, rate=150, voice_idx=None):
    """Generate TTS with rotating voices for variety"""
    global tts_current_voice
    
    if not PYTTSX3:
        log(f"[TTS] pyttsx3 not available")
        return False
    
    try:
        # Rotate through voices if not specified
        if voice_idx is None and len(tts_voices) > 0:
            voice_idx = tts_voices[tts_current_voice].id
            voice_name = tts_voices[tts_current_voice].name
            # Cycle to next voice for next time
            tts_current_voice = (tts_current_voice + 1) % len(tts_voices)
            log(f"[TTS] Using voice {tts_current_voice}/{len(tts_voices)}: {voice_name}")
        
        with tts_lock:   # the engine is shared by the user's voice and the model's voice
            tts_engine.setProperty('rate', rate)
            tts_engine.setProperty('volume', 0.7)  # Slightly lower for reverb headroom

            if voice_idx is not None:
                tts_engine.setProperty('voice', voice_idx)

            tts_engine.save_to_file(text, filename)
            tts_engine.runAndWait()

        # Verify file was created
        if os.path.exists(filename):
            log(f"[TTS] ✓ Saved to {filename}")
            return True
        else:
            log(f"[TTS] ✗ File not created: {filename}")
            return False
    except Exception as e:
        log(f"[TTS] ✗ Error: {e}")
        return False

def _pick_input_voice():
    """A fixed voice for the user's own words, different from the model's rotation.
    Override with DADA_INPUT_VOICE (a name from `say -v ?` on macOS)."""
    if not tts_voices:
        return None, ""
    wanted = [os.environ.get("DADA_INPUT_VOICE", ""), "Samantha", "Daniel", "Karen", "Moira", "Fred"]
    for name in wanted:
        if not name:
            continue
        for v in tts_voices:
            if v.name.split(" (")[0].lower() == name.lower():
                return v.id, v.name
    return tts_voices[0].id, tts_voices[0].name

INPUT_VOICE_ID, INPUT_VOICE_NAME = _pick_input_voice()

def speak_user_input(text):
    """Say what the user typed, right away (fills the wait for the model)."""
    if not (PYTTSX3 and SPEAK_INPUT and text.strip()):
        return
    try:
        fd, wav = tempfile.mkstemp(prefix="dada_input_", suffix=".wav")
        os.close(fd); os.remove(wav)
        log(f"[INPUT-VOICE] {INPUT_VOICE_NAME}: '{text[:60]}'")
        voice = INPUT_VOICE_ID
        if CURRENT_LANG[0] not in ("en", "mix"):        # a speaking (not singing) voice
            talkers = [v for v in voices_by_lang.get(CURRENT_LANG[0], []) if v.name not in SINGERS]
            if talkers:
                voice = talkers[0].id
        if synthesize_tts_to_wav(text, wav, rate=150, voice_idx=voice):
            # light reverb only: the letter effects are reserved for the model's voice
            # your own phrase gets the effects its vowels ask for (see the FX slider)
            play_tts_wav_via_pyo(wav, route_through_fx=True,
                                 text_effects=analyze_text_for_effects(text))
        if os.path.exists(wav):
            os.remove(wav)
    except Exception as e:
        log(f"✗ [INPUT-VOICE] {e}")

def analyze_text_for_effects(text):
    """Analyze entire text to determine which effects to apply (simplified)
    Returns a single effect profile for the whole sentence"""
    t = text.upper()
    letters = max(1, sum(1 for c in t if c.isalpha()))
    # A vowel switches its effect on when it is MORE frequent than in average
    # English text, so every sentence gets its own combination of effects.
    usual = {'E': 0.127, 'A': 0.082, 'O': 0.075, 'I': 0.070}
    rich = {v: t.count(v) / letters > usual[v] for v in usual}

    effects = {
        'echo': rich['E'],          # echo if E-rich
        'reverb': rich['O'],        # extra reverb if O-rich
        'vibrato': rich['A'],       # vibrato if A-rich
        'pitch_shift': rich['I'],   # pitch-shifted ghost voice if I-rich
    }
    return effects

def play_tts_wav_via_pyo(filepath, route_through_fx=True, text_effects=None):
    """Play TTS WAV file with beautiful effects - reverb and subtle delay"""
    if not os.path.exists(filepath):
        log(f"✗ [TTS] WAV file not found: {filepath}")
        return
    try:
        # Get duration from WAV file
        info = sndinfo(filepath)
        dur = info[1]  # duration in seconds
        log(f"[TTS] WAV file duration: {dur:.2f}s")
        
        fx = text_effects or {}
        LAST_FX[0] = [k for k in ('echo', 'reverb', 'vibrato', 'pitch_shift') if fx.get(k)]
        amt = VOICE_FX            # 0 = dry, 1 = default (clear), 2 = wild  (DADA_VOICE_FX)
        # A -> vibrato: gently wobble the playback speed
        speed = Sine(freq=5.5, mul=0.01 * amt, add=1.0) if fx.get('vibrato') and amt > 0 else 1.0
        # Create SfPlayer with proper volume
        sf = SfPlayer(filepath, speed=speed, loop=False, mul=0.7)

        # Route through the VOICE slider (was PROCESS by mistake, so VOICE did nothing)
        sf_mixed = sf * VOICE_MUL * MASTER_MUL
        # I -> pitch shift: add a quiet ghost voice a fifth below
        if fx.get('pitch_shift') and amt > 0:
            sf_mixed = sf_mixed + Harmonizer(sf_mixed, transpo=-7, feedback=0.0, mul=min(0.5, 0.2 * amt))

        # Effects: clear speech by default; the vowels add character
        if route_through_fx and amt > 0:
            # E -> echo: a short slap with ~2 repeats (no echo at all otherwise)
            if fx.get('echo'):
                dly = Delay(sf_mixed, delay=[0.18, 0.23], feedback=0.25, maxdelay=1,
                            mul=min(0.6, 0.2 * amt))
                voice = sf_mixed + dly
            else:
                voice = sf_mixed

            # O -> a bigger room; otherwise a small room, mostly dry
            size, bal = (0.8, 0.32) if fx.get('reverb') else (0.55, 0.18)
            rev = Freeverb(voice, size=size, damp=0.6, bal=min(0.8, bal * amt))

            # Output ONLY the reverb (contains dry+wet mix via bal parameter).
            # TTS files are mono: mix(2) sends them to both speakers, not only the left.
            out_obj = rev.mix(2).out()

            log(f"[TTS] Started playback with effects {[k for k, v in fx.items() if v]}, waiting {dur:.2f}s...")
        else:
            # Direct output if effects disabled
            out_obj = sf_mixed.mix(2).out()
            log(f"[TTS] Started playback (dry), waiting {dur:.2f}s...")
        
        # Wait for playback to finish naturally
        VOICES_SPEAKING[0] += 1
        try:
            time.sleep(dur + 0.5)  # Duration + buffer
        finally:
            VOICES_SPEAKING[0] -= 1
        sf.stop()
        log(f"[TTS] Playback finished ({dur:.2f}s)")
    except Exception as e:
        log(f"✗ [TTS] Playback error: {e}")

def tts_worker_then_play(text, route_fx=True, voice=None):
    """Generate TTS for ENTIRE sentence as one continuous stream (no word-by-word clicks!)"""
    if not PYTTSX3:
        return
    try:
        # Analyze full text for effect profile
        effects = analyze_text_for_effects(text)
        log(f"[TTS] Processing full sentence: '{text[:60]}...'")
        log(f"[TTS] Effect profile: {effects}")
        
        # Create a unique temporary WAV file for ENTIRE sentence (replies may overlap)
        fd, tts_wav = tempfile.mkstemp(prefix="dada_tts_", suffix=".wav")
        os.close(fd); os.remove(tts_wav)

        # Generate TTS for FULL SENTENCE at once, with the next voice in the rotation
        synthesize_tts_to_wav(text, tts_wav, rate=120, voice_idx=voice)
        
        # Wait for file to be fully written (check in loop with timeout)
        max_wait = 20  # 2 seconds max
        for i in range(max_wait):
            if os.path.exists(tts_wav) and os.path.getsize(tts_wav) > 0:
                break
            time.sleep(0.1)
        
        # Play entire sentence as ONE continuous stream with smooth effects
        if os.path.exists(tts_wav) and os.path.getsize(tts_wav) > 0:
            log(f"[TTS] ✓ WAV file created ({os.path.getsize(tts_wav)} bytes)")
            play_tts_wav_via_pyo(tts_wav, route_through_fx=route_fx, text_effects=effects)
        else:
            log(f"✗ [TTS] WAV file not created (waited {max_wait * 0.1}s)")
        
        # Clean up
        if os.path.exists(tts_wav):
            os.remove(tts_wav)
        
        log(f"[TTS] Finished sentence")
    except Exception as e:
        log(f"✗ [TTS] Error: {e}")

# -------------------------
# Semantics analyzer (heuristics, optionally an LLM)
# -------------------------
def keywords_from_model_text(info, content):
    """Read tone/speed/octave/scene words out of any model text (in place)."""
    content = (content or "").lower()
    if "cold" in content: info["color"]="cold"
    if "warm" in content: info["color"]="warm"
    if "industrial" in content or "metal" in content: info["color"]="metal"
    if "fast" in content: info["speed"]="fast"
    if "slow" in content: info["speed"]="slow"
    if "low" in content: info["octave"]="low"
    if "high" in content: info["octave"]="high"
    if any(w in content for w in ["sea","ocean","wave"]): info["scene"]="sea"
    if any(w in content for w in ["forest","tree","leaves"]): info["scene"]="forest"
    if any(w in content for w in ["machine","engine","factory"]): info["scene"]="industrial"
    return info

def analyze_semantics(text):
    info = {"color":"neutral","speed":None,"octave":None,"micro":False,"scene":None,"raw":""}
    t = text.lower()
    if "micro" in t or "microtonal" in t:
        info["micro"] = True
    # Separate LLM analysis call before playing is opt-in (DADA_LLM_ANALYZE=1):
    # with big or "thinking" models it would delay the first sound by 10-30 s.
    # By default the model's Stage 1 reply is scanned instead (see keywords_from_model_text).
    if OLLAMA_AVAILABLE and os.environ.get("DADA_LLM_ANALYZE") == "1":
        log(f"[LLM] Calling semantic analysis for: '{text[:50]}...'")
        r = llm_backend.chat("talk", [{"role":"user","content":f"Return short keywords for tone, speed, octave, micro yes/no, scene preference for: {text}"}],
                             max_tokens=60, timeout=30)
        if r.ok:
            info["raw"] = r.text.lower()
            log(f"[LLM] Analysis ({r.seconds:.1f}s): {info['raw'][:100]}...")
            keywords_from_model_text(info, info["raw"])
        else:
            log("✗ LLM analyze failed - using heuristics")
    # heuristics fallback if no model or empty response
    if not info["raw"]:
        if any(w in t for w in ["sea","ocean","wave"]): info["scene"]="sea"
        if any(w in t for w in ["tree","forest","leaf","leaves"]): info["scene"]="forest"
        if any(w in t for w in ["machine","metal","industrial"]): info["scene"]="industrial"
        if any(w in t for w in ["low","deep","bass"]): info["octave"]="low"
        if any(w in t for w in ["high","air","light"]): info["octave"]="high"
        if any(w in t for w in ["micro","quarter"]): info["micro"]=True
    log(f"semantic analyze -> {info}")
    return info

# -------------------------
# Punctuation inhale -> DISABLED for live concert (was causing muting issues)
# -------------------------
def inhale(short=True):
    # DISABLED: This was causing irregular muting and audio breaking
    # For live concert, continuous sound is better than punctuation silences
    pass  # Do nothing - no muting!

# -------------------------
# Sonifying the MODEL itself (works with any model)
# -------------------------
_SYNTH_SYSTEM = ("You are an expert audio synthesis programmer. "
                 "Generate clean, working Python code using the pyo library.")

def _extract_code(text):
    """Pull Python code out of a model reply (with or without ``` fences)."""
    if "```python" in text:
        text = text.split("```python")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]
    return text.strip()

def _auto_fader(*args, **kwargs):
    """Fader that starts itself: generated code often forgets .play() -> silence."""
    return Fader(*args, **kwargs).play()

# The exact pyo subset the model may use. Small models invent methods otherwise.
PYO_CHEATSHEET = """ALLOWED pyo OBJECTS (exact parameters - nothing else exists, no other methods):
  Sine(freq=1000, phase=0, mul=1)
  Blit(freq=100, harms=40, mul=1)                 # bright buzzy (brass, reeds)
  FM(carrier=100, ratio=0.5, index=5, mul=1)      # bells, metal, brass
  SuperSaw(freq=100, detune=0.5, bal=0.7, mul=1)  # strings, pads
  Noise(mul=1)                                    # rain, wind, waves, breath
  LFO(freq=100, sharp=0.5, type=0, mul=1, add=0)  # type 0 saw, 1 ramp, 2 square, 3 triangle
  SigTo(value, time=0.025, init=0)                # smooth glide
  Fader(fadein=0.01, fadeout=0.1, dur=0, mul=1)   # envelope (already started for you)
  Biquad(input, freq=1000, q=1, type=0, mul=1)    # filter: type 0 lowpass, 1 highpass, 2 bandpass
  Delay(input, delay=0.25, feedback=0, maxdelay=1, mul=1)
  Freeverb(input, size=0.5, damp=0.5, bal=0.5, mul=1)
  Harmonizer(input, transpo=-7, feedback=0, mul=1)
  Disto(input, drive=0.75, slope=0.5, mul=1)
Combine with + and * (e.g. (a + b) * env). Any parameter may be another object (Sine(freq=lfo)).
Do NOT import anything, do NOT create a Server, do NOT call .out() or .play().
Write exactly one function: def generate_sound(freq=220, dur=2.5, mul=0.12) that RETURNS the final object."""

def _run_generated(code, dur, freq_range, layer):
    """Execute model-written code and start the sound. Raises on any error."""
    # 'from pyo import *' would replace the self-starting Fader below
    code = "\n".join(l for l in code.splitlines()
                     if not re.match(r"\s*(from\s+pyo\s+import|import\s+pyo)", l))
    # NOTE: this runs code written by the local model. Only use models you trust.
    exec_globals = {"pyo": sys.modules[__name__], "Sine": Sine, "Blit": Blit, "FM": FM,
                    "SuperSaw": SuperSaw, "Noise": Noise, "Biquad": Biquad, "Fader": _auto_fader,
                    "Freeverb": Freeverb, "Delay": Delay, "Pan": Pan, "LFO": LFO, "SigTo": SigTo,
                    "Harmonizer": Harmonizer, "Disto": Disto, "Mix": Mix, "random": random, "math": math}
    exec(code, exec_globals)
    fn = exec_globals.get("generate_sound")
    if not callable(fn):
        raise ValueError("the code has no generate_sound() function")
    sound_obj = fn(freq=random.uniform(*freq_range), dur=dur, mul=0.12)
    if sound_obj is None or not hasattr(sound_obj, "out"):
        raise ValueError("generate_sound() must RETURN a pyo object")
    out = Pan(sound_obj * layer * MASTER_MUL, pan=random.uniform(0.15, 0.85)).out()
    # keep references alive for the sound's duration (pyo stops collected objects)
    _active.append({"voices": [sound_obj, out], "env": None, "end_time": time.time() + dur + 2.0,
                    "layer": "proc" if layer is PROCESS_MUL else "sem"})

def design_and_play_sound(prompt, dur=3.0, freq_range=(200, 600), layer=None, fallback_desc=""):
    """Ask the code model for a pyo generate_sound() function, run it, play it.
    If the code fails, the error is sent back once for a repair; if that fails too,
    a built-in keyword synth plays instead, so something always sounds.
    Returns (ok, message). Never raises."""
    layer = layer if layer is not None else SEMANTIC_MUL
    if not OLLAMA_AVAILABLE:
        return False, "no LLM server"
    messages = [{"role": "system", "content": _SYNTH_SYSTEM},
                {"role": "user", "content": prompt + "\n\n" + PYO_CHEATSHEET}]
    error = "no reply"
    for attempt in range(2):
        with _llm_busy():
            r = llm_backend.chat("code", messages, max_tokens=900, temperature=0.6)
        if not r.ok:
            error = f"no reply from {r.model or 'model'}"
            break
        code = _extract_code(r.text)
        log(f"[SoundDesign] {r.model} wrote {len(code)} chars of code in {r.seconds:.1f}s"
            + (" (repair)" if attempt else ""))
        try:
            _run_generated(code, dur, freq_range, layer)
            log(f"[SoundDesign] ✨ playing ({dur:.1f}s)")
            return True, r.model + (" after repair" if attempt else "")
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
            log(f"[SoundDesign] ✗ generated code failed: {error}")
            messages += [{"role": "assistant", "content": r.text},
                         {"role": "user", "content": f"That code fails with: {error}\n"
                          "Fix it. Use ONLY the allowed objects and parameters. Reply with the code only."}]
    # Fallback: the classic keyword synth (trumpet -> Blit, rain -> filtered noise, ...)
    if fallback_desc:
        log(f"[SoundDesign] falling back to keyword synth for: {fallback_desc}")
        execute_sound_commands(f"SOUND: {fallback_desc} long")
        return True, f"keyword synth (model code failed: {error[:40]})"
    return False, error

def sonify_thinking(thinking_text):
    """A 'thinking' model's hidden reasoning becomes a quiet, fast, low murmur
    of chords (every few words), instead of being spoken."""
    words = [w for w in re.findall(r"[A-Za-z']+", thinking_text) if len(w) > 3]
    if not words:
        return
    step = max(1, len(words) // 16)              # at most ~16 chords
    picked = words[::step][:16]
    log(f"[Thinking] Murmuring {len(picked)} of {len(words)} reasoning words")
    for w in picked:
        build_and_play_chord(w, color="cold", octave_hint=-1, micro=True, tempo_scale=3.5,
                             layer=PROCESS_MUL)
        time.sleep(0.35)

class _WaitingTension:
    """While the model is busy, the drone slowly rises and swells;
    when the answer arrives it settles again. Latency becomes audible."""
    def __enter__(self):
        self.t0 = time.time()
        self.drone_before = float(DRONE_MUL.value)
        try:
            for sig in drone_sigs:
                sig.time = 25.0
                sig.value = sig.value * (2 ** (3 / 12.0))   # creep up a minor third
            DRONE_MUL.time = 20.0
            DRONE_MUL.setValue(min(SLIDER_MAX, self.drone_before * 1.35 + 0.1))
        except Exception:
            pass
        return self
    def __exit__(self, *exc):
        try:
            DRONE_MUL.time = 2.0
            DRONE_MUL.setValue(self.drone_before)
            evolve_drone()                                  # resolve to a new place
        except Exception:
            pass
        log(f"[Tension] model answered after {time.time() - self.t0:.1f}s")
        return False

# -------------------------
# Top-level semantic sonify (runs in background so GUI stays responsive)
# -------------------------
def semantic_sonify(text, hop=0, from_peer=None):
    """hop/from_peer are set when the text arrived from another computer (dada_net)."""
    prune_active()

    # Say what the user typed (own thread: chords and the model start at the same time).
    # Text from another computer was already spoken there, so it is not repeated.
    if SPEAK_INPUT and not from_peer:
        threading.Thread(target=speak_user_input, args=(text,), daemon=True).start()
    
    # EVOLVE DRONE: Each prompt shifts the background to "next level"
    evolve_drone()
    
    info = analyze_semantics(text)
    if info.get("scene"):
        morph_to_scene(info["scene"], strength=0.9, time_sec=1.8)
    speed = info.get("speed")
    tempo_scale = 1.4 if speed == "fast" else (0.6 if speed == "slow" else 1.0)
    micro = info.get("micro", False)

    # NO TTS for user input - only sonification
    # (TTS whisper mode is only for Ollama responses)

    tokens = re.findall(r"[A-Za-z0-9']+|[.,;:!?()\\-]", text)
    for tok in tokens:
        if re.match(r"[.,;:!?()\\-]", tok):
            if tok in {".","!","?"}:
                inhale(short=False)
            else:
                inhale(short=True)
            continue
        if tok.lower() in PERC_WORDS:
            percussive_sequence(tok)
            DRONE_MUL.setValue(min(1.0, DRONE_MUL.value + 0.08))
            continue
        hardness = sum(1 for c in tok.lower() if c in HARD_LETTERS) / max(1, len(tok))
        if hardness > 0.45:
            p_env = Fader(fadein=0.004, fadeout=0.08, dur=0.09).play()
            for i in range(min(4, max(1, int(len(tok)/2)))):
                blip = FM(carrier=random.uniform(180,900), ratio=random.uniform(1.5,3.5), index=random.uniform(3,9), mul=0.02) * p_env
                blip_out = Pan(blip * SEMANTIC_MUL * MASTER_MUL, pan=random.random()).out()
                _active.append({"voices":[blip, blip_out], "env": p_env, "end_time": time.time() + 0.8, "layer": "sem"})
                time.sleep(0.03)
        build_and_play_chord(tok, color=info.get("color","neutral"), octave_hint=(1 if info.get("octave")=="high" else (-1 if info.get("octave")=="low" else 0)), micro=micro, tempo_scale=tempo_scale)
        time.sleep(0.12)

    # if Ollama available, get response AND let it generate sounds!
    if OLLAMA_AVAILABLE:
        try:
            global last_ollama_response, last_model_info
            
            # SMART ROUTING: Detect if user wants custom sound design
            sound_design_triggers = [
                "create a sound", "design a sound", "make a sound",
                "generate a sound", "build a sound", "synthesize",
                "sound like a", "sound like an", "custom sound"
            ]
            
            is_sound_design_request = any(trigger in text.lower() for trigger in sound_design_triggers)
            
            if is_sound_design_request:
                # Route to CodeLlama for intelligent sound synthesis
                log(f"[CodeLlama] 🎨 Custom sound design request detected: '{text[:60]}...'")
                last_ollama_response = "🎨 Designing custom sound with CodeLlama... (this may take 10-20 seconds)"
                
                # Import sound designer functions
                import subprocess
                import tempfile
                
                # Extract sound description from user text
                sound_desc = text.lower()
                for trigger in sound_design_triggers:
                    if trigger in sound_desc:
                        sound_desc = sound_desc.split(trigger)[-1].strip()
                        break
                
                # Generate unique sound name
                sound_name = f"custom_{int(time.time())}"
                
                log(f"[CodeLlama] Generating synthesis code for: '{sound_desc}'")
                
                # Call CodeLlama to generate sound
                design_prompt = f"""Design a Python function using the pyo audio library to synthesize this sound:

Sound: {sound_desc}

Requirements:
1. Use pyo library objects (Sine, Blit, FM, SuperSaw, Noise, Biquad, Freeverb, Delay, etc.)
2. Function signature: def generate_sound(freq=220, dur=2.0, mul=0.15)
3. Return a pyo audio object ready to be mixed (not .out())
4. Include Fader envelope for smooth attack/release
5. Be creative! Combine oscillators, filters, effects

Generate ONLY the Python function code, no explanations or markdown."""

                last_ollama_response = f"🎨 Designing custom sound with {llm_backend.pick_model('code')}..."
                ok, msg = design_and_play_sound(design_prompt, dur=3.0, freq_range=(200, 600), fallback_desc=sound_desc)
                last_ollama_response = (f"✨ Created custom sound: {sound_desc[:40]}... ({msg})" if ok
                                        else f"⚠️ Sound design failed: {msg[:60]}")
                
            else:
                # STAGE 1: Fast response with tinyllama
                log(f"[LLM] Stage 1 - {LLM_TALK_MODEL} responding to: '{text[:50]}...'")
                
                # Give Ollama a thoughtful, conversational system prompt
                system_prompt = """You are a friendly, curious AI companion exploring sounds together.

When the user's input is clear: Respond with 1-2 brief, evocative sentences about sounds and sensations.
When the user's input is vague: Ask a friendly question to understand better - be curious!

Keep responses SHORT (under 50 words). Be conversational and engaging."""

                lang = reply_language()
                if lang != "en":
                    system_prompt += f"\n\nAlways answer in {LANG_FOR_PROMPT.get(lang, lang)}."
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ]
                
                # Request SHORT conversational response. While the model works,
                # the drone rises (latency is audible); it settles when the reply arrives.
                last_ollama_response = f"… {LLM_TALK_MODEL} is thinking …"
                with _WaitingTension(), _llm_busy():
                    r = llm_backend.chat("talk", messages, max_tokens=80, temperature=0.85)
                if not r.ok:
                    last_ollama_response = f"⚠️ no reply from {r.model or 'the model'} ({r.seconds:.0f}s)"
                    log(f"✗ [LLM] Stage 1 got no answer after {r.seconds:.1f}s")
                    net_pass_on(text, hop)      # keep a network conversation alive
                    return
                content = re.sub(r"[*_#`]+", "", r.text).strip()   # no markdown in speech

                # Length limit (protects the audio from very long replies).
                # Cut at a sentence or word boundary, not mid-word.
                max_chars = int(os.environ.get("DADA_MAX_REPLY", "240"))
                if len(content) > max_chars:
                    cut = content[:max_chars]
                    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
                    content = cut[:end + 1] if end > max_chars // 3 else cut.rsplit(" ", 1)[0] + " …"
                    log(f"[LLM] Response shortened to {len(content)} chars")

                log(f"[LLM] ✓ Stage 1 complete: {r.model}, {r.seconds:.1f}s, {len(content)} chars, "
                    f"{len(r.thinking)} chars of reasoning: {content[:100]}...")

                # Store for display in UI
                last_ollama_response = content
                last_model_info = f"{r.model} · {r.seconds:.1f}s" + (" · thought aloud" if r.thinking else "")

                # The model's words steer the scene too (warm/cold, sea/forest, fast/slow ...)
                reply_info = keywords_from_model_text({}, content)
                if reply_info.get("scene"):
                    morph_to_scene(reply_info["scene"], strength=0.9, time_sec=3.0)

                # A thinking model's reasoning murmurs underneath while it speaks
                if r.thinking:
                    threading.Thread(target=sonify_thinking, args=(r.thinking,), daemon=True).start()
                
                # Parse and execute SOUND: commands FIRST (trumpet, rain, etc.)
                execute_sound_commands(content)
                
                # STAGE 2: CodeLlama analyzes USER INPUT and designs custom synthesis for instruments/sounds
                # (OPTIONAL - can be disabled via CODELLAMA_ENABLED flag for faster response)
                if CODELLAMA_ENABLED:
                    log(f"[CodeLlama] Stage 2 - Designing instruments from: '{text[:50]}...'")
                    try:
                        # Ask CodeLlama to create instrument synthesis based on USER'S WORDS
                        analysis_prompt = f"""You are an expert synthesizer programmer for a LIVE CONCERT performance system.

USER TYPED: "{text}"
AI RESPONSE: "{content}"

Your job: Create pyo synthesis code that generates the INSTRUMENTS and SOUNDS the user requested.

INSTRUMENT SYNTHESIS TECHNIQUES:
- Trumpet/Brass: Use FM synthesis (carrier + modulator), bright harmonics, attack envelope
- Piano: Layer multiple Sine waves with slight detuning, percussive envelope
- Ocean/Waves: Pink Noise filtered with slow LFO modulation, reverb
- Rain: White Noise with random amplitude modulation, short bursts
- Car noise: Brown Noise with bandpass filter sweep
- Drums: Noise burst + sine envelope, very short decay

CRITICAL RULES:
1. Function signature: def generate_sound(freq=220, dur=2.5, mul=0.12)
2. NEVER pass 'mul' as both positional AND keyword argument
3. Available objects: Sine, Blit, FM, SuperSaw, Noise, Biquad, Freeverb, Delay, LFO, Fader, Pan
4. Return audio object (do NOT call .out())
5. Create realistic instrument timbre - hallucinate the sound!
6. Duration 2-4 seconds, use Fader for envelope
7. Generate ONLY the function code, no explanations

Example trumpet:
def generate_sound(freq=220, dur=2.5, mul=0.12):
    mod = Sine(freq=freq*3, mul=freq*2)
    car = Sine(freq=freq+mod, mul=mul)
    env = Fader(fadein=0.05, fadeout=0.3, dur=dur)
    verb = Freeverb(car * env, size=0.7, damp=0.5, mul=0.5)
    return verb

Generate ONLY the Python function code for the requested instrument/sound."""

                        # The HTTP call runs in this background thread; the model itself
                        # runs in LM Studio/Ollama's own process, so audio is not blocked.
                        ok, msg = design_and_play_sound(analysis_prompt, dur=5.0, freq_range=(150, 400),
                                                        layer=PROCESS_MUL, fallback_desc=text)
                        log(f"[SoundDesign] Stage 2 {'complete' if ok else 'failed'}: {msg}")

                    except Exception as e:
                        log(f"[CodeLlama] Stage 2 failed (continuing anyway): {e}")
                else:
                    log(f"[CodeLlama] Stage 2 SKIPPED (disabled for faster response)")
                
                # STAGE 3: TTS RE-ENABLED with effects based on letter analysis
                if PYTTSX3:
                    log(f"[TTS] Stage 3 - Speaking response with effects...")
                    log(f"[TTS] ▶ Starting TTS playback (blocking until complete)...")
                    tts_worker_then_play(content, True, voice=voice_for_reply(lang))
                    log(f"[TTS] ✓ Stage 3 COMPLETE - Voice finished playing")
                    time.sleep(0.5)  # Extra pause before Stage 4

                # NETWORK: our reply becomes the next computer's input (if Network is ON)
                net_pass_on(content, hop)
                
                # STAGE 4: Text sonification (rhythmic chords with meter)
                # This respects the A/E/I/O/U patterns and punctuation timing
                log(f"[Sonification] Stage 4 - Converting words to musical chords...")
                sonify_model_response(content)
                
        except Exception as e:
            log(f"✗ [Ollama] Error generating response: {e}")
    else:
        log("[Ollama] Not available - skipping LLM response generation")

# -------------------------
# NETWORK: several sonifiers talking to each other (see dada_net.py)
# -------------------------
NET_GAP = float(os.environ.get("DADA_NET_GAP", "3"))   # pause before passing the turn on
_net_turn_lock = threading.Lock()                       # handle incoming turns one at a time

def _on_net_turn(text, sender, sender_model, hop, direct=False):
    """Another computer passed us its reply (or pinged us with a typed phrase):
    it becomes our input. A ping was typed, not spoken yet, so we speak it here."""
    global last_net_event
    last_net_event = f"◀ {'ping' if direct else 'turn'} from {sender}"
    def work():
        # A ping typed by a person always waits its turn. A conversation turn that
        # arrives while we are busy is skipped: the chains merge instead of piling up.
        if not _net_turn_lock.acquire(blocking=direct):
            log(f"[NET] busy - skipped a turn from {sender}")
            return
        try:
            semantic_sonify(text, hop=hop, from_peer=None if direct else sender)
        finally:
            _net_turn_lock.release()
    threading.Thread(target=work, daemon=True).start()

def net_pass_on(text, hop):
    """After we have spoken, hand our words to the next computer in the ring."""
    if NET is None or not NET.enabled:
        return
    def later():
        time.sleep(NET_GAP)
        NET.pass_turn(text, hop)
    threading.Thread(target=later, daemon=True).start()

try:
    import dada_net
    NET = dada_net.DadaNet(_on_net_turn, model=LLM_TALK_MODEL, log=log)
    NET.set_enabled(os.environ.get("DADA_NET", "1") == "1")
except Exception as e:
    NET = None
    log(f"✗ [NET] network not available: {e}")

# -------------------------
# Pygame UI: BIGGER window + ball + MIXER SLIDERS + text input box
# -------------------------
# Only display + fonts: pygame's audio mixer is not needed (pyo does the sound)
pygame.display.init()
pygame.font.init()
WIDTH, HEIGHT = 1400, 900  # BIGGER: was 1000x800, now 1400x900
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Semantic Dada Sonifier — v21 with Mixer")
UI_FONTS = "dejavusans,helveticaneue,arialunicodems,arial"  # Linux / macOS
font = pygame.font.SysFont(UI_FONTS, 24)  # Larger for readability
small = pygame.font.SysFont(UI_FONTS, 16)  # Also increased

# MIXER SLIDER LAYOUT - adjusted for bigger window (1400x900)
SL_W = 800; SL_H = 25; MARGIN = 50  # Wider sliders
S1_Y = 700; S2_Y = 760; S3_Y = 820; S4_Y = 640  # voice slider (TTS disabled)
# The VOICE row holds two sliders: volume (left) and amount of voice FX (right)
VOL_W = 380; FX_X = MARGIN + 420; FX_W = SL_W - 420; FX_MAX = 2.0
KNOB_R = 12  # Bigger knobs

# text input box - WIDER
input_rect = pygame.Rect(50, 550, 1100, 50)
active_input = False
input_text = ""
# Buttons: a 2 x 4 grid, every row level with one slider (centred on it).
#   VOICE row:        ◄ Voice ►      | Audio Test
#   DRONE row:        Speak input    | Record
#   SEMANTIC row:     Network        | Stop Rec
#   LLM RESPONSE row:                | ♪ Chords
BTN_X = WIDTH - 180                  # right column
BTN_X2 = BTN_X - 180                 # left column
BTN_H = 35
def _row(slider_y):
    return slider_y + SL_H // 2 - BTN_H // 2      # button centred on the slider
audio_test_btn = pygame.Rect(BTN_X, _row(S4_Y), 160, BTN_H)
record_btn = pygame.Rect(BTN_X, _row(S1_Y), 160, BTN_H)
stop_record_btn = pygame.Rect(BTN_X, _row(S2_Y), 160, BTN_H)
chord_toggle_btn = pygame.Rect(BTN_X, _row(S3_Y), 160, BTN_H)
lang_btn = pygame.Rect(BTN_X2, _row(S3_Y), 160, BTN_H)   # language dropdown (opens upwards)
lang_menu_open = False
LANG_ROW_H = 24

def lang_menu_rows():
    """(rect, code) for every language in the open dropdown."""
    top = lang_btn.y - LANG_ROW_H * len(LANGUAGES) - 4
    return [(pygame.Rect(lang_btn.x, top + i * LANG_ROW_H, lang_btn.w, LANG_ROW_H), c)
            for i, c in enumerate(LANGUAGES)]

def draw_lang_dropdown():
    pygame.draw.rect(screen, (70,55,110), lang_btn, border_radius=5)
    pygame.draw.rect(screen, (150,130,210), lang_btn, width=2, border_radius=5)
    label = small.render(f"{LANG_NAMES.get(CURRENT_LANG[0], CURRENT_LANG[0])}  ▲", True, (240,240,240))
    screen.blit(label, (lang_btn.centerx - label.get_width() // 2, lang_btn.centery - label.get_height() // 2))
    if lang_menu_open:
        rows = lang_menu_rows()
        box = rows[0][0].unionall([r for r, _ in rows])
        pygame.draw.rect(screen, (30,26,44), box.inflate(4, 4), border_radius=5)
        mx, my = pygame.mouse.get_pos()
        for r, code in rows:
            hot = r.collidepoint(mx, my)
            if hot or code == CURRENT_LANG[0]:
                pygame.draw.rect(screen, (90,70,150) if hot else (60,50,95), r)
            screen.blit(small.render(LANG_NAMES.get(code, code), True, (235,235,245)), (r.x + 10, r.y + 3))
voice_prev_btn = pygame.Rect(BTN_X2, _row(S4_Y), 75, BTN_H)
voice_next_btn = pygame.Rect(BTN_X2 + 85, _row(S4_Y), 75, BTN_H)
speak_input_btn = pygame.Rect(BTN_X2, _row(S1_Y), 160, BTN_H)
net_btn = pygame.Rect(BTN_X2, _row(S2_Y), 160, BTN_H)
# Computers on the network (top right): type a phrase, click a computer to send it
PEER_LIST_X, PEER_LIST_Y, PEER_ROW_H = WIDTH - 320, 70, 30
peer_rows = []          # [(rect, peer_id, name, on)] - rebuilt every frame by draw_ui
last_net_event = ""     # e.g. "◀ ping from m4-1" 
# Ollama response display
last_ollama_response = ""
last_model_info = ""  # e.g. "qwen/qwen3.5-4b · 4.2s"
# Recording state
is_recording = False  # Start stopped, user clicks REC to begin

# slider values (0..1 position, maps to 0-1.5 volume range)
drone_val = float(DRONE_MUL.value) / SLIDER_MAX  # Convert volume to slider position
sem_val = float(SEMANTIC_MUL.value) / SLIDER_MAX
proc_val = float(PROCESS_MUL.value) / SLIDER_MAX
voice_val = float(VOICE_MUL.value) / SLIDER_MAX
voice_muted = False

dragging = None
running = True

# Ring colours = slider colours (LLM thinking: violet; CPU: green -> yellow -> red)
RING_COLORS = {"drone": (255,180,0), "sem": (255,80,140), "proc": (0,255,200),
               "voice": (140,200,240), "llm": (130,90,255)}

def cpu_color(cpu_pct):
    """green at 0 %, yellow at 50 %, red at 100 %"""
    t = max(0.0, min(1.0, cpu_pct / 100.0))
    return (int(255 * min(1.0, 2 * t)), int(255 * min(1.0, 2 * (1 - t))), 40)

def layer_counts():
    """How many sounds each layer plays right now."""
    now = time.time()
    n = {"sem": 0, "proc": 0}
    for g in _active:
        if g.get("end_time", 0) > now and g.get("layer") in n:
            n[g["layer"]] += 1
    return n

def llm_seconds():
    return time.time() - LLM_BUSY["since"] if LLM_BUSY["n"] else 0.0

def ring_sizes():
    """(layer, radius in pixels, colour) - the formulas the legend explains."""
    n = layer_counts()
    sem, proc = float(SEMANTIC_MUL.value), float(PROCESS_MUL.value)
    secs = llm_seconds()
    llm_r = min(230, 30 + 8 * secs) * (1 + 0.06 * math.sin(time.time() * 5)) if secs else 0  # pulses
    return [
        ("drone", 30 + 90 * float(DRONE_MUL.value), RING_COLORS["drone"]),
        ("llm",   llm_r, RING_COLORS["llm"]),
        ("sem",   min(230, 22 * n["sem"] * sem), RING_COLORS["sem"]),
        ("proc",  min(230, 22 * n["proc"] * proc), RING_COLORS["proc"]),
        ("voice", min(230, 70 * VOICES_SPEAKING[0] * float(VOICE_MUL.value)), RING_COLORS["voice"]),
    ]

_RING_SPRITE = None
_ring_cache = {}

def _ring_sprite():
    """One smooth white 'light disc' (512 px), made once: a bright rim fading
    to a faint centre, with a soft anti-aliased edge. Every ring is a scaled,
    coloured copy of it."""
    global _RING_SPRITE
    if _RING_SPRITE is None:
        import numpy as np
        N = 512
        y, x = np.mgrid[0:N, 0:N]
        d = np.hypot(x - (N - 1) / 2, y - (N - 1) / 2) / (N / 2)       # 0 centre .. 1 edge
        rim = np.clip((d - 0.7) / 0.3, 0, 1)
        level = 0.22 + 0.63 * rim * rim * (3 - 2 * rim)              # smooth rise to the rim
        edge = np.clip((1.0 - d) * (N / 2) / 3.0, 0, 1)              # ~3 px soft edge
        v = (255 * level * edge).astype(np.uint8)
        _RING_SPRITE = pygame.surfarray.make_surface(np.dstack([v, v, v]))
    return _RING_SPRITE

def draw_light_ring(center, radius, color):
    """A disc of coloured LIGHT, added (not painted) onto the screen, so
    overlaps mix into new colours (pink + turquoise -> lavender ...)."""
    r = int(radius) // 2 * 2                                  # 2-px steps keep the cache small
    if r < 4:
        return
    key = (r, color)
    surf = _ring_cache.get(key)
    if surf is None:
        if len(_ring_cache) > 300:
            _ring_cache.clear()
        surf = pygame.transform.smoothscale(_ring_sprite(), (2 * r, 2 * r))
        surf.fill(color, special_flags=pygame.BLEND_MULT)     # white light -> coloured light
        _ring_cache[key] = surf
    screen.blit(surf, (center[0] - r, center[1] - r), special_flags=pygame.BLEND_ADD)

_cpu_smooth = [0.0]

def draw_cpu_ring(center, cpu_pct):
    """CPU ring: glides to the new value (no jumps), anti-aliased line."""
    import pygame.gfxdraw
    _cpu_smooth[0] += (cpu_pct - _cpu_smooth[0]) * 0.06        # ~0.5 s glide at 40 fps
    c = _cpu_smooth[0]
    r = int(40 + c * 2)
    col = cpu_color(c)
    for dr in (-1, 0, 1):
        pygame.gfxdraw.aacircle(screen, center[0], center[1], r + dr, col)

def draw_legend(x, y, cpu_pct):
    """Colour legend with live numbers, under the CPU line."""
    n = layer_counts()
    secs = llm_seconds()
    rows = [
        ("drone", f"DRONE          level {float(DRONE_MUL.value):.2f}  (slider, scenes, rises while the model thinks)"),
        ("llm",   f"LLM THINKING   {secs:.0f} s" + ("  (model is working)" if secs else "  (idle)")),
        ("sem",   f"YOUR WORDS     {n['sem']} sounds playing  x slider {float(SEMANTIC_MUL.value):.2f}"),
        ("proc",  f"MODEL SOUNDS   {n['proc']} sounds playing  x slider {float(PROCESS_MUL.value):.2f}"),
        ("voice", f"VOICE          {VOICES_SPEAKING[0]} speaking  x slider {float(VOICE_MUL.value):.2f}"),
        ("cpu",   f"CPU ring       {cpu_pct:.0f}%  (green -> yellow -> red)"),
    ]
    for i, (layer, text) in enumerate(rows):
        yy = y + i * 18
        col = cpu_color(cpu_pct) if layer == "cpu" else RING_COLORS[layer]
        pygame.draw.circle(screen, col, (x + 6, yy + 8), 6, width=(2 if layer == "cpu" else 0))
        screen.blit(small.render(text, True, (200,200,200)), (x + 18, yy))

def draw_ui(ball_radius, ball_color, cpu_pct, scene_label):
    global ENABLE_RESPONSE_CHORDS  # Need to read the global toggle state
    screen.fill((12,12,16))
    
    # THE RINGS: one translucent circle per sound layer. Its size shows how much
    # that layer is doing RIGHT NOW (number of sounds x its slider); the grey
    # outline shows the CPU load. The legend under the CPU line gives the numbers.
    center = (WIDTH//2, HEIGHT//3)
    for layer, radius, color in ring_sizes():
        if radius > 0:
            draw_light_ring(center, radius, color)
    draw_cpu_ring(center, cpu_pct)

    # Audio test button
    btn_color = (50,100,120)
    pygame.draw.rect(screen, btn_color, audio_test_btn, border_radius=5)
    pygame.draw.rect(screen, (120,180,200), audio_test_btn, width=2, border_radius=5)
    btn_txt = small.render("Audio Test", True, (240,240,240))
    screen.blit(btn_txt, (audio_test_btn.x + 18, audio_test_btn.y + 10))
    
    # Record button
    rec_color = (180,50,50) if is_recording else (50,80,50)
    rec_border = (255,80,80) if is_recording else (100,150,100)
    pygame.draw.rect(screen, rec_color, record_btn, border_radius=5)
    pygame.draw.rect(screen, rec_border, record_btn, width=2, border_radius=5)
    rec_txt = small.render("⬤ REC" if is_recording else "○ Record", True, (240,240,240))
    screen.blit(rec_txt, (record_btn.x + 30, record_btn.y + 10))
    
    # Stop recording button
    stop_color = (80,50,50) if not is_recording else (50,50,80)
    stop_border = (120,80,80) if not is_recording else (120,120,180)
    pygame.draw.rect(screen, stop_color, stop_record_btn, border_radius=5)
    pygame.draw.rect(screen, stop_border, stop_record_btn, width=2, border_radius=5)
    stop_txt = small.render("■ Stop Rec", True, (240,240,240))
    screen.blit(stop_txt, (stop_record_btn.x + 22, stop_record_btn.y + 10))
    
    # Voice selector buttons (TTS voice switching)
    if PYTTSX3 and len(tts_voices) > 1:
        # Previous voice button
        pygame.draw.rect(screen, (60,60,100), voice_prev_btn, border_radius=3)
        pygame.draw.rect(screen, (100,100,150), voice_prev_btn, width=2, border_radius=3)
        prev_txt = small.render("◄ Voice", True, (240,240,240))
        screen.blit(prev_txt, (voice_prev_btn.x + 8, voice_prev_btn.y + 8))
        
        # Next voice button
        pygame.draw.rect(screen, (60,60,100), voice_next_btn, border_radius=3)
        pygame.draw.rect(screen, (100,100,150), voice_next_btn, width=2, border_radius=3)
        next_txt = small.render("Voice ►", True, (240,240,240))
        screen.blit(next_txt, (voice_next_btn.x + 8, voice_next_btn.y + 8))
        
        # Show current voice info
        voice_info = (f"Voice {tts_current_voice+1}/{len(tts_voices)}: {tts_voices[tts_current_voice].name.split(' (')[0]}"
                      if CURRENT_LANG[0] != "mix" else "Voice: random per reply")
        voice_info_txt = small.render(voice_info, True, (180,180,200))
        screen.blit(voice_info_txt, (BTN_X2, S4_Y - 24))
    
    # Chord toggle button (prevents underrun ticking/beat)
    chord_btn_color = (50,120,50) if ENABLE_RESPONSE_CHORDS else (120,50,50)
    chord_border = (100,200,100) if ENABLE_RESPONSE_CHORDS else (200,100,100)
    pygame.draw.rect(screen, chord_btn_color, chord_toggle_btn, border_radius=5)
    pygame.draw.rect(screen, chord_border, chord_toggle_btn, width=2, border_radius=5)
    chord_txt = small.render("♪ Chords ON" if ENABLE_RESPONSE_CHORDS else "♪ Chords OFF", True, (240,240,240))
    screen.blit(chord_txt, (chord_toggle_btn.x + 28, chord_toggle_btn.y + 10))

    # Speak-input toggle (say what you type)
    sp_color = (50,120,50) if SPEAK_INPUT else (120,50,50)
    sp_border = (100,200,100) if SPEAK_INPUT else (200,100,100)
    pygame.draw.rect(screen, sp_color, speak_input_btn, border_radius=5)
    pygame.draw.rect(screen, sp_border, speak_input_btn, width=2, border_radius=5)
    sp_txt = small.render("Speak input ON" if SPEAK_INPUT else "Speak input OFF", True, (240,240,240))
    screen.blit(sp_txt, (speak_input_btn.centerx - sp_txt.get_width() // 2, speak_input_btn.y + 10))

    # Network toggle + status (how many other sonifiers, who spoke last)
    if NET is not None:
        net_on = NET.enabled
        pygame.draw.rect(screen, (40,90,140) if net_on else (70,70,80), net_btn, border_radius=5)
        pygame.draw.rect(screen, (110,170,240) if net_on else (130,130,140), net_btn, width=2, border_radius=5)
        nt = small.render("Network ON" if net_on else "Network OFF", True, (240,240,240))
        screen.blit(nt, (net_btn.centerx - nt.get_width() // 2, net_btn.y + 10))
        st = small.render(NET.status(), True, (150,190,230) if net_on else (150,150,160))
        screen.blit(st, (WIDTH - st.get_width() - 20, 44))

        # Computers in the room: click one to send it the phrase in the text box
        peer_rows.clear()
        peers = NET.all_peers()
        if peers:
            hint = "click a computer to send it your phrase:" if input_text.strip() else "computers on the network:"
            screen.blit(small.render(hint, True, (150,170,200)), (PEER_LIST_X, PEER_LIST_Y))
        for i, (pid, p) in enumerate(peers[:8]):
            r = pygame.Rect(PEER_LIST_X, PEER_LIST_Y + 24 + i * PEER_ROW_H, 300, PEER_ROW_H - 4)
            on = p.get("on")
            pygame.draw.rect(screen, (35,60,90) if on else (45,45,52), r, border_radius=4)
            pygame.draw.rect(screen, (90,140,200) if on else (80,80,90), r, width=1, border_radius=4)
            model = (p.get("model") or "no model").split("/")[-1][:22]
            label = f"{p['name']}  ·  {model}" + ("" if on else "  (off)")
            screen.blit(small.render(label, True, (225,235,250) if on else (130,130,140)), (r.x + 8, r.y + 4))
            peer_rows.append((r, pid, p["name"], on))
        if last_net_event:
            ev = small.render(last_net_event, True, (170,200,240))
            screen.blit(ev, (PEER_LIST_X, PEER_LIST_Y + 28 + max(1, len(peer_rows)) * PEER_ROW_H))

    # draw sliders
    # Voice slider
    screen.blit(font.render("VOICE (TTS) Vol", True, (230,230,230)), (MARGIN, S4_Y - 24))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S4_Y, VOL_W, SL_H))
    pygame.draw.rect(screen, (140,200,240), (MARGIN, S4_Y, int(VOL_W*voice_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(VOL_W*voice_val), S4_Y + SL_H//2), KNOB_R)
    # Voice FX amount; the vowels of the phrase decide WHICH effects (E O A I)
    names = {'echo': 'E echo', 'reverb': 'O reverb', 'vibrato': 'A vibrato', 'pitch_shift': 'I ghost'}
    on = " · ".join(names[k] for k in LAST_FX[0]) or "clear (no vowel effects)"
    screen.blit(font.render(f"VOICE FX {VOICE_FX:.1f}  –  {on}", True, (190,160,255)), (FX_X, S4_Y - 24))
    fx_rel = VOICE_FX / FX_MAX
    pygame.draw.rect(screen, (45,45,55), (FX_X, S4_Y, FX_W, SL_H))
    pygame.draw.rect(screen, (190,160,255), (FX_X, S4_Y, int(FX_W*fx_rel), SL_H))
    pygame.draw.circle(screen, (240,240,240), (FX_X + int(FX_W*fx_rel), S4_Y + SL_H//2), KNOB_R)

    # MIXER: DRONE slider (background ambient layer) - ORANGE/YELLOW
    screen.blit(font.render("BACKGROUND DRONE (ambient)", True, (255,180,0)), (MARGIN, S1_Y - 28))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S1_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (255,180,0), (MARGIN, S1_Y, int(SL_W*drone_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*drone_val), S1_Y + SL_H//2), KNOB_R)

    # MIXER: SEMANTIC slider (your input words as chords) - HOT PINK
    screen.blit(font.render("CHORDS/SEMANTIC (your input words)", True, (255,80,140)), (MARGIN, S2_Y - 28))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S2_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (255,80,140), (MARGIN, S2_Y, int(SL_W*sem_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*sem_val), S2_Y + SL_H//2), KNOB_R)

    # MIXER: PROCESS slider (LLM response words) - BRIGHT CYAN
    screen.blit(font.render("LLM RESPONSE (model words + designed sounds)", True, (0,255,200)), (MARGIN, S3_Y - 28))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S3_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (0,255,200), (MARGIN, S3_Y, int(SL_W*proc_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*proc_val), S3_Y + SL_H//2), KNOB_R)

    # label values
    screen.blit(small.render(f"VOICE {voice_val*SLIDER_MAX:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S4_Y))
    screen.blit(small.render(f"DRONE {drone_val*SLIDER_MAX:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S1_Y))
    screen.blit(small.render(f"SEM {sem_val*SLIDER_MAX:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S2_Y))
    screen.blit(small.render(f"PROC {proc_val*SLIDER_MAX:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S3_Y))

    # Ollama response display (MORE SPACE for longer responses)
    if last_ollama_response:
        response_y = 380
        title = f"Model response  ({last_model_info})" if last_model_info else "Model response:"
        screen.blit(font.render(title, True, (180,180,255)), (MARGIN, response_y))
        # Word wrap the response - WIDER for bigger window
        words = last_ollama_response.split()
        lines = []
        current_line = []
        for word in words:
            test_line = ' '.join(current_line + [word])
            if font.size(test_line)[0] < 1200:  # Much wider wrap width
                current_line.append(word)
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
        if current_line:
            lines.append(' '.join(current_line))
        # Display up to 5 lines (more space in bigger window)
        for i, line in enumerate(lines[:5]):
            screen.blit(font.render(line, True, (220,220,255)), (MARGIN, response_y + 30 + i*26))
        if len(lines) > 5:
            screen.blit(font.render("...", True, (180,180,200)), (MARGIN, response_y + 30 + 5*26))

    # text input box
    pygame.draw.rect(screen, (30,30,40), input_rect, border_radius=6)
    if active_input:
        pygame.draw.rect(screen, (100,160,240), input_rect, width=2, border_radius=6)
    txt_surface = font.render(input_text, True, (240,240,240))
    screen.blit(txt_surface, (input_rect.x+8, input_rect.y+8))

    # CPU and scene
    status = f"CPU {cpu_pct:.1f}%  Scene: {scene_label}"
    try:
        mv = float(MASTER_MUL.value)
    except Exception:
        mv = 1.0
    if mv <= 0.01:
        status += "  [MUTED]"
    if AUDIO_BACKEND.lower() == "offline":
        status += "  [AUDIO OFFLINE]"
    screen.blit(small.render(status, True, (200,200,200)), (MARGIN, 20))
    draw_legend(MARGIN, 70, cpu_pct)
    if PYTTSX3:
        draw_lang_dropdown()                     # drawn last: the open menu lies on top
    # Show audio backend in top-right
    backend_info = f"Audio: {AUDIO_BACKEND}   Model: {LLM_TALK_MODEL or 'none (heuristics)'}"
    info_surf = small.render(backend_info, True, (160,160,180))
    screen.blit(info_surf, (WIDTH - info_surf.get_width() - 20, 20))

    pygame.display.flip()

# -------------------------
# Input thread alternative: we will use typing directly in pygame event loop
# -------------------------
# But to avoid blocking sonification, we'll call semantic_sonify in a background thread.

# -------------------------
# Main loop
# -------------------------
clock = pygame.time.Clock()
last_cpu_check = time.time()
last_cpu_log = 0  # Track when we last logged CPU
cpu_pct = 0.0
ball_color = (80,160,220)
ball_radius_base = 60  # base radius; we'll allow up to ~10x visually as requested
ball_radius = ball_radius_base

# Self-test hooks: DADA_DEMO_TEXT="warm ocean sunset" sends one phrase 3 s after start,
# DADA_QUIT_AFTER=60 closes the app after 60 s (used by test_mac.sh)
_demo_text = os.environ.get("DADA_DEMO_TEXT", "").strip()
_quit_after = float(os.environ.get("DADA_QUIT_AFTER", "0") or 0)
_t_start = time.time()
# DADA_SNAPSHOT=8 saves the window to logs/snapshot.png after 8 s (layout checks)
_snapshot_at = float(os.environ.get("DADA_SNAPSHOT", "0") or 0)

# Variables modified in event handlers: ENABLE_RESPONSE_CHORDS, tts_current_voice
while running:
    if _demo_text and time.time() - _t_start > 3.0:
        log(f"[DEMO] sending: {_demo_text}")
        threading.Thread(target=semantic_sonify, args=(_demo_text,), daemon=True).start()
        _demo_text = ""
    if _snapshot_at and time.time() - _t_start > _snapshot_at:
        pygame.image.save(screen, "logs/snapshot.png")
        log("[DEMO] window saved to logs/snapshot.png")
        _snapshot_at = 0
    if _quit_after and time.time() - _t_start > _quit_after:
        log("[DEMO] time is up, quitting")
        running = False
    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False
        elif ev.type == pygame.KEYDOWN:
            # quick controls for audio diagnostics
            if (not active_input) and ev.key == pygame.K_b:  # beep (when not typing)
                start_background_drone()  # Start drone on first beep
                _audio_beep()
                continue
            if (not active_input) and ev.key == pygame.K_m:  # master mute toggle (when not typing)
                try:
                    if float(MASTER_MUL.value) > 0.01:
                        MASTER_MUL.time = 0.05; MASTER_MUL.setValue(0.0)
                        log("MASTER muted")
                    else:
                        MASTER_MUL.time = 0.2; MASTER_MUL.setValue(1.0)
                        log("MASTER unmuted")
                except Exception:
                    pass
                continue
            if ev.key == pygame.K_BACKSPACE:
                input_text = input_text[:-1]
            elif ev.key == pygame.K_RETURN or ev.key == pygame.K_KP_ENTER:
                txt = input_text.strip()
                input_text = ""
                if txt.lower() == "exit":
                    running = False
                    break
                if txt:
                    # run sonify in background
                    threading.Thread(target=semantic_sonify, args=(txt,), daemon=True).start()
            else:
                input_text += ev.unicode
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            mx,my = ev.pos
            # Language dropdown (an open menu catches every click)
            if PYTTSX3 and lang_menu_open:
                picked = next((c for r, c in lang_menu_rows() if r.collidepoint(mx, my)), None)
                if picked:
                    set_language(picked)
                lang_menu_open = False
                continue
            if PYTTSX3 and lang_btn.collidepoint(mx, my):
                lang_menu_open = True
                continue
            # Audio test button click
            if audio_test_btn.collidepoint(mx,my):
                log(f"Audio test clicked (backend={AUDIO_BACKEND})")
                start_background_drone()  # Start drone on first button click
                _audio_beep()
                continue
            # Record button click
            if record_btn.collidepoint(mx,my):
                if not is_recording:
                    # Start recording with new timestamp
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    recording_file = os.path.join("recordings", f"session_{timestamp}.wav")
                    os.makedirs("recordings", exist_ok=True)
                    s.recstart(recording_file)
                    is_recording = True
                    log(f"[REC] Recording started: {recording_file}")
                continue
            # Stop recording button click
            if stop_record_btn.collidepoint(mx,my):
                if is_recording:
                    s.recstop()
                    is_recording = False
                    log("[REC] Recording stopped")
                continue
            # Voice selector buttons
            if PYTTSX3 and len(tts_voices) > 1:
                if voice_prev_btn.collidepoint(mx,my):
                    tts_current_voice = (tts_current_voice - 1) % len(tts_voices)
                    tts_engine.setProperty('voice', tts_voices[tts_current_voice].id)
                    voice_name = tts_voices[tts_current_voice].name
                    log(f"[TTS] Voice changed to #{tts_current_voice}: {voice_name}")
                    continue
                if voice_next_btn.collidepoint(mx,my):
                    tts_current_voice = (tts_current_voice + 1) % len(tts_voices)
                    tts_engine.setProperty('voice', tts_voices[tts_current_voice].id)
                    voice_name = tts_voices[tts_current_voice].name
                    log(f"[TTS] Voice changed to #{tts_current_voice}: {voice_name}")
                    continue
            # Chord toggle button click
            clicked_peer = next(((pid, name, on) for r, pid, name, on in peer_rows
                                 if r.collidepoint(mx, my)), None)
            if clicked_peer:
                pid, name, on = clicked_peer
                phrase = input_text.strip()
                if not phrase:
                    last_net_event = "type a phrase first, then click a computer"
                elif not on:
                    last_net_event = f"{name} has its network switched off"
                else:
                    NET.send_to(pid, phrase)
                    last_net_event = f"▶ sent to {name}: {phrase[:30]}"
                    input_text = ""
                continue
            if NET is not None and net_btn.collidepoint(mx,my):
                NET.set_enabled(not NET.enabled)
                continue
            if speak_input_btn.collidepoint(mx,my):
                SPEAK_INPUT = not SPEAK_INPUT
                log(f"[INPUT-VOICE] Speak input {'ENABLED' if SPEAK_INPUT else 'DISABLED'}")
                continue
            if chord_toggle_btn.collidepoint(mx,my):
                ENABLE_RESPONSE_CHORDS = not ENABLE_RESPONSE_CHORDS
                status = "ENABLED" if ENABLE_RESPONSE_CHORDS else "DISABLED"
                log(f"[CHORDS] Response chord generation {status}")
                continue
            # toggle focus for text input
            if input_rect.collidepoint(mx,my):
                active_input = True
            else:
                active_input = False
            # check which slider clicked
            if MARGIN <= mx <= MARGIN + SL_W:
                # voice slider
                if S4_Y <= my <= S4_Y + SL_H and mx <= MARGIN + VOL_W:
                    dragging = ("voice", mx)
                elif S4_Y <= my <= S4_Y + SL_H and mx >= FX_X:
                    dragging = ("fx", mx)
                elif S1_Y <= my <= S1_Y + SL_H:
                    dragging = ("drone", mx)
                elif S2_Y <= my <= S2_Y + SL_H:
                    dragging = ("sem", mx)
                elif S3_Y <= my <= S3_Y + SL_H:
                    dragging = ("proc", mx)
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            dragging = None
        elif ev.type == pygame.MOUSEMOTION and dragging:
            name = dragging[0]
            mx,my = ev.pos
            if name == "voice":
                rel = (mx - MARGIN) / float(VOL_W)
            elif name == "fx":
                rel = (mx - FX_X) / float(FX_W)
            else:
                rel = (mx - MARGIN) / float(SL_W)
            rel = max(0.0, min(1.0, rel))
            # Scale slider position (0-1) to volume range (0-1.5)
            scaled_val = rel * SLIDER_MAX
            if name == "voice":
                voice_val = rel
                VOICE_MUL.time = 0.08; VOICE_MUL.setValue(scaled_val)
            elif name == "fx":
                VOICE_FX = round(rel * FX_MAX, 2)   # used by the next spoken phrase
            elif name == "drone":
                drone_val = rel
                DRONE_MUL.time = 0.08; DRONE_MUL.setValue(scaled_val)
            elif name == "sem":
                sem_val = rel
                SEMANTIC_MUL.time = 0.08; SEMANTIC_MUL.setValue(scaled_val)
            elif name == "proc":
                proc_val = rel
                PROCESS_MUL.time = 0.08; PROCESS_MUL.setValue(scaled_val)

    # periodic CPU poll
    if PSUTIL:
        if time.time() - last_cpu_check > 0.5:  # Check every 0.5s instead of 0.06s
            cpu_pct = psutil.cpu_percent(interval=None)
            last_cpu_check = time.time()
    else:
        cpu_pct = random.uniform(2, 12)

    # Log CPU usage for diagnostics (reduced frequency - every 30 seconds)
    current_time = int(time.time())
    if current_time != last_cpu_log and current_time % 30 == 0:
        log(f"[CPU] cpu_pct={cpu_pct:.1f}% | active_voices={len(_active)} | OLLAMA={OLLAMA_AVAILABLE}")
        last_cpu_log = current_time
    # DISABLED: Emergency mute causes glitches - audio buffering handles CPU spikes now
    # Large buffer (8192) + high latency pre-buffers enough audio to survive CPU peaks
    # if cpu_pct > 98.0:
    #     log(f"[CPU] High CPU: {cpu_pct:.1f}% (relying on audio buffer)")
    pass  # No emergency muting - let the audio buffer handle it

    # ball dynamics: grow with CPU and with number of active model voices
    active_model_energy = sum(1 for g in _active if g.get("end_time",0) > time.time())
    # scale ball radius: base + cpu influence * factor + model influence
    ball_radius = ball_radius_base + (cpu_pct * 2.2) + (active_model_energy * 14)
    # clamp to reasonable visual max (but user asked ~10x; base 60*10 = 600)
    ball_radius = max(40, min(600, ball_radius))

    # MIXER VISUALIZATION: Ball color based on active mixer channels
    # Get normalized activity levels (0-1) from each channel
    drone_activity = float(DRONE_MUL.value) / SLIDER_MAX  # Background drone (yellow/orange)
    sem_activity = float(SEMANTIC_MUL.value) / SLIDER_MAX  # User chords (pink/magenta)
    proc_activity = float(PROCESS_MUL.value) / SLIDER_MAX  # Ollama sounds (purple/violet)
    
    # Vibrant color palette for each channel
    DRONE_COLOR = (255, 180, 0)    # Orange/Yellow (warm background)
    SEM_COLOR = (255, 80, 140)     # Hot Pink (user input)
    PROC_COLOR = (0, 255, 200)     # Bright Cyan/Turquoise (Ollama)
    BASE_COLOR = (40, 40, 60)      # Dark blue base (idle)
    
    # Mix colors based on activity levels (additive color mixing)
    r = int(BASE_COLOR[0] + 
            DRONE_COLOR[0] * drone_activity * 0.4 +
            SEM_COLOR[0] * sem_activity * 0.4 +
            PROC_COLOR[0] * proc_activity * 0.4)
    g = int(BASE_COLOR[1] + 
            DRONE_COLOR[1] * drone_activity * 0.4 +
            SEM_COLOR[1] * sem_activity * 0.4 +
            PROC_COLOR[1] * proc_activity * 0.4)
    b = int(BASE_COLOR[2] + 
            DRONE_COLOR[2] * drone_activity * 0.4 +
            SEM_COLOR[2] * sem_activity * 0.4 +
            PROC_COLOR[2] * proc_activity * 0.4)
    
    # Clamp to valid RGB range
    r = max(0, min(255, r))
    g = max(0, min(255, g))
    b = max(0, min(255, b))
    
    # Smooth transition to new color
    ball_color = (
        int(ball_color[0] * 0.85 + r * 0.15),
        int(ball_color[1] * 0.85 + g * 0.15),
        int(ball_color[2] * 0.85 + b * 0.15)
    )

    # Scene label (kept for compatibility)
    scene = current_scene
    draw_ui(ball_radius, ball_color, cpu_pct, scene)

    prune_active()
    clock.tick(40)

# Clean shutdown
log("Shutting down ...")
# Each step separately: if one fails, the audio server must still be stopped.
# (A running pyo audio thread during Python's exit crashes the process on macOS.)
if is_recording:
    try:
        s.recstop()
        log(f"✓ Recording saved: {recording_file}")
    except Exception as e:
        log(f"Recording stop err: {e}")
try:
    s.stop()
    time.sleep(0.3)          # let the audio callback finish its last buffer
    s.shutdown()
    log("✓ Audio server stopped")
except Exception as e:
    log(f"Server shutdown err: {e}")
pygame.quit()
log("Exited. Bye.")
# Skip Python's slow object cleanup: pyo objects must not be finalized after the server is gone
sys.stdout.flush()
os._exit(0)

