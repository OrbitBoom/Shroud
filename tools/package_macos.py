"""Build an unsigned local Mac playtest without touching release credentials."""

import argparse
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
import subprocess
import sys

if __package__:
    from .bundle_files import runtime_files
else:
    from bundle_files import runtime_files

ROOT = Path(__file__).resolve().parents[1]


def build(out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as temporary:
        payload = Path(temporary)
        for rel in runtime_files(ROOT):
            if rel.parts[0] in ("assets", "data"):
                (payload / rel).parent.mkdir(parents=True, exist_ok=True)
                copy2(ROOT / rel, payload / rel)
        notices = payload / "licenses"
        notices.mkdir()
        for name in ("PYTHON.txt","PYGAME-LGPL.txt","SDL.txt","SOURCES.txt"):
            copy2(ROOT/"mobile/runtime-licenses"/name, notices/name)
        freeze(out, payload)
    subprocess.run(
        [
            "ditto",
            "-c",
            "-k",
            "--sequesterRsrc",
            "--keepParent",
            str(out / "dist/Shroud.app"),
            str(out / "Shroud-Mac-local.zip"),
        ],
        check=True,
    )


def freeze(out, payload):
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--windowed",
            "--name",
            "Shroud",
            "--osx-bundle-identifier",
            "io.orbitboom.shroud",
            "--workpath",
            str(out / "work"),
            "--specpath",
            str(out),
            "--distpath",
            str(out / "dist"),
            "--add-data",
            str(payload / "assets") + ":assets",
            "--add-data",
            str(payload / "data") + ":data",
            "--add-data",
            str(payload / "licenses") + ":licenses",
            str(ROOT / "main.py"),
        ],
        cwd=ROOT,
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/macos")
    build(parser.parse_args().output)
