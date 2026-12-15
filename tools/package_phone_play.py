"""Build an Apple Silicon Wi-Fi game host with no external Python installation."""
from pathlib import Path
import plistlib
from shutil import copy2
import subprocess
import sys
from tempfile import TemporaryDirectory
from tools.bundle_files import runtime_files
from tools.package_macos import make_icon, ROOT


def package(out):
    app = out / "Shroud Play.app"
    contents = app / "Contents"
    binaries = contents / "MacOS"
    resources = contents / "Resources"
    for path in (resources, binaries):
        path.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as directory:
        temp = Path(directory)
        for path in runtime_files(ROOT):
            if path.parts[0] in ("assets", "data"):
                (temp/path).parent.mkdir(parents=True, exist_ok=True)
                copy2(ROOT/path, temp/path)
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile",
                        "--distpath", str(binaries), "--workpath", str(temp/"work"),
                        "--specpath", str(temp), "--name", "ShroudHost", "--paths", str(ROOT),
                        "--add-data", str(temp/"assets")+":assets", "--add-data", str(temp/"data")+":data",
                        "--add-data", str(ROOT/"mobile/web/icon-192.png")+":.",
                        "--add-data", str(ROOT/"tools/phone_play.html")+":.", str(ROOT/"tools/phone_play.py")],
                       cwd=ROOT, check=True)
    make_icon(out).replace(resources/"Shroud.icns")
    for name in ("PYTHON.txt", "PYGAME-LGPL.txt", "SDL.txt", "SOURCES.txt"):
        copy2(ROOT/"mobile/runtime-licenses"/name, resources/name)
    info = dict(CFBundleIdentifier="io.orbitboom.shroud.play", CFBundleName="Shroud Play",
                CFBundleExecutable="ShroudPlay", CFBundleIconFile="Shroud.icns", CFBundlePackageType="APPL",
                CFBundleVersion="1", CFBundleShortVersionString="0.3.0", LSMinimumSystemVersion="13.0",
                NSLocalNetworkUsageDescription="Play this Mac game on your phone over private Wi-Fi.")
    (contents/"Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(["xcrun","swiftc","-parse-as-library","-O","-D","PHONE_PLAY","-target","arm64-apple-macosx13.0",
                    "-module-cache-path",str(out/"swift-cache"),str(ROOT/"mobile/preview/PhonePreview.swift"),
                    str(ROOT/"mobile/preview/PhonePlay.swift"),"-o",str(binaries/"ShroudPlay")],check=True)
    subprocess.run(["codesign","--force","--sign","-",str(app)],check=True)
    subprocess.run(["codesign","--verify","--deep","--strict",str(app)],check=True)
    subprocess.run(["ditto","-c","-k","--keepParent",str(app),str(out/"Shroud-Play.zip")],check=True)


if __name__ == "__main__":
    package(ROOT/"build/phone-play")
