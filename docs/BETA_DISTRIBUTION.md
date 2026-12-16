# Build and distribute the closed beta

Start from the accepted commit on `feature/living-ink`, using a clean checkout and an empty `data/playtest-service.json` (both values are empty strings). The builders include an allowlist of game inputs. No public upload, App Store upload or paid service is part of a build. Research builds are separate. Use [the operator guide](PILOT.md). See [the audit](BETA.md) before sending invitations.

## Story on Mac

Build the Classic resources first. Run these commands at the project root with full Xcode selected.

```sh
python3 tools/build_mobile.py
xcodebuild -project mobile/ios/Shroud.xcodeproj -scheme Shroud -configuration Release -destination 'platform=macOS,variant=Mac Catalyst' -derivedDataPath build/mac-story CODE_SIGN_IDENTITY=- build
open build/mac-story/Build/Products/Release-maccatalyst/Shroud.app
```

This local signature is for testing on the development Mac. Before distributing outside the store, use a Developer ID certificate and [Apple notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution). The Python package below still launches Classic. Its save and the native Mac and iPhone profiles stay separate.

## Mac-powered phone play

On Apple Silicon with Xcode and the Mac packaging environment below, run `python -m tools.package_phone_play`. Open `build/phone-play/Shroud Play.app`, allow local network access if prompted and scan the QR in landscape on a phone connected to that private network. Keep the Mac awake. Safari can bookmark the page with Share → Add to Home Screen where available. Rescan if the Mac address changes. This local build is ad hoc signed for testing.

This is a single-player remote display. The Mac runs Python, draws frames and plays audio. Safari sends touches and decodes JPEGs. Network latency and Mac load affect play. No offline mode or pilot enrollment is provided here. The dedicated save lives at `~/.shroud/phone-play.sqlite3`. The HTTP link on port 8168 is unencrypted and reusable. Keep it private, use trusted Wi-Fi only and quit the app to stop serving. Avoid guest networks, port forwarding and simultaneous clients.

## Same-Wi-Fi preview for the owner

Build the ordinary hosting ZIP below, then run `python3 -m tools.package_link` on Apple Silicon with Xcode command-line tools. Double-click `build/phone/Shroud Link.app`. Allow local network access if prompted. Both devices need the same trusted LAN with direct peer traffic enabled. Scan the QR on the iPhone and use Safari. Allow about a minute for the first launch. Never reload during a save. Closing the window stops sharing. Reopen after a network change. No cable or developer account is needed.

The app serves a bundled list of game files over HTTP on a private IPv4 interface, port 8167. Anyone with the current link and network access can load it. Keep this away from public networks and research pilots. Each launch has a new path. Browser saves depend on the browser, IP and port. Changing any of them can give you a different local profile. A Mac profile and a phone profile are separate. Offline installation needs the HTTPS route below. Opening index.html from Finder cannot load the web runtime.

## Mobile web and Android

```sh
python3 tools/build_mobile.py --output build/mobile --cache build/runtime-cache --zip build/Shroud-Beta-Web.zip
python3 -m http.server 8000 --bind 127.0.0.1 --directory build/mobile
```

The first command verifies the pinned Pyodide runtime and package hashes, writes a self-contained site, then fingerprints its assets into the service worker. Subsequent builds reuse the verified cache. These commands are for the build operator. Testers need only a link. A local file URL, raw GitHub URL or an HTTP LAN IP is unsuitable for offline installation.

For a private cohort, put **the extracted contents** of the ZIP at a stable path on an approved HTTPS static host with invitation-only access. Serve index.html, sw.js, game.zip, runtime, images and fonts at the same path prefix. Serve .wasm as application/wasm, JS as application/javascript and .webmanifest as application/manifest+json. Keep entry files revalidatable and deploy whole directories atomically. Do not redirect missing assets to the index or a login page. If using an access gateway, sign in before installing and test the authenticated precache. Offline copies remain accessible on that device after online access is revoked. Preserve the origin and install path for updates. Use a separate origin for the research site.

Before inviting others, cold-load the link in a fresh profile, play, save, wait for Offline ready, turn on airplane mode, fully reopen and continue. Check audio after backgrounding. Put the same link through a real Android Chrome install and a real Safari home-screen install. Installation UI varies by platform. [PWA installation guide](https://web.dev/learn/pwa/installation/)

**Android route for this beta.** The shared PWA is built and exercised in Chrome touch emulation. There was no Android SDK, emulator or attached Android phone on the build host. No APK is offered. A native build should depend on an Android hardware result first. If required, add a Kotlin Activity and an AndroidX WebKit WebViewAssetLoader host at https://appassets.androidplatform.net/assets/game/. Copy the verified static bundle to src/main/assets/game at build time. Keep Javascript and DOM storage enabled inside this host, deny file/content access, mixed content, external top-level navigation and untrusted native messages. Use a bounded app-private export with the system share sheet only on explicit user action. Forward pause/rotation, release touch captures and recover a killed renderer from durable storage. Register the wrapper as a separate platform in a new research schema before collecting any data there. Test with the system WebView on low-memory and mid-range physical devices, build a debug APK for the closed group and keep signing keys out of Git. Use app/src/main/assets/game for the payload, MainActivity.kt for the origin/lifecycle policy and FileProvider with a private cache path for explicit exports. Pin the Android Gradle Plugin, Gradle wrapper, JDK, Android SDK and androidx.webkit in the new project and CI after checking supported versions on the Android build host. Build with `./gradlew :app:assembleDebug`, install with `adb install -r app/build/outputs/apk/debug/app-debug.apk`, and test background, process death and offline reload before creating an internal signed AAB. Do not change the Python simulation to implement the wrapper. [Android local-content guidance](https://developer.android.com/develop/ui/views/layout/webapps/load-local-content)

## Mac and Windows

For macOS, use the target architecture’s Python, pygame-ce 2.5.8 and PyInstaller. For the reference Apple Silicon build use the package versions recorded in [the audit](BETA.md).

```sh
python3 -m venv build/freezer
build/freezer/bin/python -m pip install pygame-ce==2.5.8 pyinstaller==6.22.3
build/freezer/bin/python tools/package_macos.py --output build/beta-macos
codesign --verify --deep --strict build/beta-macos/dist/Shroud.app
```

Open the .app directly or use the ZIP from that directory. Local ad-hoc signing does not confer external developer trust. For arbitrary downloaded copies, use your Developer ID Application identity with hardened runtime in the freezer, sign the app and all nested executables, notarize the archive with your account, staple, and test the downloaded build on a clean Mac. Never ask testers to disable Gatekeeper. This build targets Apple Silicon. Build and test x86_64 or universal separately for Intel. [Apple notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)

The Mac ZIP uses the project’s ninja app icon and bundle version 0.3.0 (3). The acceptance build was launched locally with a temporary profile.

For Windows obtain the **Windows embeddable package (64-bit)** from [CPython 3.13.17](https://www.python.org/downloads/release/python-31317/) and the **cp313-cp313-win_amd64** wheel from [pygame-ce 2.5.8](https://pypi.org/project/pygame-ce/2.5.8/#files). The packager checks the complete upstream SHA-256 digests before extraction. Example, using the downloaded archive names in the working directory:

```sh
python3 tools/package_windows.py python-3.13.17-embed-amd64.zip pygame_ce-2.5.8-cp313-cp313-win_amd64.whl mobile/runtime-licenses/PYGAME-LGPL.txt build/Shroud-Beta-Windows-x64.zip
```

For Windows acceptance, extract on a clean x64 Windows machine, launch with no installed Python, test sound, save and resume, export, then repeat from a folder with spaces. Check OS reputation warnings and dependency updates before sharing. The embeddable interpreter is pinned for this candidate. It is not a claim of ongoing maintenance or of a clean security scan.

## Your physical iPhone

**Build 11** launches an offline SpriteKit Story campaign. No Mac, server, web account or connection is needed during play. The asset and level folders are bundled directly. From a source checkout, build the ordinary mobile directory once before opening the project so the opt-in Classic mode is available. The prepared Shroud-iPhone-Xcode.zip includes that directory. The existing installation can keep Classic saves when updated in place using the same identifier and signing team. Upgrade in place to preserve local Story progress, old combat entries, the selected trail and the pending boost. Native rules 6 enable local history for new saves. Previous choices are preserved. Sharing requires separate consent. See the [organizer checklist](STORY_PILOT.md) before submitting a build. Never uninstall a copy containing a wanted local save. Avoid switching identifiers if preserving existing saves matters.

For a GUI-only run with those resources already built, open **mobile/ios/Shroud.xcodeproj**. Select the **Shroud** scheme and your iPhone. Use **Product → Scheme → Edit Scheme → Run → Info → Build Configuration → Release** for timing comparisons. After the signing steps below, press Run, stop the debug session and tap the Home Screen icon. Test with the Mac asleep. If your development profile expires, sign and install again. A TestFlight invitation is the intended route for other testers.

On the device, turn on the frame display in Settings. Check a first run, a busy fight in Shroud at Dawn, changing apps and resuming, and a second pass after 15 minutes of play. Record model, OS, Low Power Mode, heat, FPS and intervals over 25 ms. These counts measure SpriteKit updates. Use Instruments to verify presentation and frame pacing. A steady 60 FPS remains a device acceptance target.


1. Install Xcode with support for your phone’s iOS version. Connect and unlock the phone, trust the Mac and pair it in **Window → Devices and Simulators**. Enable **Settings → Privacy & Security → Developer Mode** when prompted and restart the phone. [Apple device workflow](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices), [Developer Mode](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)
2. Add your Apple account under **Xcode → Settings → Accounts**. Select the Shroud **app** target, enable automatic signing and select your own team. Use a unique bundle identifier you control. A Personal Team can be used for personal development subject to Apple’s provisioning limits. TestFlight uses an enrolled developer team.
3. If several phones have been paired to this Mac, check the **exact name** first. Run `python3 tools/ios_device.py --device-name "Your phone name" --check-device`. This reads the local Xcode inventory and makes no account or device change. No match or duplicate names halt name selection. The build command also accepts --device-name in place of --device. Never select a different device just because it has the active tunnel.
4. Either build the mobile directory as above, open mobile/ios/Shroud.xcodeproj, select your phone and press Run, or run the helper below. Substitute the team ID shown in your developer account, the hardware identifier from Devices and Simulators and your own bundle ID. No account details belong in source control.

```sh
python3 tools/ios_device.py --team YOURTEAMID --device YOUR_DEVICE_UDID --bundle com.yourstudio.shroud.beta --cache build/runtime-cache --print-only
python3 tools/ios_device.py --team YOURTEAMID --device YOUR_DEVICE_UDID --bundle com.yourstudio.shroud.beta --cache build/runtime-cache
```

The second command may register this one device and obtain a development profile through Xcode, then installs and launches the app. It does not upload a build. The laptop build of the unsigned iOS device target cannot be installed as a signed app. If automatic signing fails, check the pairing, account, bundle identifier and profile in Xcode. Do not send signing certificates or passwords to the project.

## TestFlight and acceptance

With approval, use a unique App Store Connect app record, the same team, a registered bundle identifier and an available build number in Info.plist. Build the public-config bundle, select the Shroud scheme and a generic iOS device, then Product → Archive. In Organizer validate and distribute to App Store Connect. Supply accurate export-compliance answers, privacy information, a support contact and test notes. Wait for processing. Add internal testers in TestFlight, or submit an external group for Beta App Review and then invite only the approved addresses. No public invitation link is needed. [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/), [external invitations](https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers)

- [ ] Record accepted commit, versions, SHA-256 of each outgoing archive, dependency notices and owner clearance for supplied assets.
- [ ] Pass Python, SQL contract, web journeys, offline retry, stale-tab, full campaign and simulator tests from clean source.
- [ ] Run demanding late encounters on real phones for at least 20 minutes. Log first play latency, p95 frame time, interruptions, audio return, temperature, battery change and memory-related reloads.
- [ ] Test both thumb layouts and enlarged text at the smallest safe area. Include VoiceOver or TalkBack users where relevant. Record which actions are inaccessible.
- [ ] Validate signed clean-machine installs and restoring a previous beta save. Keep the previous package available. Back up a local save before testing a downgrade.
- [ ] Confirm public and research origins, version, consent boundaries, data arrival, withdrawal and owner erasure independently. Never send a study-enabled build to the general cohort by mistake.
- [ ] Obtain approval before sharing any URL, sending invitations, publishing or incurring charges. Include the [short tester guide](BETA_TESTERS.md), [offline feedback form](beta-feedback.html) and a private feedback address. You can package both handouts using the command below.

```sh
python3 -m zipfile -c build/Shroud-Tester-Pack.zip docs/BETA_TESTERS.md docs/beta-feedback.html
```
