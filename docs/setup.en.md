# Local setup

[Back to the README](../README.en.md) · [简体中文](setup.md)

## Desktop release

[Download the Windows x64 EXE](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu.exe) · [Release v1.0.0](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/tag/v1.0.0) · [Desktop source](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu-v1.0.0-desktop-source.zip)

The EXE includes the HMI, its resources and the Qt and Python runtime. The launcher uses Windows .NET Framework. The file is unsigned. Verify the download with PowerShell.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Audo-mmi-mib3-emu.exe
```

Expected SHA-256 · [SHA256SUMS.txt](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/SHA256SUMS.txt)

```text
1ea7128273dc476e631e76bd5db7e28c523a835be17f15d122778ed3847dbfe4
```

Launch the EXE to enter the Chinese home screen. F5 reloads, F6 switches the model, F7 selects local media and F11 toggles full screen. The first run defaults to Q7 4M and later launches remember the last model. Cache and preferences live in `%LOCALAPPDATA%\AudoMMI\P3695`. The launcher checks cached files before reuse and replaces a damaged runtime from the embedded archive.

This edition has no phone pairing, remote webpage or LAN control listener. The original Phone tile remains in the simulated HMI. Map navigation and real vehicle control are outside this build.

## Repository source setup

The following sections cover the Python project from the repository, including the optional phone connection. The release EXE works independently of these steps.


1. Install [Python 3.14](https://www.python.org/downloads/windows/) and [7-Zip](https://www.7-zip.org/) on 64-bit Windows. Make `python.exe` available on PATH and allow 4 GiB of temporary space.
2. [Download the source ZIP](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/archive/refs/heads/main.zip) and extract it. Drag an authorized copy of the original archive onto `Setup.cmd`. Setup downloads Python dependencies on first use, then verifies and imports the archive locally.
3. Double-click `start-Q7.cmd` or `start-A6.cmd`.

The importer reads only unencrypted UI files and stores them in `MIB3-data/P3695` beside the repository. For existing assets, see [manual setup](#existing-assets).

| Key | Action |
| --- | --- |
| F2 | Pair a phone or revoke access |
| F5 / F6 | Refresh / switch vehicle |
| F7 / F11 | Select a local audio folder / full screen |

Drop the archive onto [Check-Firmware.cmd](../Check-Firmware.cmd) to compare the original 7z file against [SHA256SUMS](../SHA256SUMS).

## Check an archive

The read-only checker uses only the Python standard library. Quote paths containing spaces.

```powershell
python .\check_firmware.py "D:\Firmware\MPR3_ER_AU_P3695 8W0906961CJ.7z"
```

Exit code `0` means both size and SHA-256 match. Code `1` means a mismatch. Code `2` means cancellation or a file error.

## Existing assets

Keep assets outside the repository and preserve this layout.

```text
P3695/
├── opt/hmi/ui/app/index.html
└── ui/
    ├── decorators/
    ├── esel/
    ├── i18n/
    └── icons/
```

Run PowerShell in the project directory. Replace the sample path with your own.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:MIB3_ASSETS = "D:\Firmware\P3695"
.\start-Q7.cmd
```

For an original archive, `Setup.cmd` installs extra dependencies and verifies the whole file and both partitions. The importer uses the read-only [tffsmount](https://github.com/NetherlandsForensicInstitute/tffsmount) interface and skips encrypted entries. For a custom 7-Zip installation, point `MIB3_7Z` to `7z.exe`.

## Connections in the repository version

- **Phone** — Set `$env:MIB3_LAN = "your-private-IPv4/prefix"` in the same PowerShell session before running `.\start-Q7.cmd`. This requires a DHCP-assigned private IPv4 address with prefix length 24 through 30. Use HTTPS port `8743` on a trusted LAN only.
- **Pairing** — Press F2 on the PC. On the same LAN, scan the QR code or enter the one-time code. If your phone requires a trusted certificate, use only your own public root certificate in `.local` after comparing its SHA-256 with F2. Codes expire after five minutes. Sessions last up to eight hours. F2 can revoke access. Keep QR codes, private keys and runtime files private.
- **Simulated cluster** — The optional AU651 0262 desktop service runs separately. Point `MIB3_CLUSTER_DIR` to its runtime directory containing `service.json` and `pairing.json`. The adapter checks the process listening on `127.0.0.1:8262` and the pairing state. Leave this variable unset for standalone operation. The internal SOME/IP link uses a project-specific service ID and mutual TLS.

## Tests

The protocol tests use temporary certificates and loopback sockets. Only the UI test needs the firmware assets.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe mmi.py --car 53600 --test
```

UI tests require local assets. Use `53600` for Q7 4M or `58100` for A6 C8. Logs, screenshots, certificates and preferences stay under the ignored `.local` directory.
