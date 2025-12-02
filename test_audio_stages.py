#!/usr/bin/env python3
"""
Step-by-step audio test to find where things break
"""
import time
import sys

print("=" * 60)
print("STAGE 1: Testing pyo alone (like test_beep_only.py)")
print("=" * 60)
from pyo import Server, Fader, Sine

s = Server(duplex=0, audio='portaudio')
s.setOutputDevice(4)
s.boot()
s.start()

print("Playing STAGE 1 beep...")
env = Fader(fadein=0.01, fadeout=0.2, dur=0.6).play()
sine = Sine(freq=660, mul=0.5 * env).out()
time.sleep(1.5)
print("Did you hear STAGE 1 beep? (y/n): ", end='')
sys.stdout.flush()

# Don't wait for input, just continue
print("\n")

print("=" * 60)
print("STAGE 2: Testing with SigTo (mixer variables)")
print("=" * 60)
from pyo import SigTo

# Create mixer variables like the main program
MASTER_MUL = SigTo(value=0.9, time=0.05)
DRONE_MUL = SigTo(value=0.3, time=0.05)

print("Playing STAGE 2 beep with SigTo...")
env2 = Fader(fadein=0.01, fadeout=0.2, dur=0.6).play()
sine2 = Sine(freq=770, mul=0.5 * env2 * MASTER_MUL).out()
time.sleep(1.5)
print("Did you hear STAGE 2 beep? (different pitch)")

print("\n")
print("=" * 60)
print("STAGE 3: Testing with pygame initialized")
print("=" * 60)
import pygame
pygame.init()
screen = pygame.display.set_mode((400, 300))
pygame.display.set_caption("Audio Test Stage 3")

print("Playing STAGE 3 beep with pygame running...")
env3 = Fader(fadein=0.01, fadeout=0.2, dur=0.6).play()
sine3 = Sine(freq=880, mul=0.5 * env3 * MASTER_MUL).out()
time.sleep(1.5)
print("Did you hear STAGE 3 beep? (highest pitch)")

print("\n")
print("=" * 60)
print("STAGE 4: Testing with pygame event loop")
print("=" * 60)
print("Playing STAGE 4 beep while pygame event loop runs...")
env4 = Fader(fadein=0.01, fadeout=0.2, dur=0.6).play()
sine4 = Sine(freq=550, mul=0.5 * env4 * MASTER_MUL).out()

# Run pygame event loop for 2 seconds
start = time.time()
while time.time() - start < 2:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            break
    pygame.display.flip()
    time.sleep(0.01)

print("Did you hear STAGE 4 beep? (lowest pitch)")

print("\n")
print("=" * 60)
print("RESULTS SUMMARY")
print("=" * 60)
print("If you heard:")
print("  STAGE 1 (660Hz) ✓ - Basic pyo works")
print("  STAGE 2 (770Hz) ✓ - SigTo mixer works")
print("  STAGE 3 (880Hz) ✓ - Pygame init doesn't break audio")
print("  STAGE 4 (550Hz) ✓ - Pygame event loop doesn't break audio")
print()
print("If you DIDN'T hear a stage, that's where the problem is!")
print("=" * 60)

pygame.quit()
s.stop()
s.shutdown()
print("Test complete!")
