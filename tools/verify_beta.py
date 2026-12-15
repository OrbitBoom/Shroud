"""Check private-file exclusions and byte parity of local release outputs against source."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from .bundle_files import runtime_files
else:
    from bundle_files import runtime_files

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(web, windows, mac, ios):
    rels = list(runtime_files(ROOT))
    mac_resources = mac / "Contents/Resources"
    for p in (web,windows):
        print(p.name, sha256(p.read_bytes()).hexdigest())
    with ZipFile(web) as site, ZipFile(windows) as portable, ZipFile(BytesIO(site.read("game.zip"))) as game:
        for archive in (site,portable,game):
            require(archive.testzip() is None,"ZIP integrity check failed")
            for name in archive.namelist():
                parts=Path(name).parts
                require(not set(parts)&{"local","AGENTS.md",".git","playtests"} and ".local.md" not in name and ".sqlite3" not in Path(name).suffixes, f"Private input in {name}")
        require(json.loads(game.read("data/playtest-service.json"))=={"url":"","publishable_key":""},"Unexpected study service")
        require(set(game.namelist())=={p.as_posix() for p in rels}|{"client.py"},"Unexpected mobile payload")
        for relative in rels:
            raw=(ROOT/relative).read_bytes()
            name=relative.as_posix()
            require(game.read(name)==raw and portable.read("Shroud/"+name)==raw, f"Different mobile or Windows source for {name}")
            if relative.parts[0] in ("assets","data"):
                require((mac_resources/relative).read_bytes()==raw, f"Different Mac asset {name}")
        require(game.read("client.py")==(ROOT/"mobile/client.py").read_bytes(),"Mobile bridge differs")
        require(portable.read("Shroud/main.py")==(ROOT/"main.py").read_bytes(),"Windows entry differs")
        for app in ios:
            for folder in ("assets", "levels"):
                source = ROOT / ("assets" if folder == "assets" else "data/levels")
                for item in source.rglob("*"):
                    if item.is_file() and item.suffix in {".png",".jpg",".json",".wav"}:
                        target = app/folder/item.relative_to(source)
                        require(target.read_bytes() == item.read_bytes(), f"Stale native resource {item.name}")
            for name in site.namelist():
                require((app/"mobile"/name).read_bytes()==site.read(name), f"Out-of-date iOS bundle file {name}")
    print(f"Verified {len(rels)} shared inputs and {len(ios)} packaged iOS sites.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web",type=Path,default=ROOT/"build/Shroud-Beta-Web.zip")
    parser.add_argument("--windows",type=Path,default=ROOT/"build/Shroud-Beta-Windows-x64.zip")
    parser.add_argument("--mac",type=Path,default=ROOT/"build/beta-macos/dist/Shroud.app")
    parser.add_argument("--ios",type=Path,action="append",default=[])
    args=parser.parse_args()
    verify(args.web,args.windows,args.mac,args.ios)
