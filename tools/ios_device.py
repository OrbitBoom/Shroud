"""Build, sign and install Shroud on one paired iPhone using the owner's Xcode account."""
import argparse
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import re
import subprocess

if __package__:
    from .build_mobile import ROOT, build
else:
    from build_mobile import ROOT, build


def identify(devices, name):
    """Select only a unique named physical iPhone. Never fall back to the active tunnel."""
    matches = [d for d in devices if d.get("deviceProperties",{}).get("name","").strip().casefold()==name.strip().casefold()
               and str(d.get("hardwareProperties",{}).get("deviceType","")).lower()=="iphone"
               and str(d.get("hardwareProperties",{}).get("reality","physical")).lower()=="physical"]
    if len(matches)!=1:
        raise ValueError("Xcode did not find exactly one physical iPhone with that name. Unlock and pair it in Window > Devices and Simulators, or use its hardware UDID.")
    dev=matches[0]
    udid=dev.get("hardwareProperties",{}).get("udid")
    if not udid:
        raise ValueError("Xcode did not supply the hardware UDID. Use the identifier in Devices and Simulators.")
    return udid,dev.get("connectionProperties",{}).get("tunnelState","unknown")


def lookup(name):
    with TemporaryDirectory() as tmp:
        output=Path(tmp)/"devices.json"
        subprocess.run(["xcrun","devicectl","list","devices","--timeout","15","--json-output",str(output)],
                       stdout=subprocess.DEVNULL,check=True,timeout=25)
        return identify(json.loads(output.read_text())["result"]["devices"],name)


def commands(team, device, bundle, output):
    if not re.fullmatch(r"[A-Z0-9]{10}", team) or not re.fullmatch(r"[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+", bundle):
        raise ValueError("Enter your ten-character team ID and a registered reverse-domain bundle ID.")
    return [
        ["xcodebuild", "-project", str(ROOT/"mobile/ios/Shroud.xcodeproj"), "-scheme", "Shroud",
         "-configuration", "Release", "-destination", f"id={device}", "-derivedDataPath", str(output),
         "-allowProvisioningUpdates", "-allowProvisioningDeviceRegistration", "CODE_SIGN_STYLE=Automatic",
         "DEVELOPMENT_TEAM="+team, "PRODUCT_BUNDLE_IDENTIFIER="+bundle, "build"],
        ["xcrun", "devicectl", "device", "install", "app", "--device", device,
         str(output/"Build/Products/Release-iphoneos/Shroud.app")],
        ["xcrun", "devicectl", "device", "process", "launch", "--device", device, bundle],
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", help="Ten-character Apple development team ID")
    target=parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--device",help="Paired hardware UDID from Xcode Devices and Simulators")
    target.add_argument("--device-name",help="Use only a unique matching physical iPhone in CoreDevice")
    parser.add_argument("--check-device",action="store_true",help="Read-only name lookup; no build, registration or install")
    parser.add_argument("--bundle", default="io.orbitboom.shroud.playtest")
    parser.add_argument("--cache", type=Path, default=ROOT/"build/runtime-cache")
    parser.add_argument("--print-only", action="store_true")
    args = parser.parse_args()
    device=args.device
    if args.device_name:
        try:
            device,state=lookup(args.device_name)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            parser.exit(2,f"{error}\n")
        if args.check_device:
            print(f"Xcode knows {args.device_name}. Connection tunnel: {state}. No signing or installation requested.")
            parser.exit()
    if args.check_device:
        parser.error("--check-device uses --device-name to confirm the named phone")
    if not args.team:
        parser.error("--team is needed to sign a build")
    steps = commands(args.team,device,args.bundle,ROOT/"build/ios-signed")
    if not args.print_only:
        build(ROOT/"build/mobile",args.cache)
    for step in steps:
        if args.print_only:
            import shlex
            print(shlex.join(step))
        else:
            subprocess.run(step, check=True)
