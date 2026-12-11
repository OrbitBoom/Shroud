"""Choose runtime inputs explicitly so local saves and study credentials stay outside packages."""

import json
from pathlib import Path
import re

METADATA = {
    "assets/catalog.json",
    "assets/provenance.json",
    "assets/living-ink/world.json",
    "assets/living-ink/manifest.json",
    "assets/characters/new_enemies/manifest.json",
    "assets/audio/ORIGIN.txt",
    "assets/fonts/Spectral-LICENSE.txt",
    "assets/fonts/SourceSans3-LICENSE.txt",
}
MEDIA = {".png", ".jpg", ".svg", ".wav", ".otf", ".ttf"}


def runtime_files(root):
    root = Path(root)
    if study_origin(root / "data/playtest-service.json"):
        raise ValueError("Keep distribution config empty. Use a separate pilot config.")
    yield Path("data/playtest-service.json")
    for folder, pattern in (
        ("assets", "*"),
        ("data/levels", "*.json"),
        ("shroud", "*.py"),
    ):
        for path in sorted((root / folder).rglob(pattern)):
            rel = path.relative_to(root)
            if (
                not path.is_file()
                or path.is_symlink()
                or any(p.startswith(".") or p == "__pycache__" for p in rel.parts)
            ):
                continue
            if (
                folder == "assets"
                and rel.suffix.lower() not in MEDIA
                and rel.as_posix() not in METADATA
            ):
                continue
            yield rel


def study_origin(path):
    config = json.loads(path.read_text())
    if set(config) == {"url", "publishable_key"}:
        url, key = config["url"], config["publishable_key"]
        if url == key == "":
            return ""
        if (
            isinstance(url, str)
            and re.fullmatch(r"https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?/?", url)
            and isinstance(key, str)
            and re.fullmatch(r"sb_publishable_[A-Za-z0-9_.-]+", key)
        ):
            return url.rstrip("/")
    raise ValueError(
        "Use a plain HTTPS study origin and a publishable key, or leave both fields empty."
    )
