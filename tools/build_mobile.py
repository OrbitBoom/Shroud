"""Build a self-contained mobile web game from the desktop sources and pinned runtime."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from shutil import copy2
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.29.3"
CDN = f"https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/"
CORE = {
    "pyodide.js": "718d40f1c015dd25ec724cc8fc4e2325d6a45a92ae225121ff6953f224a16f72",
    "pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91",
    "pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480",
    "python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b",
    "pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac",
}


def runtime_file(cache, name, digest):
    path = cache / name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return path
    with urlopen(CDN + name, timeout=90) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Runtime checksum mismatch for {name}")
    path.write_bytes(data)
    return path


def study_origin(path):
    config = json.loads(path.read_text())
    if set(config) == {"url", "publishable_key"}:
        url, key = config["url"], config["publishable_key"]
        if url == key == "":
            return ""
        if (isinstance(url, str) and re.fullmatch(r"https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?/?", url)
                and isinstance(key, str) and re.fullmatch(r"sb_publishable_[A-Za-z0-9_.-]+", key)):
            return url.rstrip("/")
    raise ValueError("Use a plain HTTPS study origin and a publishable key, or leave both fields empty.")


def build(output, cache, bundle=None):
    config = ROOT / "data/playtest-service.json"
    origin = study_origin(config)
    cache.mkdir(parents=True, exist_ok=True)
    (output / "runtime").mkdir(parents=True, exist_ok=True)
    sources = [runtime_file(cache, name, digest) for name, digest in CORE.items()]
    packages = json.loads((cache / "pyodide-lock.json").read_text())["packages"]
    for name in ("pygame-ce", "sqlite3"):
        package = packages[name]
        sources.append(runtime_file(cache, package["file_name"], package["sha256"]))
    files = []
    for path in sources:
        files.append(Path("runtime") / path.name)
        copy2(path, output / files[-1])
    for path in sorted((ROOT / "mobile/web").iterdir()):
        if path.is_file() and not path.name.startswith(".") and path.name != "sw.js":
            if path.name == "index.html":
                (output / path.name).write_text(path.read_text().replace("STUDY_ORIGIN", origin))
            else:
                copy2(path, output / path.name)
            files.append(Path(path.name))
    # The opening and accessible HTML menus need their artwork before Python starts.
    for directory, names in (("living-ink", ("home.jpg","atlas.jpg","wardrobe.jpg","path.svg","crest.svg","wordmark.svg",
                                  "lantern-ready.svg","lantern-locked.svg","fog.svg","cache-closed.png","cache-open.png","player-reed.png","player-ink.png","wanderer-cache.png","spirit-cache.png","shrine-cache.png")),
                             ("fonts", ("Spectral-Regular.ttf","SourceSans3-Regular.otf"))):
        (output / directory).mkdir(exist_ok=True)
        for name in names:
            target = Path(directory) / name
            copy2(ROOT / "assets" / target, output / target)
            files.append(target)
    for path in sorted((ROOT / "mobile/runtime-licenses").iterdir()):
        copy2(path, output / "runtime" / path.name)
        files.append(Path("runtime") / path.name)
    files.append(Path("game.zip"))
    with ZipFile(output / "game.zip", "w", ZIP_DEFLATED) as archive:
        for directory, pattern in (("assets", "*"), ("data/levels", "*.json"), ("shroud", "*.py")):
            for path in sorted((ROOT / directory).rglob(pattern)):
                if path.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in path.parts[len(ROOT.parts):]):
                    archive.write(path, path.relative_to(ROOT))
        archive.write(ROOT / "mobile/client.py", "client.py")
        archive.write(config, config.relative_to(ROOT))
    worker = (ROOT / "mobile/web/sw.js").read_text()
    fingerprint = hashlib.sha256(worker.encode())
    for file in files:
        fingerprint.update(str(file).encode())
        fingerprint.update(hashlib.sha256((output / file).read_bytes()).digest())
    worker = worker.replace('"BUILD_ID"', json.dumps(fingerprint.hexdigest()[:16]))
    worker = worker.replace('"PRECACHE_FILES"', json.dumps([str(p) for p in files]))
    (output / "sw.js").write_text(worker)
    print(f"Mobile game built in {output} ({sum((output / f).stat().st_size for f in files) / 1e6:.1f} MB).")
    if bundle:
        bundle.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(bundle, "w", ZIP_DEFLATED) as archive:
            for file in [*files, Path("sw.js")]:
                archive.write(output / file, file)
        print(f"Static hosting ZIP: {bundle}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/mobile")
    parser.add_argument("--cache", type=Path, default=ROOT / "build/runtime-cache")
    parser.add_argument("--zip", type=Path, help="Also package the complete site for static hosting.")
    args = parser.parse_args()
    build(args.output, args.cache, args.zip)
