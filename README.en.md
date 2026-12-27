# Audo-mmi-mib3-emu

[简体中文](README.md) · English · [Setup and controls](docs/setup.en.md) · [Screenshots](#screenshots) · [AGPLv3](LICENSE)

**[Download the Windows x64 EXE · v1.0.0 · 426 MiB](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu.exe)** · [Release notes](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/tag/v1.0.0) · [SHA-256](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/SHA256SUMS.txt) · [Desktop build source](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu-v1.0.0-desktop-source.zip)

The single EXE includes the P3695 HMI and its runtime. Double-click to open the Chinese Q7 4M home screen. F6 switches to A6 C8. No separate firmware import or Python installation is required. The EXE supports a local desktop cluster and has no phone remote or LAN listener.

**Run the Audi MIB3 P3695 Angular HMI on Windows.** The same application loads either the A6 C8 or Q7 4M configuration. Qt WebEngine executes the JavaScript, routes and components from the update. The project supplies vehicle state, media playback, settings storage and a bridge to an optional desktop cluster.

One drive profile change illustrates the division of work. The original component selects Dynamic. An adapter reads `dynamic_sport` and encodes it as `03`. When an AU651 desktop cluster is connected, the bridge waits for a **new** state reporting mode `3` before acknowledging the write. [Jump to the wire example](#one-drive-profile-write).

[![Chinese MIB3 home screen on Windows](docs/screenshots/home.png)](docs/screenshots/home.png)

## Desktop release and repository source

| Package | Contents | Inputs |
| --- | --- | --- |
| [Windows x64 executable](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu.exe) | P3695 HMI, local services, Qt and Python runtime | About 670 MiB for the per-user cache on first launch |
| [Desktop build source](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu-v1.0.0-desktop-source.zip) | Desktop-only application, C# launcher, packaging scripts and tests | Reuse the verified release assets or supply an imported P3695 tree and three local WAV samples |
| [Repository source](docs/setup.en.md) | Python development version with optional phone support | Python dependencies and an authorized P3695 archive or previously imported assets |

<details>
<summary>Verify the unsigned v1.0.0 Windows executable</summary>

The file is **446,848,000 bytes**. Its SHA-256 is also available in the [release checksum file](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/SHA256SUMS.txt).

```text
1ea7128273dc476e631e76bd5db7e28c523a835be17f15d122778ed3847dbfe4
```

The [archive checksum](SHA256SUMS) below applies to the original firmware 7z file. See [verification steps](docs/setup.en.md#desktop-release).

</details>

## What runs where

| Layer | Implementation | Scope |
| --- | --- | --- |
| HMI | Original entry point, compiled Angular application, lazy-loaded pages, fonts and Chinese resources | Runs inside desktop Chromium. The head unit kernel and complete OS are outside this project. |
| Services | Local VIWI-style resources, variant selection and selected persistent settings | Radio, phone, seats and lighting use simulated data. The navigation tile has no map engine attached. |
| Media | Qt Multimedia decodes local audio and reports playback state | Tracks come from the computer. No tuner or vehicle audio hardware is involved. |
| Cluster | Optional local AU651 revision 0262 desktop service | The project defines the SOME/IP service IDs and payloads. No vehicle bus is connected. |

```mermaid
flowchart TD
  A["P3695 update"] -->|Read two partitions| B["Application files and assets"]
  B -->|mmilab://app| C["Qt WebEngine · Original Angular HMI"]
  D["adapter.js · Boot and variant"] -->|DocumentCreation| C
  C <-->|Observable| E["services.js · Resources and subscriptions"]
  E <-->|audio.js / QWebChannel| F["Qt Multimedia and preferences"]
  C <-->|mmiDriver| G["panel.py · Qt main thread"]
  G <-->|State and commands| H["gateway.py · asyncio thread"]
  H <-->|Local SOME/IP over mutual TLS| I["cluster.py · Desktop adapter"]
  I <-->|Loopback WebSocket| J["Optional AU651 0262 service"]
```

## From the update to a rendered page

### Two partitions and two logical origins

The tested European archive is `MPR3_ER_AU_P3695 8W0906961CJ.7z`, exactly **5,849,299,798 bytes**. The [SHA-256](SHA256SUMS) covers the original archive in full. Renaming the file leaves the digest unchanged. Repacking it can change the digest. A match identifies the sample and says nothing about suitability for flashing a vehicle.

```text
d0f60633a09eea41d3affcfadd9ba613fe95b436f31f8cf68a271d771e21f1ed
```

| Member | Bytes | TFFS origin | Imported paths | Files |
| --- | ---: | ---: | --- | ---: |
| `hmi_ui_res.img` | 394,264,576 | `0x00` | `ui/{decorators,esel,i18n,icons}` | 6,960 |
| `opt_ivi_C3.img.swup` | 2,705,326,208 | `0x80` | `opt/hmi/ui/app` | 127 |

The [partition reader](import_firmware.py#L15-L87) maps logical offset `n` in the second volume to file position `n + 128`. The partition hash still covers the entire member, including the first 128 bytes. Read-only traversal is limited to selected paths. It skips encrypted entries and checks the flag again after resolving indirect nodes.

For the repository version, the [import path](import_firmware.py#L100-L126) verifies the full archive and both partition digests, checks file lengths and counts, then renames the staging directory to `P3695`. For **existing** assets, [preflight](preflight.py#L10-L35) checks five fingerprints covering the entry page, main bundle, vendor bundle, car module and Chinese strings. This narrower check leaves the rest of the asset tree unverified.

### How a local URL resolves

[`Assets.requestStarted`](mmi.py#L42-L67) exposes both directories under a single origin, `mmilab://app`. This preserves relative URLs across the initial page, Angular chunks and translations.

| Request | File lookup |
| --- | --- |
| `/index.html`, `/main.…js` and lazy-loaded chunks | Relative to `opt/hmi/ui/app/` |
| `/decorators/…`, `/esel/…`, `/icons/…` | Same path under `ui/` |
| `/i18n/ten-inch/zh_CN.json` | Fall back to `.json.gz` when the JSON file is absent. Decompress it and reply with `application/json`. |

The handler decodes the URL, rejects traversal, checks the resolved path against the assigned root and returns a `QBuffer` owned by the request. The HMI uses an off-the-record profile with an in-memory cache. The request interceptor allows the application origin and `data`, `blob` and `about`. The HMI needs no HTTP listener.

## Reconstructing the service environment

Loading the entry point gets the renderer started. Angular components still expect configuration, users, language, vehicle and persistence resources. An observable that publishes an empty list can complete initialization. An observable that never emits may leave the same view waiting indefinitely.

1. [`mmi.py`](mmi.py#L153-L175) assembles the playlist, preferences, `adapter.js` and `services.js` into a script injected in the main world at `DocumentCreation`.
2. [`adapter.js`](mmi_link/adapter.js#L35-L76) queues `labOptions` on `webpackJsonp` to access service classes and RxJS within this build. Configuration resources retain their original prototypes. The adapter overrides selected getters for `configurations`, `components` and `persistenceentries`. The `last-mode` query resolves to `["main","home"]`.
3. [`services.js`](mmi_link/services.js#L1-L85) uses a `Proxy` to dispatch `retrieve…Objects`, `retrieve…Object` and `retrieve…Count` to a paged list, individual object or count. `watch` schedules the first emission, subscribes by resource key and suppresses identical snapshots. With `autosubscribe: false` it completes after the first result. Unsubscribing clears timers and callbacks.
4. [Language selection](mmi_link/adapter.js#L132-L145) waits for `au3-main`, enters Angular's `NgZone` and calls `changeLanguage('zh_CN')` so change detection can update the view.

For example, [adding a radio favorite](mmi_link/services.js#L447-L493) rebuilds `radio/favorites` from station IDs, reconciles the selection and calls `notify`. Subscribers get a new list. Only the station IDs need to survive a restart.

### Defining a usable home screen

Chromium can emit `loadFinished` before the UI is usable. [`readiness` and `result`](mmi.py#L161-L215) inspect the Angular instance on `au3-home-screen`, the selected variant, the Chinese vehicle label, decoded icons and grid position. If the initial page is 0, the adapter waits for at least eight tiles and calls `moveToPage(1)`. The overlay clears only when at least eight home images have decoded and the radio tile is within the expected horizontal bounds.

The [UI regression](mmi.py#L224-L265) uses Qt mouse events to enter Vehicle → Vehicle data and Settings → General. Each check requires both the expected route and visible text. A route change alone could leave a blank view undetected.

> **Build coupling** · Module IDs such as `DB1y`, `pgjS`, `orAb` and `TpwV`, the `webpackJsonp` queue and `ng.probe` depend on this build. A different MIB3 branch requires checking the module graph, service contracts and component probes in addition to the archive digest.

## One drive profile write

The [variant adapter](mmi_link/adapter.js#L80-L129) uses the simulation factory already present in this build. The original profile component owns its options and selection. The bridge maps profile names to integers and supplies a local `lift` entry for the SUV.

| Vehicle | Variant ID | Profiles accepted by the bridge |
| --- | --- | --- |
| A6 C8 | `58100` | `1 comfort`, `2 auto_normal`, `3 dynamic_sport`, `5 efficiency`, `7 individual` |
| Q7 4M | `53600` | All five above, plus `4 offroad_level_1` and `6 lift` |

**From the click to the request.** The wrapper around `updateGeneralSettingObject` calls the original update and reads the resulting `activeProfile`. The JS queue keeps up to four changes. The [Qt main thread](mmi_link/panel.py#L161-L191) polls approximately every 46 ms on the drive select page and every 265 ms elsewhere. It takes the last user selection from the batch. The `sending` guard prevents an incoming cluster update from becoming a new outbound click. A generation counter invalidates callbacks from earlier page loads.

**From the request to readback.** The [gateway](mmi_link/gateway.py#L150-L187) passes commands to an asyncio thread. `Link` uses mutual TLS 1.3 over a dynamically allocated TCP port on `127.0.0.1`. The client asks for an initial snapshot with `GET` and receives changes via `EVENT`. Both SOME/IP endpoints run within this project. A separate loopback WebSocket connects the adapter to the desktop cluster. There is no SOME/IP-SD broadcast.

Each connection has its own identity checks. The [local identity module](mmi_link/identity.py#L95-L105) creates a short-lived CA and separate server and client certificates. Both peers require certificate verification. The handshake authenticates the two local SOME/IP endpoints. Cluster pairing is verified separately on the WebSocket connection.

The [cluster adapter](mmi_link/cluster.py#L11-L110) checks the PID listening on `127.0.0.1:8262` before presenting its pairing credential. It then checks the welcome message and revision `0262`. A write records the receive counter, sends `mode` and polls every 20 ms for up to 96 iterations. A positive reply requires both conditions below.

- A newer update has arrived, so `received > counter`.
- The reported `mode` equals the requested value. A matching stale value or a successful socket write alone cannot confirm a change.

The client correlates replies by session ID with a 2.6 s deadline. Cluster samples expire after 3 s without a refresh. In standalone mode the HMI can still change its local selection, with no cluster confirmation.

### Reproducible packet examples

[`someip.py`](mmi_link/someip.py#L5-L46) uses network byte order. Its `!HHIHHBBBB` header is 16 bytes long. `Length` counts eight bytes from the client ID onward, plus the payload. Service `0x6D33` exposes `0x0001` for reads, `0x0002` for writes and `0x8001` for notifications. Requests use client ID `0x4101`. Notifications use zero.

These lines show a request for Dynamic in session `0x002A` and two alternative outcomes, success and unconfirmed write. The bytes are application data before TLS framing.

```text
6d 33 00 02 00 00 00 09 41 01 00 2a 01 01 00 00 03
6d 33 00 02 00 00 00 09 41 01 00 2a 01 01 80 00 03
6d 33 00 02 00 00 00 08 41 01 00 2a 01 01 81 04
```

The `!IBBBBBbHHhH` state payload occupies 18 bytes. This synthetic example was generated with the project encoder.

```text
00 00 12 34 0f 03 01 01 02 04 02 d5 09 10 ff fb 02 00
```

| Payload offset | Fields | Decoded sample |
| --- | --- | --- |
| `0–3` | Sequence number, uint32 | `0x1234` |
| `4` | Bits 0 through 4 indicate paired, display on, ignition, engine and readback present | `0x0F`, first four bits set |
| `5–9` | Mode, layout, power, selector position and signed gear | `3 / 1 / 1 / 2 / 4` |
| `10–13` | Speed × 10 and engine speed | `0x02D5 ÷ 10 = 72.5 km/h` and `0x0910 = 2320 rpm` |
| `14–17` | Signed outside temperature × 2 and remaining range | `−5 ÷ 2 = −2.5 °C` and `512 km` |

The [protocol tests](tests/test_protocol.py) compare the bytes quoted in both READMEs with encoder output. They also cover split and coalesced TCP reads, malformed lengths, truncation, session wraparound, a mutual TLS round trip, stale state and a mismatched mode. The loopback test supplies its own state provider and needs no external cluster.

## Crossing the browser boundary

- **Media.** [`audio.js`](mmi_link/audio.js#L14-L27) forwards a track index, playback state and optional seek time through QWebChannel. [Python](mmi_link/audio.py#L87-L115) validates the index and time, then resolves the file from a locally enumerated list. `QMediaPlayer` reports position, duration, errors and end-of-track events back to [`mmiPlayback.sync`](mmi_link/services.js#L139-L184). The player drives the progress display.
- **Preferences.** [`Store`](mmi_link/preferences.py) uses a separate file per model and limits keys, accepted values and input size. Changes are written to a `.part` file and committed with `os.replace`. Saves carry a page identifier to reject stale callbacks after a reload. The [settings bindings](mmi_link/services.js#L394-L444) define the supported fields.

## Optional phone channel in the repository version

The phone shows the same view. The LAN listener stays off unless `MIB3_LAN` is configured. The [gateway](mmi_link/gateway.py#L107-L149) validates the subnet, Host and Origin. The HTTPS page and WSS stream share the same host. A pairing code expires in five minutes and becomes invalid on use. A process-local session lasts up to eight hours. Revocation invalidates existing sessions.

[Capture](mmi_link/panel.py#L211-L233) is limited to the MMI widget with a single-slot encoding queue. The [sender](mmi_link/gateway.py#L286-L312) prefixes each JPEG with `M` or `C` and a four-byte big-endian sequence number. It permits two unacknowledged frames. If the oldest has waited more than three seconds, the sender clears its outstanding set and sends a fresh image. Input must match the session, stream number and page generation. Events older than 480 ms are discarded. Acknowledgments, browser draw rates and Qt paint events are separate measurements.

## Screenshots

Select a screenshot to open the original. The audio example uses a local test file.

| A6 C8 · Dynamic | Q7 4M · Allroad |
| :---: | :---: |
| [![A6 C8 · Dynamic](docs/screenshots/a6-dynamic.png)](docs/screenshots/a6-dynamic.png) | [![Q7 4M · Allroad](docs/screenshots/q7-allroad.png)](docs/screenshots/q7-allroad.png) |

| Driver’s seat · Wave massage | Ambient lighting · Maritime |
| :---: | :---: |
| [![Driver’s seat · Wave massage](docs/screenshots/seat-massage.png)](docs/screenshots/seat-massage.png) | [![Ambient lighting · Maritime](docs/screenshots/ambient-lighting.png)](docs/screenshots/ambient-lighting.png) |

| Local audio playback | Simulated radio · FM 93.4 |
| :---: | :---: |
| [![Local audio playback](docs/screenshots/media.png)](docs/screenshots/media.png) | [![Simulated radio · FM 93.4](docs/screenshots/radio.png)](docs/screenshots/radio.png) |

<details>
<summary>Repository version only · phone controls</summary>

Both views were captured in a mobile-sized browser on the PC.

<p align="center">
  <a href="docs/screenshots/mobile-drive.png"><img src="docs/screenshots/mobile-drive.png" alt="Drive mode" width="235"></a>
  <a href="docs/screenshots/mobile-media.png"><img src="docs/screenshots/mobile-media.png" alt="Media library" width="235"></a>
</p>

</details>

## License and assets

The original project code is licensed under the [GNU Affero General Public License v3.0](LICENSE) (`AGPL-3.0-only`). This repository contains source code, checksums and screenshots. The desktop release bundles the HMI assets used at runtime. Importing a separate firmware archive is specific to the repository workflow. Trademarks and third-party material visible in screenshots remain with their respective owners. This project is independent of Audi AG.
