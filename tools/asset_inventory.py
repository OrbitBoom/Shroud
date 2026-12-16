"""Inventory shipped media and measure the original PCM score. Uses only the standard library."""
import array
import hashlib
import json
import math
from pathlib import Path
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "story": "Original Shroud Story art pass from the supplied Figma file. Transparent frames packed in animation order.",
    "navigation": "Original Shroud line drawings for the atlas, compass, wardrobe, journal, tutorial, controls and settings. Drawn for the project in December 2026.",
    "legacy_art": "Supplied Shroud project art. Original artist and external distribution permission require owner confirmation.",
    "beta_wash": "New OpenAI image-generation output for Shroud, December 2026. Scaled to 384 by 384 JPEG. No external image input. See docs/BETA_ART_AUDIO.md.",
    "poses": "Supplied character poses. Original file names and alpha bounds are in assets/characters/new_enemies/manifest.json. Confirm artist permission.",
    "design": "Supplied Living Ink Figma exports or project derivatives. Check node and hash in assets/living-ink/manifest.json. No independent redistribution licence asserted.",
    "original_home": "Original Shroud home melody documented at 199f3d1. See assets/audio/ORIGIN.txt.",
    "synthesis": "Composed or synthesized by tools/compose_audio.py for Shroud. No external recordings or samples.",
    "type": "Spectral and Source Sans 3, SIL Open Font License. Full notices accompany the font files.",
    "app_icons": "Project mobile application icons. Include in the owner's visual rights review.",
}


def wav_stats(path):
    with wave.open(str(path),"rb") as stream:
        channels, width, rate, n, *_ = stream.getparams()
        if width != 2:
            raise ValueError(f"Expected 16-bit PCM in {path}")
        samples = array.array("h",stream.readframes(n))
    if sys.byteorder != "little":
        samples.byteswap()
    return dict(rate=rate,channels=channels,seconds=round(n/rate,3),
                peak=round(max(map(abs,samples))/32768,4),
                rms=round(math.sqrt(sum(x*x for x in samples)/len(samples))/32768,4))


def inventory(root=ROOT):
    records = {}
    for directory in ("assets","mobile/web"):
        for p in sorted((root/directory).rglob("*")):
            if p.suffix.lower() not in {".wav",".jpg",".svg",".png",".ttf",".otf"}:
                continue
            rel=p.relative_to(root).as_posix()
            group=("navigation" if p.name.startswith("nav-") else "app_icons" if directory=="mobile/web" else "type" if "/fonts/" in rel else
                   "beta_wash" if "/materials/" in rel else "story" if "/story/" in rel else "design" if "/living-ink/" in rel else "poses" if "/new_enemies/" in rel else
                   "original_home" if p.name=="lantern.wav" else "synthesis" if p.suffix==".wav" else "legacy_art")
            row=dict(group=group,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            if p.suffix==".wav":
                row.update(wav_stats(p))
            records[rel]=row
    return dict(groups=GROUPS,files=records)


if __name__=="__main__":
    (ROOT/"assets/provenance.json").write_text(json.dumps(inventory(),indent=2)+"\n")
