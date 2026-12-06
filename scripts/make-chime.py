#!/usr/bin/env python3
"""Generate the FoamyOS welcome chime.

A warm, bell-like rising arpeggio (C-E-G-C) that sounds familiar but is an
original FoamyOS asset. Produces a mono 16-bit 44.1 kHz WAV file.

Usage: scripts/make-chime.py [output.wav]
"""

import math
import os
import struct
import sys
import wave

RATE = 44100
DURATION = 3.2

# C5, E5, G5, C6 and a soft low C4 pad.
NOTES = [
    (523.25, 0.00, 1.55, 0.62),
    (659.25, 0.16, 1.55, 0.55),
    (783.99, 0.32, 1.65, 0.52),
    (1046.50, 0.50, 1.90, 0.58),
    (261.63, 0.00, 2.30, 0.20),
]

# A few gentle upper harmonics give the chime a glassy bell character.
HARMONICS = [
    (1.0, 1.00),
    (2.0, 0.34),
    (3.0, 0.16),
    (4.0, 0.08),
    (5.01, 0.04),
]


def bell(t, freq, length, amp):
    if t < 0 or t > length:
        return 0.0
    attack = min(1.0, t / 0.012)
    decay = math.exp(-2.8 * t / length)
    value = 0.0
    for ratio, weight in HARMONICS:
        value += weight * math.sin(2.0 * math.pi * freq * ratio * t)
    # A touch of shimmer, slightly detuned.
    value += 0.06 * math.sin(2.0 * math.pi * freq * 1.003 * t)
    return amp * attack * decay * value


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else (
        "config/includes.chroot/usr/share/foamyos/sounds/foamyos-chime.wav"
    )
    frames = int(RATE * DURATION)
    samples = []
    peak = 0.0
    for n in range(frames):
        t = n / RATE
        value = 0.0
        for freq, start, length, amp in NOTES:
            value += bell(t - start, freq, length, amp)
        # Soft fade out over the final 0.45 s.
        fade = 1.0
        if t > DURATION - 0.45:
            fade = max(0.0, (DURATION - t) / 0.45)
        value *= fade
        peak = max(peak, abs(value))
        samples.append(value)

    gain = 0.82 / peak if peak else 1.0
    pcm = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, s * gain)) * 32767))
        for s in samples
    )

    os.makedirs(os.path.dirname(out), exist_ok=True)
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pcm)
    print(f"wrote {out} ({len(pcm) + 44} bytes, {DURATION:.1f}s)")


if __name__ == "__main__":
    main()
