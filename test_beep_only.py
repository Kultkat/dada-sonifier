#!/usr/bin/env python3
"""
Simple beep test - no TTS, just audio beep
"""
import time
from pyo import Server, Fader, Sine

print("Starting audio server...")
s = Server(duplex=0, audio='portaudio')
s.setOutputDevice(4)  # sysdefault
s.boot()
s.start()

print("Playing beep...")
env = Fader(fadein=0.01, fadeout=0.2, dur=0.6).play()
sine = Sine(freq=660, mul=0.5 * env).out()

print("Beep should be playing now!")
time.sleep(1.5)

print("Stopping...")
s.stop()
s.shutdown()
print("Done!")
