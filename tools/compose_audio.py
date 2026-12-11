"""Rebuild Shroud's original short score and feedback sounds using only Python."""

import array
import math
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
    with wave.open(str(ROOT / (name + ".wav")), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(pcm.tobytes())


if __name__ == "__main__":
    for key, (beat, notes) in SCORES.items():
        render(key, beat, notes, True)
    for key, notes in CUES.items():
        render(key, 0.095, notes, False)
