#!/usr/bin/env python3
"""
sonify_csv.py — Play a CSV dataset as sound using pyo sine waves.

Usage:
    python src/sonify_csv.py data.csv --freq-col temperature --amp-col pressure
    python src/sonify_csv.py data.csv --freq-col 0          # column by index
    python src/sonify_csv.py --demo                          # built-in demo data

Keys during playback:
    SPACE  — pause / resume
    R      — restart from beginning
    UP/DN  — speed up / slow down
    Q/ESC  — quit

Requires: pyo (audio), pygame (minimal UI for keyboard control)
"""

import argparse
import sys
import time
import math
import os

# add src/ to path so data_scaler is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_scaler import DataScaler


def make_demo_csv(path="/tmp/sonify_demo.csv"):
    """Generate a small demo CSV with sine-wave-shaped data."""
    import csv
    rows = []
    for i in range(80):
        t = i / 80.0
        temp = 15 + 10 * math.sin(2 * math.pi * t)          # 5–25 range
        pressure = 1013 + 20 * math.cos(4 * math.pi * t)     # oscillating
        humidity = 40 + 30 * abs(math.sin(3 * math.pi * t))   # 40–70
        rows.append([round(temp, 2), round(pressure, 2), round(humidity, 1)])
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["temperature", "pressure", "humidity"])
        w.writerows(rows)
    print(f"Demo CSV written: {path} ({len(rows)} rows)")
    return path


def play_events(events, speed=1.0):
    """
    Play a list of audio events through pyo.
    Each event: {"freq": Hz, "amp": float, "dur": seconds}
    Optionally "freqs" for chords.
    """
    from pyo import Server, Sine, Fader, pa_list_devices, pa_get_default_output

    # boot audio server
    dev = pa_get_default_output()
    s = Server(duplex=0, audio="portaudio")
    s.setOutputDevice(dev)
    s.boot()
    s.start()

    print(f"\n  Playing {len(events)} events (speed={speed:.1f}x)")
    print("  Keys: SPACE=pause  R=restart  UP/DN=speed  Q=quit\n")

    # minimal pygame window for keyboard control
    try:
        import pygame
        pygame.init()
        screen = pygame.display.set_mode((420, 120))
        pygame.display.set_caption("Data Sonifier")
        font = pygame.font.Font(None, 28)
        has_pygame = True
    except Exception:
        has_pygame = False
        print("  (no pygame — keyboard controls disabled, playing straight through)")

    paused = False
    idx = 0

    try:
        while idx < len(events):
            # handle input
            if has_pygame:
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        raise KeyboardInterrupt
                    if ev.type == pygame.KEYDOWN:
                        if ev.key in (pygame.K_q, pygame.K_ESCAPE):
                            raise KeyboardInterrupt
                        if ev.key == pygame.K_SPACE:
                            paused = not paused
                        if ev.key == pygame.K_r:
                            idx = 0
                        if ev.key == pygame.K_UP:
                            speed = min(speed * 1.3, 10.0)
                            print(f"  speed: {speed:.1f}x")
                        if ev.key == pygame.K_DOWN:
                            speed = max(speed / 1.3, 0.1)
                            print(f"  speed: {speed:.1f}x")

                # draw status
                screen.fill((20, 20, 30))
                status = "PAUSED" if paused else f"Playing {idx+1}/{len(events)}"
                txt = font.render(f"{status}  speed={speed:.1f}x", True, (180, 220, 255))
                screen.blit(txt, (20, 20))

                e = events[idx]
                freq_txt = e.get("freq") or e.get("freqs", [0])[0]
                info = font.render(f"freq={freq_txt:.0f} Hz  amp={e['amp']:.2f}  dur={e['dur']:.2f}s",
                                   True, (120, 200, 120))
                screen.blit(info, (20, 60))

                # progress bar
                pct = idx / max(len(events) - 1, 1)
                pygame.draw.rect(screen, (60, 60, 80), (20, 100, 380, 8))
                pygame.draw.rect(screen, (100, 180, 255), (20, 100, int(380 * pct), 8))
                pygame.display.flip()

            if paused:
                time.sleep(0.05)
                continue

            e = events[idx]
            dur = e["dur"] / speed
            amp = e["amp"]

            # play the note(s)
            fader = Fader(fadein=min(0.01, dur * 0.1),
                          fadeout=min(0.05, dur * 0.3),
                          dur=dur, mul=amp)

            freqs = e.get("freqs", [e.get("freq", 440)])
            sines = [Sine(freq=f, mul=fader).out() for f in freqs]

            fader.play()
            time.sleep(dur)

            # cleanup
            for si in sines:
                si.stop()
            fader.stop()

            idx += 1

    except KeyboardInterrupt:
        pass
    finally:
        print("\n  Done.")
        s.stop()
        if has_pygame:
            pygame.quit()


def main():
    parser = argparse.ArgumentParser(description="Sonify CSV or HDF5 data")
    parser.add_argument("data_file", nargs="?", help="Path to CSV or HDF5 file")
    parser.add_argument("--demo", action="store_true", help="Run built-in demo")
    parser.add_argument("--hdf5-group", default=None,
                        help="HDF5 group to read from (default: root)")
    parser.add_argument("--hdf5-datasets", nargs="+", default=None,
                        help="HDF5 dataset names to load (default: all 1-D numeric)")
    parser.add_argument("--freq-col", default=0,
                        help="Column for frequency mapping (name or index, default: 0)")
    parser.add_argument("--amp-col", default=None,
                        help="Column for amplitude mapping (optional)")
    parser.add_argument("--dur-col", default=None,
                        help="Column for duration mapping (optional)")
    parser.add_argument("--chord", nargs="+",
                        help="Play multiple columns as a chord (e.g. --chord temperature pressure)")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="Playback speed multiplier (default: 1.0)")
    parser.add_argument("--freq-min", type=float, default=80,
                        help="Lowest mapped frequency in Hz (default: 80)")
    parser.add_argument("--freq-max", type=float, default=4000,
                        help="Highest mapped frequency in Hz (default: 4000)")
    parser.add_argument("--scale", choices=["log", "lin"], default="log",
                        help="Frequency scaling: log (perceptual) or lin (default: log)")
    parser.add_argument("--dur", type=float, default=0.25,
                        help="Default note duration in seconds (default: 0.25)")
    args = parser.parse_args()

    # resolve data path
    if args.demo:
        data_path = make_demo_csv()
    elif args.data_file:
        data_path = args.data_file
    else:
        parser.print_help()
        sys.exit(1)

    # resolve column arguments (try int conversion)
    def col_arg(v):
        if v is None:
            return None
        try:
            return int(v)
        except ValueError:
            return v

    # load and scale
    scaler = DataScaler(
        freq_range=(args.freq_min, args.freq_max),
        freq_scale=args.scale,
    )
    if data_path.lower().endswith((".h5", ".hdf5", ".hdf", ".he5")):
        scaler.load_hdf5(data_path, group=args.hdf5_group, datasets=args.hdf5_datasets)
    else:
        scaler.load_csv(data_path)
    scaler.summary()

    if args.chord:
        events = scaler.to_chord_events(
            columns=[col_arg(c) for c in args.chord],
            default_dur=args.dur,
        )
    else:
        events = scaler.to_events(
            freq_col=col_arg(args.freq_col),
            amp_col=col_arg(args.amp_col),
            dur_col=col_arg(args.dur_col),
            default_dur=args.dur,
        )

    if not events:
        print("No events generated — check your column names.")
        sys.exit(1)

    print(f"\n  {len(events)} events ready")
    print(f"  Freq range: {min(e.get('freq', e.get('freqs',[0])[0]) for e in events):.0f}"
          f"–{max(e.get('freq', e.get('freqs',[0])[0]) for e in events):.0f} Hz")

    play_events(events, speed=args.speed)


if __name__ == "__main__":
    main()
