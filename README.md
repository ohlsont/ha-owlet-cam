<p align="center">
  <img src="custom_components/owlet_cam/brand/logo.png" alt="Owlet Cam" width="320">
</p>

# Owlet Cam for Home Assistant

[![Validate](https://github.com/ohlsont/ha-owlet-cam/actions/workflows/validate.yml/badge.svg)](https://github.com/ohlsont/ha-owlet-cam/actions/workflows/validate.yml)
[![Tests](https://github.com/ohlsont/ha-owlet-cam/actions/workflows/tests.yml/badge.svg)](https://github.com/ohlsont/ha-owlet-cam/actions/workflows/tests.yml)
[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://www.hacs.xyz/)
[![GitHub release](https://img.shields.io/github/v/release/ohlsont/ha-owlet-cam)](https://github.com/ohlsont/ha-owlet-cam/releases)
[![License](https://img.shields.io/github/license/ohlsont/ha-owlet-cam)](LICENSE)

Bring an Owlet camera into Home Assistant as a native camera entity. View live
H.264 video, request snapshots, make recordings, monitor connection health, and
optionally expose room sensors from the embedded camera session or a compatible
external bridge.

> [!CAUTION]
> This project is independent, unofficial, and currently pre-release. Embedded
> mode uses reverse-engineered behavior and user-supplied proprietary files.
> It has passed bounded real-camera testing on one Owlet Cam 1 and Home
> Assistant Yellow, but it is not yet a stable or generally supported release.

Owlet Cam is not affiliated with, endorsed by, or supported by Owlet or
ThroughTek.

## Quick navigation

- [Capabilities](#what-works)
- [Requirements and tested support](#requirements-and-support)
- [Install with HACS](#installation-with-hacs)
- [Embedded setup](#set-up-embedded-experimental-mode)
- [External bridge fallback](#set-up-external-bridge-mode)
- [Entities](#home-assistant-entities)
- [Options](#options-and-stream-behavior)
- [Privacy and security](#privacy-and-security)
- [Troubleshooting](#repairs-and-troubleshooting)
- [Beta testing and support](#beta-testing-and-support)
- [Known limitations](#known-limitations)

## What works

| Capability | Embedded experimental | External bridge fallback |
|---|---|---|
| Native Home Assistant camera | Yes | Yes |
| Live video | H.264 through a loopback-only MPEG-TS source | Bridge-provided RTSP |
| Incoming audio | Experimental AAC-LC; enabled by default | Bridge-provided |
| Still images | Yes | Bridge snapshot or stream |
| `camera.snapshot` | Tested on Yellow | When the source supports it |
| `camera.record` | Tested on Yellow | When the source supports it |
| Temperature, humidity, sound, light and Wi-Fi sensors | Experimental; available while the embedded camera session is active | When exposed by the bridge |
| Owlet cloud login | Required | Not required |
| Private desktop-prepared `.owletcam` package | Required once during setup | Not required |
| Architecture | AArch64 and x86-64 | Any Home Assistant architecture supported by the bridge client |
| Validation status | Bounded real Owlet Cam 1 validation on Yellow | Automated fake-bridge coverage; real bridge gate pending |

Embedded incoming audio is experimental and enabled by default. Its
separate-pipe and AAC/MPEG-TS path has automated, synthetic, and
bounded real-camera Yellow FFprobe coverage. Owlet Cam 1 supplied AAC-LC in
native ADTS framing at 8 kHz mono without audio or video transcoding. Audible
Home Assistant live-view playback was confirmed on Yellow. Two-way talk is not
supported.

## Choose a connection mode

### Embedded experimental

This is the primary setup path. It runs the camera protocol helper as an
isolated child process inside Home Assistant Core, without a bridge computer or
separate service. Native Owlet/ThroughTek libraries are never loaded into Home
Assistant's Python process, and all internal media listeners bind to
`127.0.0.1`.

Embedded mode requires a compact private `.owletcam` package prepared from an
Owlet application that you legitimately obtained. Use `arm64-v8a` for AArch64
hosts such as Home Assistant Yellow and `x86_64` for x86-64 hosts. The project
does not distribute an APK, proprietary library, SDK licence key, or camera
credential.

### External bridge fallback

Use this secondary mode only when you already run a compatible
[`btoth525/Owlet-To-Rtsp`](https://github.com/btoth525/Owlet-To-Rtsp) bridge or
the embedded runtime does not support your Home Assistant architecture or
camera. Home Assistant talks to the bridge's HTTP API and uses its RTSP stream.
MQTT and a separate Generic Camera configuration are not required.

This mode requires a separate always-on bridge host. It remains supported as an
architecture-independent compatibility fallback. The adapter has comprehensive
automated coverage, but its real-bridge acceptance gate has not yet been
performed by this project.

## Requirements and support

- Home Assistant `2024.11.0` or newer.
- UI configuration through a config entry; YAML setup is not supported.
- HACS for the normal installation path.
- For embedded mode: Home Assistant OS on AArch64 is the only validated target.
- Tested camera: Owlet Cam 1, identified by the owner; firmware version was not
  available.
- Tested account region: Europe / EMEA. World / US has automated fixture
  coverage but no real-account gate.

Other camera models, architectures, and installation types must be considered
unsupported until they are recorded in [TEST_REPORT.md](TEST_REPORT.md).

## Installation with HACS

Owlet Cam is distributed as a public HACS custom repository. It is not yet part
of the HACS default repository list, so add it once using the repository URL
below.

The public repository passes HACS Action validation. Release `v0.9.2` also
completed a HACS-managed install/update on Home Assistant Yellow: HACS added the
custom repository, downloaded the release, preserved the existing private
`userfiles`, restarted Core and restored the existing camera entry. A clean
first-time setup on another household's installation is still requested from
early testers.

1. Install and configure [HACS](https://www.hacs.xyz/docs/use/).
2. Open HACS, select the three-dot menu, and choose **Custom repositories**.
3. Enter `https://github.com/ohlsont/ha-owlet-cam` and select
   **Integration**.
4. Select **Owlet Cam**, download a release, and restart Home Assistant.
5. Go to **Settings → Devices & services → Add integration** and search for
   **Owlet Cam**.

HACS preserves the integration's private `userfiles` directory across updates.
Never copy that directory into an issue or backup intended for sharing.

## Set up embedded experimental mode

### 1. Prepare a private `.owletcam` package

Download `owlet-cam-prepare.pyz` and its checksum from the same GitHub release
as the integration and verify the checksum. Run it with Python 3.12 or newer on
a desktop computer; do not run application acquisition inside Home Assistant.

#### Native x86-64 hosts

Install a release that includes `owlet-cam-helper-x86_64.tar.gz`.
Use a Dream application archive that contains the `x86_64` split, or export an
installation from a Play-enabled x86-64 Android emulator with the `adb`
subcommand. Add `--abi x86_64` when preparing the package:

```bash
python3 owlet-cam-prepare.pyz archive dream.apkm owlet.owletcam --abi x86_64
```

If you restored a backup from an AArch64 host, open **Reconfigure** on the
existing Owlet Cam entry and upload the new package. Run **Run runtime probe**
after replacing it. The helper is selected automatically for the host.

#### QEMU fallback on x86-64

An x86-64 host can use the ARM64 helper and the `arm64-v8a` Owlet libraries with
QEMU user-mode emulation. The integration recognizes an existing fallback under
`custom_components/owlet_cam/userfiles/runtime/aarch64-emulated` and uses the
saved Dream libraries and SDK material. HACS preserves `userfiles`. When the
integration version changes, Owlet downloads the matching ARM64 helper into
`aarch64-emulated/current` and reuses the saved emulator.

To provision the fallback, obtain `usr/bin/qemu-aarch64` from the Debian 13
`qemu-user` amd64 package version `1:10.0.13+ds-0+deb13u1`. The executable must
have SHA-256 `73cc2584f119f9e74c85c0a8549dbb6fd104ae3897a06a7500797f9e5b4d0943`.
Place it at `userfiles/runtime/aarch64-emulated/bin/qemu-aarch64` with mode
`0700`, then run **Run runtime probe** with the ARM64 application package or
the previously validated ARM64 files. The integration checks the emulator
before it runs. The QEMU executable comes from Debian and is stored locally.
[Debian qemu-user package](https://packages.debian.org/trixie/qemu-user)

To switch to native x86-64, move `aarch64-emulated` out of `userfiles/runtime`,
then reconfigure Owlet Cam with the native x86-64 package.

#### AArch64: credential-free APKPure download

Install [apkeep](https://github.com/EFForg/apkeep) 1.0.0 or newer from its
official release, make sure `apkeep` is available on `PATH`, then run:

```bash
python3 owlet-cam-prepare.pyz apkpure owlet.owletcam
```

This path requests the ARM64 Dream bundle (`com.owletcare.sleep`) from APKPure.
It requires no Android device, emulator, Google account, Owlet account, or
token. APKPure is a third-party distributor and receives the normal network
metadata associated with the download, including the requesting IP address and
package name.

The preparer does not trust APKPure's security label by itself. It creates the
package only when every executable Owlet/ThroughTek library is byte-for-byte
identical to a library set independently verified in both a signed APKPure
Dream bundle and a Google Play Dream installation. A new Dream release with
changed native code fails closed before `.owletcam` is created; use one of the
official-source alternatives below until the new library set has been reviewed.

#### Alternative: export an official installation with ADB

Use an authorized physical Android device or Play-enabled Android Studio
emulator with Dream already installed. Verify that Dream can show live video,
enable ADB, then run:

```bash
python3 owlet-cam-prepare.pyz adb owlet.owletcam
```

If more than one Android device is connected, add `--serial DEVICE`. The
default package is the current Dream app (`com.owletcare.sleep`); for the legacy
Owlet Care app, add `--package com.owletcare.owletcare`.

#### Alternative: use an existing application archive

If you already have a legitimate APK, APKM, XAPK, or ZIP archive, minimize it
without downloading anything:

```bash
python3 owlet-cam-prepare.pyz archive dream.xapk owlet.owletcam
```

#### Alternative: download directly from Google Play with apkeep

Create a private `apkeep.ini` containing a Google Play email and either an AAS
token or dispenser authentication token—never a Google password:

```ini
[google]
email = account@example.com
aas_token = your-aas-token
# Or replace aas_token with:
# auth_token = ya29...
```

Protect the file and pass only its path to the preparer:

```bash
chmod 600 /path/to/apkeep.ini
python3 owlet-cam-prepare.pyz apkeep owlet.owletcam \
  --config /path/to/apkeep.ini
```

Only the configuration-file path is passed on the command line. Google
credentials or tokens must not be passed as arguments. apkeep warns that using
Google Play may carry account or Terms-of-Service risk, so use a separate
account if appropriate. Delete `apkeep.ini` after creating the package.

The generated `.owletcam` file contains exactly the required libraries for the selected ABI,
the SDK licence key extracted from your application, and integrity metadata. It
contains no Owlet account password, Firebase token, or camera credential. It is
still private proprietary material: do not publish or share it. The preparer
does not install or execute anything from the downloaded Android application.

### 2. Add the integration

1. Add **Owlet Cam** and choose **Embedded experimental**.
2. Enter your Owlet email, password, region, camera serial, and camera name.
3. Select the prepared `.owletcam` package in Home Assistant's native file
   picker.
4. Finish setup. Native streaming is not started during the config flow.
5. Open the new Owlet Cam device, enable the disabled diagnostic entity
   **Run runtime probe**, and press it once.
6. Wait for **Runtime status** to become `ready` and
   **Native libraries compatible** to become on.

The camera serial normally begins with letters `OC`. The first character is the
letter `O`, not the digit `0`. Use the serial displayed in Dream; the
integration privately resolves any different internal camera identifier.

After the first successful explicit probe, future reloads and restarts rerun
the runtime safety gates automatically. The uploaded `.owletcam` package is
deleted after extraction by default, while the extracted libraries and SDK key
remain private so the camera can recover after a restart.

## Set up external bridge mode

This fallback requires an existing bridge host. Before setup, confirm that the
bridge itself can receive video and that Home Assistant can reach its HTTP(S)
API.

1. Add the **Owlet Cam** integration.
2. Choose **External bridge**.
3. Enter the bridge base URL.
4. Optionally enter API credentials, an explicit RTSP source, or disable TLS
   verification for a trusted local endpoint.
5. If the bridge returns multiple cameras, select the camera to add.

Create another config entry for each additional bridge camera. The integration
rejects duplicate camera entries.

## Home Assistant entities

Each camera is represented as one Home Assistant device.

### Camera and health

- Native camera entity with snapshots and, when available, stream support.
- Cloud reachability and camera-credential availability.
- Camera, stream, and bridge health in external mode.
- Authentication expiry.

### External bridge sensors

When supported by the bridge, the device exposes temperature, humidity, sound
level, illuminance, Wi-Fi signal, stream FPS, and reconnect count. Temperature
is requested in metric units and Home Assistant handles display conversion.

### Embedded room sensors

Enable **Experimental local sensors** in the integration options to add room
temperature, humidity, sound level, illuminance and camera Wi-Fi signal
entities. They reuse the single embedded camera session: temperature arrives
with video frames and the other readings use a bounded local telemetry request.
No second camera connection, MQTT broker or cloud sensor polling is introduced.

The entities retain their last valid value after viewing stops and update again
when a live-stream session is active. The feature remains opt-in. On the tested
Owlet Cam 1 / Home Assistant Yellow setup, a bounded v0.9.1 probe produced sound
level, illuminance and Wi-Fi readings. Temperature and humidity remained
unavailable, and the Dream app did not display either value during the same
validation period. Those two entities may therefore stay `unknown`; this is
consistent with the tested camera/firmware not currently reporting them, not
evidence that Home Assistant discarded app-visible readings.

### Embedded diagnostics

Runtime status, helper version, application version, ABI, library
compatibility, detected resolution/FPS, stream codec/profile/bitrate, frame
receipt, audio status/codec, safe audio failure code, and last bounded probe
results are available without exposing secret values. Diagnostic action buttons
are disabled by default.

## Screenshot

The embedded device page exposes runtime health and bounded diagnostic actions
without displaying account or camera credentials:

<p align="center">
  <img src="docs/images/embedded-diagnostics.jpg" alt="Owlet Cam embedded diagnostic entities in Home Assistant" width="390">
</p>

Camera imagery is deliberately excluded from repository screenshots to protect
the test household's privacy.

## Options and stream behavior

Open **Settings → Devices & services → Owlet Cam → Configure** to change
behavior. Options are grouped into general, external-bridge, and embedded
sections.

Defaults favor stability and coexistence with the official app:

- Keep camera session warm: off.
- Idle disconnect: 60 seconds.
- Incoming audio: on; disable it for video-only operation when necessary.
- Prefer direct P2P: observation only; not enforced.
- Experimental local sensors: off.
- Retain uploaded application package: off.

Embedded media starts when Home Assistant requests it and stops after the idle
timeout unless keep-warm is enabled. Multiple Home Assistant viewers share one
native camera producer. H.264 and supported AAC are copied without
transcoding. Audio uses a separate inherited helper pipe; an audio failure is
recorded and drained independently so the H.264 stream can continue.

## Reconfigure, reauthenticate, and remove private files

- Use **Reconfigure** to update camera/account details or replace the private
  `.owletcam` package.
- If authentication expires, Home Assistant starts the normal reauthentication
  flow and updates the existing entry rather than creating a duplicate.
- Reconfigure also provides a separate confirmation-gated action to delete all
  uploaded applications, extracted proprietary libraries, and SDK material.
  The verified open-source helper remains installed, but embedded video stops
  until a new package is supplied and validated.
- Removing the config entry unloads its entities and terminates supervised
  helper processes.

## Privacy and security

- The project never distributes Owlet APKs, ThroughTek libraries, SDK keys, or
  user camera credentials.
- Account credentials live in Home Assistant config-entry data, not in
  `userfiles`.
- Firebase and camera-session credentials are kept in memory and passed to the
  helper through stdin, never command-line arguments.
- Native protocol code runs in a separately supervised process and is never
  imported into Home Assistant's Python process.
- Internal media/control endpoints bind to loopback only.
- Helper release assets are exact-version pinned, SHA-256 verified, inspected
  for prohibited files, and installed atomically.
- Diagnostics, repairs, logs, and frontend errors use fixed redacted fields and
  safe error codes.
- No certificate interception, privileged mode, Docker access, host PID/IPC,
  AppArmor change, or separate Home Assistant add-on is required.

Read [SECURITY.md](SECURITY.md) for storage locations, deletion instructions,
binary verification, and vulnerability reporting.

## Repairs and troubleshooting

Home Assistant Repairs provide actionable guidance for missing packages,
missing application splits or libraries, wrong architecture, absent SDK key, checksum
failure, incompatible native runtime, reauthentication, obsolete helper
versions, and repeated stream recovery failure.

| Symptom | What to check |
|---|---|
| Owlet Cam does not appear in Add integration | Restart Home Assistant after the HACS download and confirm the repository type is **Integration**. |
| HACS cannot add the repository | Confirm GitHub is reachable, use exactly `https://github.com/ohlsont/ha-owlet-cam`, and select the **Integration** category under HACS custom repositories. |
| Camera serial is rejected | Use the app-visible value beginning with letters `OC`; do not type digit `0` as the first character. |
| Authentication fails | Verify the same email, typed password, and region in Dream. Apple/Google sign-in alone may not provide a usable Owlet password. |
| Runtime package is rejected | Regenerate it with the matching release's preparer. Do not rename an APK to `.owletcam`. |
| APKPure native libraries are not recognized | Dream's native code changed or the download is not the trusted build. Use ADB or the Google Play apkeep path and report the non-secret Dream version. |
| Missing native libraries | Prepare the package from an application with the Home Assistant host's split (`arm64-v8a` or `x86_64`). |
| Runtime download fails | Confirm the matching GitHub release contains the helper and checksum for the selected runtime. The QEMU fallback uses the AArch64 asset. |
| Runtime never becomes ready | Open the associated Repair, enable **Run runtime probe**, and download redacted diagnostics after the bounded probe. |
| Camera is temporarily unavailable | Wait for bounded recovery. If it persists, close the official app, leave keep-warm off, then use **Restart embedded stream**. |
| Live view has no audio | Confirm **Incoming audio** remains enabled in integration options, reopen the stream, and inspect **Audio status** / **Audio codec**. `unavailable` means the camera returned an unsupported codec or the isolated audio path failed; video should continue. |

## Beta testing and support

Follow the [safe beta checklist](docs/BETA_TESTING.md) and use the structured
[issue forms](https://github.com/ohlsont/ha-owlet-cam/issues/new/choose) for
reproducible bugs, feature requests, and compatibility reports. Ask setup
questions in [GitHub Discussions](https://github.com/ohlsont/ha-owlet-cam/discussions/categories/q-a).
See [SUPPORT.md](.github/SUPPORT.md) for routing and disclosure rules.

Never attach an APK, `.owletcam` file, native library, SDK key, account
password, token, camera identifier, AuthKey, AV password, private camera image,
or video. Inspect downloaded diagnostics before attaching them. Report security
or redaction failures through
[private vulnerability reporting](https://github.com/ohlsont/ha-owlet-cam/security/advisories/new),
not a public issue.

## Known limitations

- The project is a pre-release HACS custom repository and has not been accepted
  into the HACS default repository list.
- Embedded mode is validated only on AArch64 Home Assistant Yellow with one
  user-reported Owlet Cam 1.
- External bridge mode has automated compatibility tests but no completed real
  bridge/media acceptance gate.
- Embedded incoming audio is experimental. Real Owlet Cam 1 media passed the
  Core-local Yellow decode probe and audible Home Assistant live-view playback.
  Two-way talk and lullabies are unsupported. Embedded room sensors are
  experimental and update only while an embedded camera session is active.
- Cloud authentication and fresh camera connection metadata remain necessary;
  the project does not claim fully offline operation.
- Formal two-hour/overnight viewing, Companion app inside/outside LAN, physical
  camera/Wi-Fi/internet interruption, and broad multi-user tests were waived or
  remain unperformed. Bounded video, reload, restart, two-viewer, snapshot, and
  recording tests are recorded separately.
- The local brand art has not yet been submitted to Home Assistant Brands.

The complete, deliberately conservative evidence ledger is in
[TEST_REPORT.md](TEST_REPORT.md). Unsupported or waived tests are not claimed
as passed.

## Development

This is a clean-room implementation informed by public protocol observations.
Exact inspected reference commits, licences, whether source was copied, and
clean-room notes are recorded in [REFERENCE_VERSIONS.md](REFERENCE_VERSIONS.md).

Useful project documents:

- [CHANGELOG.md](CHANGELOG.md) — user-visible changes and release status.
- [TEST_REPORT.md](TEST_REPORT.md) — automated and real-system evidence.
- [SECURITY.md](SECURITY.md) — threat model, storage, deletion, and reporting.
- [CONTRIBUTING.md](CONTRIBUTING.md) — clean-room, testing, and pull-request rules.
- [docs/BETA_TESTING.md](docs/BETA_TESTING.md) — safe public-beta checklist.
- [helper/README.md](helper/README.md) — open-source helper build design.

Run the local quality suite with [uv](https://docs.astral.sh/uv/):

```bash
uv sync --all-groups
uv run pytest
uv run ruff format --check .
uv run ruff check .
uv run mypy custom_components scripts
uv run python scripts/check_secrets.py
uv run python scripts/validate_release.py
```

Contributions are welcome, especially evidence for additional camera models,
architectures, regions, and external bridge versions. Do not submit
proprietary files or captured secrets.

## Licence

This project's original clean-room source, documentation, tests, workflows, and
artwork are available under the [MIT licence](LICENSE), copyright 2026 Tomas
Ohlson and ha-owlet-cam contributors.

That licence does not cover user-supplied Owlet applications, Owlet/ThroughTek
libraries, SDK keys, camera credentials, or other proprietary material.
Separately distributed AOSP runtime components retain their own licences and
ship with their applicable notices. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the complete boundary.
