"""Bundle the ordinary web ZIP and a one-window Mac Wi-Fi preview utility."""
import argparse
import json
import plistlib
import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from tools.package_macos import make_icon

ROOT = Path(__file__).resolve().parents[1]


def bundle_site(site, resources):
    with ZipFile(site) as archive:
        with ZipFile(BytesIO(archive.read("game.zip"))) as game:
            config = json.loads(game.read("data/playtest-service.json"))
            if config != {"url": "", "publishable_key": ""}:
                raise ValueError("Shroud Link requires the ordinary offline build.")
        paths = archive.namelist()
        for name in paths:
            path = Path(name)
            if path.is_absolute() or any(part.startswith(".") for part in path.parts):
                raise ValueError(f"Unexpected site file {name}")
        archive.extractall(resources / "site")
    (resources / "site.json").write_text(json.dumps(paths))


def package(site, out):
    contents = out / "Shroud Link.app/Contents"
    resources = contents / "Resources"
    resources.mkdir(exist_ok=True, parents=True)
    executable = contents / "MacOS/ShroudLink"
    executable.parent.mkdir(exist_ok=True)
    bundle_site(site, resources)
    make_icon(out).replace(resources / "Shroud.icns")
    info = dict(CFBundleIdentifier="io.orbitboom.shroud.link", CFBundleName="Shroud Link",
                CFBundlePackageType="APPL", CFBundleExecutable=executable.name, CFBundleIconFile="Shroud.icns",
                CFBundleShortVersionString="0.3.0", CFBundleVersion="3", LSMinimumSystemVersion="13.0",
                NSLocalNetworkUsageDescription="Open Shroud in a browser on your Wi-Fi using the QR code.")
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(["xcrun", "swiftc", "-parse-as-library", "-O", "-target", "arm64-apple-macosx13.0",
                    "-module-cache-path", str(out / "swift-cache"),
                    str(ROOT / "mobile/preview/PhonePreview.swift"), "-o", str(executable)], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", str(contents.parent)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(contents.parent)], check=True)
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(contents.parent), str(out / "Shroud-Link.zip")], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT / "build/Shroud-Beta-Web.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "build/phone")
    args = parser.parse_args()
    package(args.site, args.output)
