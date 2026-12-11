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
}


def render(name, beat, notes, loop):
    data = array.array("f", [0]) * int(
        RATE * (beat * len(notes) + (0 if loop else 0.45))
    )
    for i, n in enumerate(notes):
        if n is None:
            continue
        hz = 440 * 2 ** ((n - 69) / 12)
        for j in range(int(RATE * min(1.7, beat * 2.8))):
            at = int(i * beat * RATE) + j
            if at >= len(data) and not loop:
                break
            t = j / RATE
            env = min(t / 0.009, 1) * math.exp(-t / (beat * 0.53))
            v = (
                math.sin(math.tau * hz * t)
                + 0.31 * math.sin(math.tau * hz * 2 * t) * math.exp(-4 * t)
                + 0.1 * math.sin(math.tau * hz * 3 * t)
            )
            data[at % len(data)] += env * v * 0.38
    pcm = array.array("h", (round(max(-1, min(1, x)) * 30000) for x in data))
    write_pcm(ROOT / (name + ".wav"), pcm)


# Short air, impact and paper sounds. Each voice keeps its own duration and noise colour.
TEXTURES = {
    "slash": (0.19, 1370, 240, 0.65, 0.72),
    "throw": (0.14, 1950, 820, 0.55, 0.38),
    "dash": (0.23, 530, 105, 0.22, 0.93),
    "hit": (0.13, 245, 54, 0.36, 0.31),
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
            envelope = min(1, i / (RATE * 0.003)) * math.exp(-6 * progress)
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
        render(key, 0.095, notes, False)
