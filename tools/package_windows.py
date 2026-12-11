"""Build a portable Windows x64 ZIP from an embeddable CPython ZIP and a pygame-ce wheel."""
import argparse
from pathlib import Path
from shutil import copy2, make_archive
from tempfile import TemporaryDirectory
from zipfile import ZipFile


if __package__:
    from .bundle_files import runtime_files
else:
    from bundle_files import runtime_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("python_zip", type=Path)
    parser.add_argument("pygame_wheel", type=Path)
    parser.add_argument("pygame_license", type=Path)
    parser.add_argument("output", type=Path, help="Output ZIP path")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as temp:
        game = Path(temp) / "Shroud"
        runtime = game / "runtime"
        with ZipFile(args.python_zip) as archive:
            archive.extractall(runtime)
        with ZipFile(args.pygame_wheel) as archive:
            archive.extractall(runtime)
        (runtime / "python313._pth").write_text("python313.zip\n.\n..\n", encoding="ascii")

        for relative in runtime_files(root):
            (game / relative).parent.mkdir(parents=True,exist_ok=True)
            copy2(root/relative,game/relative)
        copy2(root / "main.py", game)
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
