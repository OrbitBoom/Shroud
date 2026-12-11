"""Build, sign and install Shroud on one paired iPhone using the owner's Xcode account."""
import argparse
from pathlib import Path
import re
import subprocess

if __package__:
    from .build_mobile import ROOT, build
else:
    from build_mobile import ROOT, build


def commands(team, device, bundle, output):
    if not re.fullmatch(r"[A-Z0-9]{10}", team) or not re.fullmatch(r"[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+", bundle):
        raise ValueError("Enter your ten-character team ID and a registered reverse-domain bundle ID.")
    return [
        ["xcodebuild", "-project", str(ROOT/"mobile/ios/Shroud.xcodeproj"), "-scheme", "Shroud",
         "-configuration", "Debug", "-destination", f"id={device}", "-derivedDataPath", str(output),
         "-allowProvisioningUpdates", "-allowProvisioningDeviceRegistration", "CODE_SIGN_STYLE=Automatic",
         "DEVELOPMENT_TEAM="+team, "PRODUCT_BUNDLE_IDENTIFIER="+bundle, "build"],
        ["xcrun", "devicectl", "device", "install", "app", "--device", device,
         str(output/"Build/Products/Debug-iphoneos/Shroud.app")],
        ["xcrun", "devicectl", "device", "process", "launch", "--device", device, bundle],
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", required=True)
    parser.add_argument("--device", required=True, help="Paired hardware UDID from Xcode Devices and Simulators")
    parser.add_argument("--bundle", default="io.orbitboom.shroud.playtest")
    parser.add_argument("--cache", type=Path, default=ROOT/"build/runtime-cache")
    parser.add_argument("--print-only", action="store_true")
    args = parser.parse_args()
    steps = commands(args.team,args.device,args.bundle,ROOT/"build/ios-signed")
    if not args.print_only:
        build(ROOT/"build/mobile",args.cache)
    for step in steps:
        if args.print_only:
            import shlex
            print(shlex.join(step))
        else:
            subprocess.run(step, check=True)
