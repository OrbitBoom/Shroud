"""Rebuild Shroud's original short score and feedback sounds using only Python."""

import array
import math
import random
from pathlib import Path
import wave

RATE = 22050
ROOT = Path(__file__).resolve().parents[1] / "assets/audio"
# Pentatonic phrases leave silence for guard and parry cues.
SCORES = {
    "explore": (
        0.78,
        [50, 57, 62, None, 64, 57, None, 55, 50, None, 57, 62, None, 55, 52, None],
    ),
    "combat": (
        0.48,
        [50, 50, 57, None, 60, 57, 50, 55, 50, None, 62, 60, 57, 55, 52, None],
    ),
    "boss": (
        0.55,
        [38, None, 45, 38, 50, None, 48, 45, 38, 45, None, 50, 53, 50, 45, None],
    ),
    "victory": (
        0.65,
        [55, 62, 64, 67, None, 69, None, 67, 64, None, 62, None, 55, None, None, None],
    ),
}
CUES = {
    "navigate": [69],
    "parry": [86, 93],
    "kindle": [62, 69, 74],
    "relic": [67, 74, 79, 86],
    "warning": [43, 50],
    "arrival": [38, None, 45, 50],
    "shrine": [69, 74, None, 81],
    "break_seal": [50, 57, None, 74],
    "impact": [38, 33],
}


def render(name, beat, notes, loop):
    """Offset plucks, airy attacks and a low drum. Fold tails across the loop seam."""
    bars = 3 if loop and name != "victory" else 1
    rng = random.Random(name)
    data = array.array("f", [0]) * round(RATE * (beat * len(notes) * bars + (0 if loop else 1.4)))
    def voice(start, note, level, length, drum=False):
        base = round(start * RATE)
        hz = 440 * 2 ** ((note - 69) / 12)
        phase = math.tau * hz / RATE
        # Stop below -60 dB and ramp to zero for the final 10 ms.
        count = round(length * RATE)
        for j in range(count):
            at = base + j
            if at >= len(data) and not loop:
                break
            t = j / RATE
            envelope = min(1, t * (570 if drum else 130), (count-j)/220) * math.exp(-7*t/length)
            angle = phase*j
            if drum:
                sample = math.sin(angle + 10*(1-math.exp(-45*t)))
            else:
                sample = (.75*math.sin(angle) + .21*math.sin(angle*1.004)
                          + (.34*math.sin(angle*2.01)+.13*math.sin(angle*3.03))*math.exp(-5*t))
            if t < .04:
                sample += rng.uniform(-.14, .14)*(1-t/.04)
            data[at % len(data)] += level * envelope * sample

    for bar in range(bars):
        for i, note in enumerate(notes):
            start = (bar*len(notes)+i)*beat
            if loop and name in ("combat", "boss") and i in ((0, 3, 8, 10, 14) if bar==1 else (0, 6, 8, 12)):
                voice(start, 34 if name=="boss" else 38, .34 if i%4==0 else .18, .49, True)
            if loop and i in (0, 8):
                voice(start, 38 if i==0 else 33, .17, 3.1)
            if note is None or (bar == 1 and i%3==1):
                continue
            shift = 12 if bar==2 and i in (2,5,9,12) else 0
            pitch = note + shift
            if name in ("impact", "arrival", "break_seal") and i==0:
                voice(start, 36, .55, .56, True)
            length = (1.94 if loop else 1.25) if name != "impact" else .4
            voice(start, pitch, (.22 if loop else .40)*rng.uniform(.77,1), length)
            if (loop and i%4==0) or (not loop and name in ("relic","shrine","kindle")):
                voice(start+.07, pitch+12, .085, length*.87)
            if loop and bar == 1 and i%4==2:
                voice(start+beat*.57, pitch+7, .09, .85)
    pcm = array.array("h", (round(30000 * math.tanh(x)) for x in data))
    write_pcm(ROOT / (name + ".wav"), pcm)


# Short air, impact and paper sounds. Each voice keeps its own duration and noise colour.
TEXTURES = {
    "slash": (0.19, 1370, 240, 0.65, 0.72),
    "throw": (0.14, 1950, 820, 0.55, 0.38),
    "dash": (0.23, 530, 105, 0.22, 0.93),
    "hit": (0.21, 308, 47, 0.53, 0.48),
    "hurt": (0.25, 185, 74, 0.17, 0.28),
    "scroll": (0.32, 620, 980, 0.34, 0.71),
}


def texture(name, voice):
    seconds, high, low, smoothing, noise_share = voice
    noise = random.Random(name)
    filtered = phase = 0.0
    pcm = array.array("h")
    for i in range(round(seconds * RATE)):
        progress = i / (seconds * RATE)
        filtered += smoothing * (noise.uniform(-1, 1) - filtered)
        phase += math.tau * (high * (low / high) ** progress) / RATE
        if name in ("hit", "hurt"):
            envelope = min(1, i / (RATE * 0.0015)) * math.exp(-5 * progress)
        else:
            envelope = math.sin(math.pi * progress) ** 1.5 * (1 - progress * 0.45)
        if name == "scroll":
            envelope *= 0.45 + 0.55 * math.cos(progress * 15) ** 2
        sample = noise_share * filtered + (1 - noise_share) * math.sin(phase)
        pcm.append(round(envelope * sample * 24000))
    write_pcm(ROOT / (name + ".wav"), pcm)


def write_pcm(path, pcm):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(pcm.tobytes())


if __name__ == "__main__":
    for key, (beat, notes) in SCORES.items():
        render(key, beat, notes, True)
    for key, voice in TEXTURES.items():
        texture(key, voice)
    for key, notes in CUES.items():
        render(key, .17 if key in ("arrival", "shrine", "relic", "kindle") else .085, notes, False)
