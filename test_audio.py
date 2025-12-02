#!/usr/bin/env python3
"""Quick test to verify pyo audio output is working"""
import time
import sys

print("Testing pyo audio output...")

try:
    from pyo import Server, Sine, Fader
    print("✓ pyo imported")
except Exception as e:
    print(f"✗ pyo import failed: {e}")
    sys.exit(1)

# Boot server
try:
    s = Server(audio="portaudio", nchnls=2, duplex=0, sr=48000, buffersize=2048)
    s.setOutputDevice(13)  # Same device as main program
    s.boot()
    s.start()
    print(f"✓ Server booted and started")
    time.sleep(0.2)
except Exception as e:
    print(f"✗ Server boot failed: {e}")
    sys.exit(1)

# Test beep
try:
    print("Playing 660Hz beep for 1 second...")
    env = Fader(fadein=0.01, fadeout=0.1, dur=0.9).play()
    sine = Sine(freq=660, mul=0.3 * env).out()
    time.sleep(1.2)
    print("✓ Beep played (did you hear it?)")
except Exception as e:
    print(f"✗ Beep failed: {e}")
    sys.exit(1)

# Cleanup
try:
    s.stop()
    s.shutdown()
    print("✓ Server shutdown complete")
except Exception as e:
    print(f"Warning during shutdown: {e}")

print("\nIf you heard a beep, pyo audio is working!")
print("If not, check:")
print("  - System volume is up")
print("  - Correct audio device selected")
print("  - PulseAudio/PipeWire is running")
