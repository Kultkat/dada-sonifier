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
from datetime import datetime

# ensure virtualenv active; user should activate manually
# import audio and gui libraries
try:
    from pyo import *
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

# optional ollama
try:
    import ollama
    OLLAMA_AVAILABLE = True
except Exception:
    OLLAMA_AVAILABLE = False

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

# Coqui TTS (preferred for natural voice)
try:
    from TTS.api import TTS as CoquiTTS
    COQUI_TTS = True
    log("Coqui TTS available")
except Exception as e:
    COQUI_TTS = False
    log(f"Coqui TTS not available: {e}")

# pyttsx3 TTS (fallback)
try:
    import pyttsx3
    PYTTSX3 = True
except Exception:
    PYTTSX3 = False

# -------------------------
# Boot pyo server (must be before creating audio objects)
# -------------------------
def boot_server_try():
    # Try portaudio first; fallback to alsa
    try:
        s = Server(audio="portaudio", nchnls=2, duplex=0).boot()
        log("Server booted with portaudio")
    except Exception as e:
        log(f"PortAudio boot failed: {e}; trying ALSA")
        s = Server(audio="alsa", nchnls=2, duplex=0).boot()
        log("Server booted with ALSA")
    try:
        s.start()
        log("Server started")
    except Exception as e:
        log(f"Server.start() warning: {e}")
    # Log some server info for diagnostics
    try:
        log(f"Audio backend={s.getAudio()} sr={s.getSamplingRate()} buf={s.getBufferSize()}")
    except Exception:
        pass
    return s

s = boot_server_try()

# Quick audio self-test: short beep so we know output works
def _audio_beep():
    try:
        _env = Fader(fadein=0.003, fadeout=0.18, dur=0.22).play()
        Sine(freq=660, mul=0.12 * _env * MASTER_MUL).out()
        _active.append({"voices":[], "env": _env, "end_time": time.time()+0.6})
        log("Beep test triggered")
    except Exception as e:
        log(f"Beep failed: {e}")


# -------------------------
# Global controls (SigTo for smooth transitions)
# -------------------------
MASTER_MUL = SigTo(value=1.0, time=0.05, init=1.0)

DRONE_MUL = SigTo(value=0.6, time=0.3, init=0.6)
SEMANTIC_MUL = SigTo(value=0.7, time=0.3, init=0.7)
PROCESS_MUL = SigTo(value=0.5, time=0.3, init=0.5)
VOICE_MUL = SigTo(value=0.6, time=0.3, init=0.6)

# safety
MAX_ACTIVE_GROUPS = 14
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
    for i in range(1,5):
        det = random.uniform(0.995,1.005) * (1 + i*0.0015)
        osc = Sine(freq=base_freq * (i+0.5) * det, mul=mul_scale/(i))
        lfo = Sine(freq=random.uniform(0.005, 0.02), mul=random.uniform(0.002, 0.01), add=1.0)
        parts.append(osc * lfo)
    bp = Biquad(Noise(mul=mul_scale*1.2), freq=base_freq * random.uniform(1.5,2.8), q=random.uniform(0.8,2.2))
    sweep = Sine(freq=random.uniform(0.008,0.03), mul=base_freq*0.12, add=base_freq)
    bp = Biquad(bp, freq=sweep, q=1.2)
    return Mix(parts, voices=2) + bp

bg_layers = {
    "minimal": make_lively_cluster(20.0),
    "sea": make_lively_cluster(28.0),
    "forest": make_lively_cluster(26.0),
    "industrial": make_lively_cluster(30.0)
}

# Start routing: multiply by DRONE_MUL and MASTER_MUL and output
bg_outputs = {}
for name, obj in bg_layers.items():
    try:
        # keep reference to the multiplied object (but not assigning to variable that creates audio until needed)
        out = (obj * DRONE_MUL * MASTER_MUL).out()
        bg_outputs[name] = out
    except Exception as e:
        log(f"Warning: could not .out() bg layer {name}: {e}")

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
    for midi_val, cents in chord:
        freq = midi_to_freq_with_cents(midi_val, cents)
        sig = SigTo(value=freq, time=glide, init=freq)
        r = random.random()
        if r < 0.25:
            pluck = Blit(freq=sig*random.uniform(0.995,1.005), harms=random.randint(4,8), mul=0.045)
            pad = SuperSaw(freq=sig*0.5, detune=random.uniform(0.08,0.3), bal=0.36, mul=0.03)
            src = (pluck + pad) * env * SEMANTIC_MUL * MASTER_MUL
        elif r < 0.55:
            s1 = Sine(freq=sig*0.5, mul=0.05)
            n1 = Biquad(Noise(mul=0.02), freq=sig*random.uniform(1.3,2.4), q=1.8)
            src = (s1 + n1) * env * SEMANTIC_MUL * MASTER_MUL
        else:
            if color == "cold":
                src = FM(carrier=sig, ratio=random.uniform(1.8,2.6), index=random.uniform(2.5,6.0), mul=0.06) * env * SEMANTIC_MUL * MASTER_MUL
            elif color == "metal":
                src = FM(carrier=sig, ratio=random.uniform(3.0,5.0), index=random.uniform(6.0,12.0), mul=0.07) * env * SEMANTIC_MUL * MASTER_MUL
            else:
                src = SuperSaw(freq=sig, detune=random.uniform(0.12,0.36), bal=0.42, mul=0.05) * env * SEMANTIC_MUL * MASTER_MUL
        panpos = random.random()
        out = Pan(src, pan=panpos).out()
        Delay(out, delay=random.uniform(0.25,1.0), feedback=random.uniform(0.25,0.6), mul=0.6).out()
        Freeverb(out, size=random.uniform(0.9,0.98), damp=random.uniform(0.45,0.7), bal=random.uniform(0.2,0.45)).out()
        voices.append({"src": src, "out": out})
    _active.append({"voices": voices, "env": env, "end_time": time.time()+dur+1.0})
    log(f"PLAY word='{word}' dur={dur:.2f} root={root_midi} micro={micro}")
    time.sleep(dur * 0.45)

# -------------------------
# Model (LLM) sonification - process layer
# -------------------------
def sonify_model_response(resp_text):
    if not resp_text:
        return
    toks = re.findall(r'\w+', resp_text)
    n = len(toks)
    parts = min(6, max(2, n//6))
    dur = max(3.0, min(30.0, n*0.18))
    env = Fader(fadein=0.6, fadeout=dur*0.6, dur=dur).play()
    voices = []
    for i in range(parts):
        mid = 48 + (i*3) + (n % 12)
        cents = random.uniform(-6,6)
        freq = midi_to_freq_with_cents(mid, cents)
        sig = SigTo(value=freq, time=max(0.8, dur*0.12), init=freq)
        pad = SuperSaw(freq=sig*0.5, detune=random.uniform(0.06,0.18), bal=0.36, mul=0.05)
        arp = Sine(freq=sig*random.uniform(0.25,1.0), mul=0.02)
        bp = Biquad(Noise(mul=0.02), freq=freq*random.uniform(1.2,2.2), q=1.8)
        src = (pad + arp + bp) * env * PROCESS_MUL * MASTER_MUL
        p = Pan(src, pan=random.random()).out()
        Freeverb(p, size=0.98, damp=0.6, bal=0.55).out()
        voices.append({"src": src, "out": p})
    _active.append({"voices": voices, "env": env, "end_time": time.time()+dur+1.0})
    log(f"MODEL_SONIFY tokens={n} parts={parts} dur={dur:.1f}")

# -------------------------
# TTS: Coqui (preferred) or pyttsx3 -> wav -> SfPlayer -> effects
# -------------------------

# Global Coqui model (lazy init)
_coqui_model = None

def get_coqui_model():
    global _coqui_model
    if _coqui_model is None and COQUI_TTS:
        try:
            # Use a fast multilingual model; adjust as needed
            _coqui_model = CoquiTTS(model_name="tts_models/en/ljspeech/tacotron2-DDC", progress_bar=False, gpu=False)
            log("Coqui model loaded: tts_models/en/ljspeech/tacotron2-DDC")
        except Exception as e:
            log(f"Coqui model load failed: {e}")
    return _coqui_model

def synthesize_tts_to_wav(text, filename, rate=150, voice_idx=None):
    # Try Coqui first (more natural)
    if COQUI_TTS:
        try:
            model = get_coqui_model()
            if model:
                model.tts_to_file(text=text, file_path=filename)
                log(f"Coqui TTS: '{text[:40]}...'")
                return True
        except Exception as e:
            log(f"Coqui TTS failed: {e}, falling back to pyttsx3")
    
    # Fallback to pyttsx3
    if PYTTSX3:
        try:
            engine = pyttsx3.init()
            try:
                engine.setProperty('rate', rate)
                if voice_idx is not None:
                    engine.setProperty('voice', voice_idx)
            except Exception:
                pass
            engine.save_to_file(text, filename)
            engine.runAndWait()
            engine.stop()
            log(f"pyttsx3 TTS: '{text[:40]}...'")
            return True
        except Exception as e:
            log(f"pyttsx3 TTS failed: {e}")
            return False
    
    log("No TTS engine available")
    return False

def play_tts_wav_via_pyo(filepath, route_through_fx=True, pitch_shift_cents=0):
    # Play the WAV through pyo SfPlayer and apply small effects; controlled by VOICE_MUL
    try:
        sf = SfPlayer(filepath, speed=1.0, loop=False, mul=VOICE_MUL * MASTER_MUL)
        # optionally pitch shift by playing at different speed
        if pitch_shift_cents != 0:
            speed = 2 ** (pitch_shift_cents/1200.0)
            sf.speed = speed
        p = Pan(sf, pan=random.random()).out()
        # effects chain
        d = Delay(p, delay=random.uniform(0.12,0.55), feedback=random.uniform(0.18,0.5), mul=0.7).out()
        Freeverb(d, size=random.uniform(0.85,0.98), damp=random.uniform(0.4,0.7), bal=random.uniform(0.2,0.6)).out()
        _active.append({"voices":[sf], "env": None, "end_time": time.time()+10.0})
    except Exception as e:
        log(f"play_tts_via_pyo failed: {e}")

def tts_worker_then_play(text, route_fx=True):
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    wav_path = tmp.name
    # random expressive choices for voice rate/attitude
    rate = random.randint(110, 190)
    pitch_cents = random.choice([0, -30, 20, -10, 10]) if random.random() < 0.3 else 0
    ok = synthesize_tts_to_wav(text, wav_path, rate=rate)
    if ok:
        if route_fx:
            play_tts_wav_via_pyo(wav_path, route_through_fx=True, pitch_shift_cents=pitch_cents)
        else:
            # play via system (aplay) if available
            try:
                subprocess.run(["aplay", wav_path], check=False)
            except Exception:
                # fallback to direct pyttsx3 speak (blocking)
                try:
                    engine = pyttsx3.init()
                    engine.say(text); engine.runAndWait(); engine.stop()
                except Exception:
                    pass
    else:
        log("TTS failed to synthesize WAV")
    # optionally remove wav after time
    try:
        time.sleep(6)
        os.unlink(wav_path)
    except Exception:
        pass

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
            resp = ollama.chat(model="tinyllama:latest", messages=[{"role":"user","content":f"Return short keywords for tone, speed, octave, micro yes/no, scene preference for: {text}"}])
            content = ""
            if hasattr(resp, "message") and hasattr(resp.message, "content"):
                content = resp.message.content.lower()
            else:
                content = str(resp).lower()
            info["raw"] = content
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
            log(f"Ollama analyze failed: {e}")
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

    # Speak the user input immediately (Coqui or pyttsx3) so voice is heard during processing
    tts_should_route = True  # always route through FX for richer sound
    if COQUI_TTS or PYTTSX3:
        threading.Thread(target=tts_worker_then_play, args=(text, tts_should_route), daemon=True).start()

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
            log("Ollama: generating response...")
            resp = ollama.chat(model="tinyllama:latest", messages=[{"role":"user","content":text}])
            content = ""
            if hasattr(resp, "message") and hasattr(resp.message, "content"):
                content = resp.message.content
            else:
                content = str(resp)
            log(f"Ollama response: {content[:100]}...")
            
            # Speak the model response immediately (more likely to hear with Coqui)
            if (COQUI_TTS or PYTTSX3) and random.random() < 0.6:  # increased probability
                threading.Thread(target=tts_worker_then_play, args=(content, True), daemon=True).start()
            
            # Sonify model response as process layer
            sonify_model_response(content)
        except Exception as e:
            log(f"Ollama error: {e}")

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
    txt_surface = font.render(input_text, True, (240,240,240))
    screen.blit(txt_surface, (input_rect.x+8, input_rect.y+8))

    # CPU and scene
    screen.blit(small.render(f"CPU {cpu_pct:.1f}%  Scene: {scene_label}", True, (200,200,200)), (MARGIN, 20))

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
            if ev.key == pygame.K_b:  # beep
                _audio_beep()
                continue
            if ev.key == pygame.K_m:  # master mute toggle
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
        if time.time() - last_cpu_check > 0.06:
            cpu_pct = psutil.cpu_percent(interval=None)
            last_cpu_check = time.time()
    else:
        cpu_pct = random.uniform(2, 12)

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

