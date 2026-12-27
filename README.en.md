# Audo-mmi-mib3-emu

[简体中文](README.md) · English

Run the Chinese Audi MIB3 interface on Windows with **A6 C8** and **Q7 4M** profiles. The interface is read from your own P3695 update archive. This repository contains the emulator source and verification tools.

## Verify the archive

Drag the **original `.7z` file** onto [Check-Firmware.cmd](Check-Firmware.cmd). Renaming the file is fine. Repacking it changes the digest.

| Field | Tested sample |
| --- | --- |
| Version | `MPR3_ER_AU_P3695` (Europe) |
| Media ID | `8W0906961CJ` |
| Filename | `MPR3_ER_AU_P3695 8W0906961CJ.7z` |
| Size | 5,849,299,798 bytes |

**SHA-256** · [SHA256SUMS](SHA256SUMS)

```text
d0f60633a09eea41d3affcfadd9ba613fe95b436f31f8cf68a271d771e21f1ed
```

A match identifies the complete archive used for testing. It does not establish provenance or vehicle compatibility.

## Quick start

1. Install [Python 3.14](https://www.python.org/downloads/windows/) and [7-Zip](https://www.7-zip.org/) on 64-bit Windows. Make `python.exe` available on PATH and allow 4 GiB of temporary space.
2. [Download the source ZIP](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/archive/refs/heads/main.zip) and extract it. Drag an authorized copy of the original archive onto `Setup.cmd`. Setup downloads Python dependencies on first use, then verifies and imports the archive locally.
3. Double-click `start-Q7.cmd` or `start-A6.cmd`.

The importer reads only unencrypted UI files and stores them in `MIB3-data/P3695` beside the repository. For existing assets, see [manual setup](docs/setup.en.md).

| Key | Action |
| --- | --- |
| F2 | Pair a phone or revoke access |
| F5 / F6 | Refresh / switch vehicle |
| F7 / F11 | Select a local audio folder / full screen |

## Scope

Local audio playback is functional. Radio, calls, seats and vehicle settings use simulated data. LAN phone control and the AU651 desktop cluster link are disabled by default. See [connections](docs/setup.en.md#connections).

This project runs the interface with local services. Full head-unit boot, map navigation, cellular calls and vehicle control are outside its current capabilities. This project is independent of Audi AG. Keep proprietary assets, pairing codes, certificates and logs out of commits.
