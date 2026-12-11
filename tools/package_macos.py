"""Build and ad-hoc sign an Apple Silicon or Intel Mac playtest using the host interpreter."""

import argparse
from pathlib import Path
import plistlib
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
        icon = make_icon(payload)
        freeze(out, payload, icon)
    app = out/"dist/Shroud.app"
    plist = app/"Contents/Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(CFBundleShortVersionString="0.3.0", CFBundleVersion="2")
    plist.write_bytes(plistlib.dumps(info))
    subprocess.run(["codesign","--force","--sign","-","--timestamp=none",str(app)],check=True)
    subprocess.run(["codesign","--verify","--deep","--strict",str(app)],check=True)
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


def make_icon(payload):
    """Use the project's app art at Finder and Dock scales."""
    source=ROOT/"mobile/ios/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
    # An ICNS container consists of a big-endian length followed by sized image chunks.
    # These standard chunk types contain PNGs which macOS can select at each resolution.
    import struct
    chunks=[]
    for kind,pixels in (("icp4",16),("icp5",32),("icp6",64),("ic07",128),("ic08",256),("ic09",512),("ic10",1024)):
        target=payload/(kind+".png")
        subprocess.run(["sips","-z",str(pixels),str(pixels),str(source),"--out",str(target)],
                       check=True,stdout=subprocess.DEVNULL)
        png=target.read_bytes()
        chunks.append(kind.encode("ascii")+struct.pack(">I",len(png)+8)+png)
    body=b"".join(chunks)
    dest=payload/"Shroud.icns"
    dest.write_bytes(b"icns"+struct.pack(">I",len(body)+8)+body)
    return dest


def freeze(out, payload, icon):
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
            "--icon", str(icon),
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
