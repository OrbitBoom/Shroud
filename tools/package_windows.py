"""Build a portable Windows x64 ZIP from an embeddable CPython ZIP and a pygame-ce wheel."""
import argparse
import hashlib
from pathlib import Path
from shutil import copy2, make_archive
from tempfile import TemporaryDirectory
from zipfile import ZipFile


if __package__:
    from .bundle_files import runtime_files
else:
    from bundle_files import runtime_files


# Official release archive digests. Verify every byte before extracting either input.
PYTHON_SHA = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
PYGAME_SHA = "f495b0eb7a5c54c59da58e964bc7f68073c3f43cf307729fd48309104a04c190"


def verify_payload(python_zip, pygame_wheel):
    for path, digest in ((python_zip,PYTHON_SHA),(pygame_wheel,PYGAME_SHA)):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Upstream archive checksum mismatch for {path.name}. See docs/BETA_DISTRIBUTION.md.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("python_zip", type=Path)
    parser.add_argument("pygame_wheel", type=Path)
    parser.add_argument("pygame_license", type=Path)
    parser.add_argument("output", type=Path, help="Output ZIP path")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    verify_payload(args.python_zip,args.pygame_wheel)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temp:
        game = Path(temp) / "Shroud"
        runtime = game / "runtime"
        with ZipFile(args.python_zip) as archive:
            archive.extractall(runtime)
        with ZipFile(args.pygame_wheel) as archive:
            archive.extractall(runtime, [n for n in archive.namelist() if not n.startswith(("pygame/tests/","pygame/examples/","pygame/docs/"))])
        (runtime / "python313._pth").write_text("python313.zip\n.\n..\n", encoding="ascii")

        for relative in runtime_files(root):
            (game / relative).parent.mkdir(parents=True,exist_ok=True)
            copy2(root/relative,game/relative)
        copy2(root / "main.py", game)
        copy2(root / "mobile/runtime-licenses/SDL.txt", game / "SDL-LICENSE.txt")
        copy2(args.pygame_license, game / "pygame-ce-LICENSE.txt")
        (game / "pygame-ce-SOURCE.txt").write_text(
            "pygame-ce 2.5.8 source: https://github.com/pygame-community/pygame-ce/tree/2.5.8\n",
            encoding="ascii",
        )
        (game / "Play Shroud.bat").write_bytes(
            b'@echo off\r\ncd /d "%~dp0"\r\nstart "" "%~dp0runtime\\pythonw.exe" "%~dp0main.py"\r\n'
        )
        make_archive(str(args.output.with_suffix("")), "zip", temp, game.name)


if __name__ == "__main__":
    main()
