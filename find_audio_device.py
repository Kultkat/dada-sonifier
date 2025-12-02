#!/usr/bin/env python3
"""Test which pyo audio device actually produces sound"""
import time
from pyo import Server, Sine, Fader

# Test devices that are OUTPUT capable
test_devices = [
    (0, "HDA Intel PCH: ALC257 Analog (plughw:0,0)"),
    (4, "sysdefault"),
    (13, "pulse"),
    (18, "default"),
]

print("Testing audio output devices...")
print("Listen for a 660Hz beep on each device.\n")

for device_id, device_name in test_devices:
    print(f"\n{'='*60}")
    print(f"Testing Device {device_id}: {device_name}")
    print(f"{'='*60}")
    
    try:
        s = Server(audio="portaudio", nchnls=2, duplex=0, sr=48000, buffersize=2048)
        s.setOutputDevice(device_id)
        s.boot()
        s.start()
        time.sleep(0.2)
        
        print(f"  Playing beep...")
        env = Fader(fadein=0.01, fadeout=0.1, dur=0.9).play()
        sine = Sine(freq=660, mul=0.4 * env).out()
        time.sleep(1.5)
        
        s.stop()
        s.shutdown()
        time.sleep(0.3)
        
        response = input(f"  Did you hear the beep on device {device_id}? (y/n): ").strip().lower()
        if response == 'y':
            print(f"\n✓ FOUND IT! Device {device_id} works: {device_name}")
            print(f"\nUpdate generate_sound.py line ~123 to use:")
            print(f"  portaudio_device = {device_id}")
            break
    except Exception as e:
        print(f"  ✗ Error with device {device_id}: {e}")
        try:
            s.shutdown()
        except:
            pass
else:
    print("\n⚠ No working device found. Check:")
    print("  - System volume")
    print("  - Speaker selection in system settings")
    print("  - Run: pactl list sinks")
