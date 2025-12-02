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
try:
    from pyo import Server, pa_list_devices, pa_get_default_output, SigTo, Sine, Biquad, Noise, Mix, SfPlayer, Pan, Delay, Freeverb, Fader, FM, SuperSaw, Blit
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
LOGFILE = "sound_v20.log"
def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}")
    try:
        with open(LOGFILE, "a") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass

log("Starting Semantic Dada Sonifier v20")

# optional ollama
try:
    import ollama
    OLLAMA_AVAILABLE = True
    log("✓ Ollama import successful - LLM features enabled")
except Exception as e:
    OLLAMA_AVAILABLE = False
    log(f"✗ Ollama import failed: {e} - LLM features disabled, using heuristics only")
# TTS completely disabled to fix audio issues
COQUI_TTS = False
PYTTSX3 = False
log("✗ TTS completely disabled (Coqui and pyttsx3) - audio-only mode")
print("TTS disabled - audio-only mode", flush=True)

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
    # Use PortAudio device 4 (sysdefault) for better PipeWire compatibility
    portaudio_device = 4  # Changed from 13 (pulse) to 4 (sysdefault)
    server_kwargs = {"sr": 48000, "buffersize": 2048}
    attempts = [
        ("portaudio", portaudio_device, 2),  # Force device 13, stereo
        ("portaudio", portaudio_device, 1),  # Force device 13, mono
        ("alsa", "default", 2),             # ALSA default stereo
        ("alsa", "default", 1),             # ALSA default mono
        ("offline", None, 2),                # Offline mode as last resort (no audio)
    ]

    for backend, device, nchnls in attempts:
        try:
            # Add sr and buffersize for better compatibility
            s = Server(audio=backend, nchnls=nchnls, duplex=0, **server_kwargs)
            # device: int for PortAudio index, or string for ALSA name
            if backend == "portaudio":
                try:
                    s.setOutputDevice(portaudio_device)
                    log(f"setOutputDevice({portaudio_device}) succeeded for portaudio")
                except Exception as e:
                    log(f"setOutputDevice({portaudio_device}) failed: {e}")
            elif device is not None:
                try:
                    s.setOutputDevice(device)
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
MASTER_MUL = SigTo(value=1.0, time=0.05, init=1.0)

DRONE_MUL = SigTo(value=0.6, time=0.3, init=0.6)
SEMANTIC_MUL = SigTo(value=0.7, time=0.3, init=0.7)
PROCESS_MUL = SigTo(value=0.5, time=0.3, init=0.5)
VOICE_MUL = SigTo(value=0.6, time=0.3, init=0.6)

# safety
MAX_ACTIVE_GROUPS = 6  # Lowered to reduce CPU load
_active = []

letters_to_midi = {chr(i+97): 60 + i for i in range(26)}
HARD_LETTERS = set("tkpdqrg")
PERC_WORDS = set(["beat","kick","slap","drum","drums","rock","snare","bass","clap","tom"])
POLY_TRIGGERS = set(["mix","blend","combine","together","poly","melt"])

random.seed()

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

# TEMPORARILY DISABLED - these complex background layers may be causing audio issues
# Uncomment when audio is working reliably
# bg_layers = {
#     "minimal": make_lively_cluster(20.0),
#     "sea": make_lively_cluster(28.0),
#     "forest": make_lively_cluster(26.0),
#     "industrial": make_lively_cluster(30.0)
# }
# 
# # Start routing: multiply by DRONE_MUL and MASTER_MUL and output
# for name, obj in bg_layers.items():
#     try:
#         out = (obj * DRONE_MUL * MASTER_MUL).out()
#         bg_outputs[name] = out
#     except Exception as e:
#         log(f"Warning: could not .out() bg layer {name}: {e}")

log("[INIT] Background layers disabled for testing")

# Trigger a short beep to verify audio path on startup
_audio_beep()

current_scene = "minimal"

def morph_to_scene(target, strength=0.9, time_sec=2.0):
    global current_scene
    log(f"Morph scene -> {target}")
    current_scene = target
    # set general drone multiplier according to scene as simple heuristic
    if target == "minimal": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.55)
    elif target == "sea": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.85)
    elif target == "forest": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.72)
    elif target == "industrial": DRONE_MUL.time=time_sec; DRONE_MUL.setValue(0.9)

# -------------------------
# Helper functions: pruning, midi->freq
# -------------------------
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
        src = (sine + noise) * PROCESS_MUL * MASTER_MUL
    elif kind in ("snare","clap"):
        noise = Biquad(Noise(mul=loud*0.9), freq=random.uniform(2000,4500), q=0.7) * env
        ton = Sine(freq=random.uniform(200,420), mul=loud*0.18) * env
        src = (noise + ton) * PROCESS_MUL * MASTER_MUL
    else:
        src = FM(carrier=random.uniform(120,520), ratio=random.uniform(1.5,3.0), index=random.uniform(2,6), mul=loud) * env * PROCESS_MUL * MASTER_MUL
    if pan is None: pan = random.random()
    Pan(src, pan=pan).out()
    _active.append({"voices":[src], "env": env, "end_time": time.time()+1.0})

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
    r = random.random()
    if r < 0.30: return [0,4,7,11]     # maj7
    if r < 0.50: return [0,4,7,11,14]  # maj9
    if r < 0.75: return [0,3,7,10]     # min7
    if r < 0.85: return [0,3,6,9]      # dim
    return sorted([random.randint(0,12) for _ in range(random.randint(3,6))])

def build_and_play_chord(word, color="neutral", octave_hint=0, micro=False, tempo_scale=1.0):
    prune_active(); ensure_capacity()
    
    # SIMPLIFIED VERSION - Create simpler, lighter sounds to prevent audio overload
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
    base_dur = max(1.0, min(len(word)*0.45, 10.0))
    dur = base_dur / tempo_scale
    env = Fader(fadein=0.12, fadeout=dur*0.45, dur=dur).play()
    glide = max(0.5, dur*0.22)
    voices = []
    
    # LIMIT to first 2 notes only to reduce audio load
    for midi_val, cents in chord[:2]:  # Only use first 2 notes
        freq = midi_to_freq_with_cents(midi_val, cents)
        sig = SigTo(value=freq, time=glide, init=freq)
        # Use simple Sine instead of complex synthesis
        src = Sine(freq=sig, mul=0.08) * env * SEMANTIC_MUL * MASTER_MUL
        panpos = random.random()
        out = Pan(src, pan=panpos).out()
        # Skip Delay and Freeverb to reduce audio processing load
        voices.append({"src": src, "out": out})
    
    _active.append({"voices": voices, "env": env, "end_time": time.time()+dur+1.0})
    log(f"PLAY word='{word}' dur={dur:.2f} root={root_midi} micro={micro} (simplified)")
    time.sleep(dur * 0.45)

# -------------------------
# Model (LLM) sonification - process layer (SIMPLIFIED)
# -------------------------
def sonify_model_response(resp_text):
    if not resp_text:
        return
    toks = re.findall(r'\w+', resp_text)
    n = len(toks)
    parts = min(3, max(1, n//8))  # Reduced from 6 to 3 parts max
    dur = max(2.0, min(15.0, n*0.15))  # Shorter duration
    env = Fader(fadein=0.6, fadeout=dur*0.6, dur=dur).play()
    voices = []
    
    # SIMPLIFIED: Use simple crackling noise texture instead of complex synthesis
    for i in range(parts):
        mid = 48 + (i*5) + (n % 12)
        freq = midi_to_freq_with_cents(mid, 0)
        # Create "crackling" effect with filtered noise and sine
        bp = Biquad(Noise(mul=0.03), freq=freq*random.uniform(1.5,2.5), q=2.5)
        sine = Sine(freq=freq*random.uniform(0.5,1.5), mul=0.02)
        src = (bp + sine) * env * PROCESS_MUL * MASTER_MUL
        p = Pan(src, pan=random.random()).out()
        # Skip Freeverb to reduce processing
        voices.append({"src": src, "out": p})
    
    _active.append({"voices": voices, "env": env, "end_time": time.time()+dur+1.0})
    log(f"MODEL_SONIFY tokens={n} parts={parts} dur={dur:.1f} (simplified crackling)")

# -------------------------
# TTS: Coqui (preferred) or pyttsx3 -> wav -> SfPlayer -> effects
# -------------------------

# Global Coqui model (lazy init)
_coqui_model = None

def get_coqui_model():
    return None  # Coqui TTS disabled

def synthesize_tts_to_wav(text, filename, rate=150, voice_idx=None):
    # TTS completely disabled to fix audio issues
    log(f"[TTS] DISABLED - skipping TTS for: '{text[:40]}...'")
    return False

def play_tts_wav_via_pyo(filepath, route_through_fx=True, pitch_shift_cents=0):
    # TTS completely disabled to fix audio issues
    log(f"[TTS] DISABLED - skipping playback")
    return

def tts_worker_then_play(text, route_fx=True):
    # TTS completely disabled to fix audio issues
    log(f"[TTS] DISABLED - skipping worker thread for: '{text[:40]}...'")
    return

# -------------------------
# Semantics analyzer (ollama if available, otherwise heuristics)
# -------------------------
def analyze_semantics(text):
    info = {"color":"neutral","speed":None,"octave":None,"micro":False,"scene":None,"raw":""}
    t = text.lower()
    if "micro" in t or "microtonal" in t:
        info["micro"] = True
    if OLLAMA_AVAILABLE:
        try:
            log(f"[Ollama] Calling semantic analysis for: '{text[:50]}...'")
            resp = ollama.chat(model="tinyllama:latest", messages=[{"role":"user","content":f"Return short keywords for tone, speed, octave, micro yes/no, scene preference for: {text}"}])
            content = ""
            if hasattr(resp, "message") and hasattr(resp.message, "content"):
                content = resp.message.content.lower()
            else:
                content = str(resp).lower()
            info["raw"] = content
            log(f"[Ollama] Response: {content[:100]}...")
            if "cold" in content: info["color"]="cold"
            if "warm" in content: info["color"]="warm"
            if "industrial" in content or "metal" in content: info["color"]="metal"
            if "fast" in content: info["speed"]="fast"
            if "slow" in content: info["speed"]="slow"
            if "low" in content: info["octave"]="low"
            if "high" in content: info["octave"]="high"
            if "sea" in content: info["scene"]="sea"
            if "forest" in content: info["scene"]="forest"
        except Exception as e:
            log(f"✗ Ollama analyze failed: {e}")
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
# Punctuation inhale -> actual silence via MASTER_MUL
# -------------------------
def inhale(short=True):
    if short:
        MASTER_MUL.time = 0.03
        MASTER_MUL.setValue(0.0)
        time.sleep(0.16)
        MASTER_MUL.time = 0.5
        MASTER_MUL.setValue(1.0)
    else:
        MASTER_MUL.time = 0.05
        MASTER_MUL.setValue(0.0)
        time.sleep(0.6)
        MASTER_MUL.time = 1.0
        MASTER_MUL.setValue(1.0)

# -------------------------
# Top-level semantic sonify (runs in background so GUI stays responsive)
# -------------------------
def semantic_sonify(text):
    prune_active()
    info = analyze_semantics(text)
    if info.get("scene"):
        morph_to_scene(info["scene"], strength=0.9, time_sec=1.8)
    speed = info.get("speed")
    tempo_scale = 1.4 if speed == "fast" else (0.6 if speed == "slow" else 1.0)
    micro = info.get("micro", False)

    # Play the TTS voice first, blocking, so it is always heard
    if COQUI_TTS or PYTTSX3:
        tts_worker_then_play(text, True)  # not in a thread, so it blocks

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
                Pan(blip * PROCESS_MUL * MASTER_MUL, pan=random.random()).out()
                _active.append({"voices":[blip], "env": p_env, "end_time": time.time() + 0.8})
                time.sleep(0.03)
        build_and_play_chord(tok, color=info.get("color","neutral"), octave_hint=(1 if info.get("octave")=="high" else (-1 if info.get("octave")=="low" else 0)), micro=micro, tempo_scale=tempo_scale)
        time.sleep(0.12)

    # if Ollama available, also sonify model response and speak it
    if OLLAMA_AVAILABLE:
        try:
            log(f"[Ollama] Generating conversational response for: '{text[:50]}...'")
            resp = ollama.chat(model="tinyllama:latest", messages=[{"role":"user","content":text}])
            content = ""
            if hasattr(resp, "message") and hasattr(resp.message, "content"):
                content = resp.message.content
            else:
                content = str(resp)
            log(f"[Ollama] ✓ Got response ({len(content)} chars): {content[:100]}...")
            
            # Speak the model response immediately (more likely to hear with Coqui)
            if (COQUI_TTS or PYTTSX3) and random.random() < 0.6:  # increased probability
                threading.Thread(target=tts_worker_then_play, args=(content, True), daemon=True).start()
            
            # Sonify model response as process layer
            sonify_model_response(content)
        except Exception as e:
            log(f"✗ [Ollama] Error generating response: {e}")
    else:
        log("[Ollama] Not available - skipping LLM response generation")

# -------------------------
# Pygame UI: big window + ball + sliders + text input box
# -------------------------
pygame.init()
WIDTH, HEIGHT = 1000, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Semantic Dada Sonifier — v20 Mixer (Big Ball)")
font = pygame.font.SysFont("DejaVuSans", 18)
small = pygame.font.SysFont("DejaVuSans", 14)

# slider layout
SL_W = 620; SL_H = 20; MARGIN = 40
S1_Y = 640; S2_Y = 700; S3_Y = 760; S4_Y = 580  # voice slider placed above
KNOB_R = 10

# text input box
input_rect = pygame.Rect(40, 520, 860, 40)
active_input = False
input_text = ""
# Audio test button
audio_test_btn = pygame.Rect(MARGIN + SL_W + 80, 580, 140, 35)

# slider values (0..1)
drone_val = float(DRONE_MUL.value)
sem_val = float(SEMANTIC_MUL.value)
proc_val = float(PROCESS_MUL.value)
voice_val = float(VOICE_MUL.value)
voice_muted = False

dragging = None
running = True

def draw_ui(ball_radius, ball_color, cpu_pct, scene_label):
    screen.fill((12,12,16))
    # big ball centered with random drift
    pygame.draw.circle(screen, ball_color, (WIDTH//2, HEIGHT//3), int(ball_radius))
    # Audio test button
    btn_color = (50,100,120)
    pygame.draw.rect(screen, btn_color, audio_test_btn, border_radius=5)
    pygame.draw.rect(screen, (120,180,200), audio_test_btn, width=2, border_radius=5)
    btn_txt = small.render("Audio Test", True, (240,240,240))
    screen.blit(btn_txt, (audio_test_btn.x + 18, audio_test_btn.y + 10))

    # draw sliders
    # Voice slider
    screen.blit(font.render("VOICE (TTS) Vol", True, (230,230,230)), (MARGIN, S4_Y - 24))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S4_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (140,200,240), (MARGIN, S4_Y, int(SL_W*voice_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*voice_val), S4_Y + SL_H//2), KNOB_R)

    # Drone slider
    screen.blit(font.render("DRONE", True, (200,200,200)), (MARGIN, S1_Y - 24))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S1_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (120,180,160), (MARGIN, S1_Y, int(SL_W*drone_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*drone_val), S1_Y + SL_H//2), KNOB_R)

    # Semantic slider
    screen.blit(font.render("SEMANTIC", True, (200,200,200)), (MARGIN, S2_Y - 24))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S2_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (200,140,140), (MARGIN, S2_Y, int(SL_W*sem_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*sem_val), S2_Y + SL_H//2), KNOB_R)

    # Process slider
    screen.blit(font.render("PROCESS (LLM)", True, (200,200,200)), (MARGIN, S3_Y - 24))
    pygame.draw.rect(screen, (45,45,55), (MARGIN, S3_Y, SL_W, SL_H))
    pygame.draw.rect(screen, (160,160,220), (MARGIN, S3_Y, int(SL_W*proc_val), SL_H))
    pygame.draw.circle(screen, (240,240,240), (MARGIN + int(SL_W*proc_val), S3_Y + SL_H//2), KNOB_R)

    # label values
    screen.blit(small.render(f"VOICE {voice_val:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S4_Y))
    screen.blit(small.render(f"DRONE {drone_val:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S1_Y))
    screen.blit(small.render(f"SEM {sem_val:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S2_Y))
    screen.blit(small.render(f"PROC {proc_val:.2f}", True, (200,200,200)), (MARGIN + SL_W + 12, S3_Y))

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
    # Show audio backend in top-right
    backend_info = f"Audio: {AUDIO_BACKEND}"
    screen.blit(small.render(backend_info, True, (160,160,180)), (WIDTH - 200, 20))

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

while running:
    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False
        elif ev.type == pygame.KEYDOWN:
            # quick controls for audio diagnostics
            if (not active_input) and ev.key == pygame.K_b:  # beep (when not typing)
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
            # Audio test button click
            if audio_test_btn.collidepoint(mx,my):
                log(f"Audio test clicked (backend={AUDIO_BACKEND})")
                _audio_beep()
                continue
            # toggle focus for text input
            if input_rect.collidepoint(mx,my):
                active_input = True
            else:
                active_input = False
            # check which slider clicked
            if MARGIN <= mx <= MARGIN + SL_W:
                # voice slider
                if S4_Y <= my <= S4_Y + SL_H:
                    dragging = ("voice", mx)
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
            rel = (mx - MARGIN) / float(SL_W)
            rel = max(0.0, min(1.0, rel))
            if name == "voice":
                voice_val = rel
                VOICE_MUL.time = 0.08; VOICE_MUL.setValue(voice_val)
            elif name == "drone":
                drone_val = rel
                DRONE_MUL.time = 0.08; DRONE_MUL.setValue(drone_val)
            elif name == "sem":
                sem_val = rel
                SEMANTIC_MUL.time = 0.08; SEMANTIC_MUL.setValue(sem_val)
            elif name == "proc":
                proc_val = rel
                PROCESS_MUL.time = 0.08; PROCESS_MUL.setValue(proc_val)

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
    # Emergency CPU cap: if CPU > 90%, mute all multipliers
    if cpu_pct > 90.0:
        if MASTER_MUL.value > 0.01:
            MASTER_MUL.setValue(0.0)
            log("[CPU] Emergency mute: CPU > 90%")
    elif MASTER_MUL.value == 0.0 and cpu_pct < 60.0:
        MASTER_MUL.setValue(1.0)
        log("[CPU] Unmuted: CPU normalized")

    # ball dynamics: grow with CPU and with number of active model voices
    active_model_energy = sum(1 for g in _active if g.get("end_time",0) > time.time())
    # scale ball radius: base + cpu influence * factor + model influence
    ball_radius = ball_radius_base + (cpu_pct * 2.2) + (active_model_energy * 14)
    # clamp to reasonable visual max (but user asked ~10x; base 60*10 = 600)
    ball_radius = max(40, min(600, ball_radius))

    # ball color shifts based on scene and subtle LFO
    scene = current_scene
    if scene == "sea":
        target_color = (90,160,200)
    elif scene == "forest":
        target_color = (120,190,140)
    elif scene == "industrial":
        target_color = (180,170,160)
    else:
        target_color = (100,150,220)
    # slowly tween color
    r = int((ball_color[0]*0.9 + target_color[0]*0.1))
    g = int((ball_color[1]*0.9 + target_color[1]*0.1))
    b = int((ball_color[2]*0.9 + target_color[2]*0.1))
    ball_color = (r,g,b)

    draw_ui(ball_radius, ball_color, cpu_pct, scene)

    prune_active()
    clock.tick(40)

# Clean shutdown
log("Shutting down ...")
try:
    s.stop(); s.shutdown()
except Exception as e:
    log(f"Server shutdown err: {e}")
pygame.quit()
log("Exited v20. Bye.")

