# v2rayN-Xray-Repair

A small, read-only cross-platform diagnostic toolkit for **v2rayN** and **Xray-core**.

Version 0.7.0-alpha.4 (experimental development branch) focuses on read-only connection diagnostics. It does not modify profiles, subscriptions, routing rules, certificates, or system proxy settings.

[Русский README](README.ru.md) | English

## Features

- Detects common v2rayN installation locations without printing personal paths.
- Checks whether common local proxy ports are listening.
- Checks whether the Xray process is running.
- Tests DNS and HTTPS connectivity to selected public endpoints, classifies failures, and reports elapsed response time.
- Optional repeated checks, explicit comparison without Python proxy settings, and JSON output.
- Writes a diagnostic report with sensitive values deliberately excluded.
- Optional offline stability analysis of recorded latency, Observatory and SOCKS errors.

## Requirements

- Stable release v0.6.1: Windows 10/11 x64.
- Experimental source v0.7.0-alpha.4: Windows 10/11, Linux, macOS (Intel and Apple Silicon targets). Native compatibility must be confirmed by CI and testing before a stable release.
- Python 3.10+; Tkinter/Tcl/Tk for the GUI (on Debian/Ubuntu install `python3-tk` if absent). The CLI and base GUI require no third-party runtime Python packages. The optional macOS tray uses PyObjC Cocoa; the Linux StatusNotifierItem backend uses dbus-next (included in their respective native review builds).
- Windows native tray and notifications are preserved. Linux offers optional StatusNotifierItem (Wayland-compatible and X11) and XEmbed (X11 only) click-to-restore trays; macOS offers a native menu-bar icon. Experimental opt-in native Linux/macOS notifications are available; the tray is not required for them.

## Run on Linux and macOS (experimental)

Open a terminal in the source directory. Use an installed Python 3.10+ with Tkinter for the GUI; the CLI does not need Tk.

```sh
python3 app.py
sh diagnostics.sh --local-only
sh diagnostics.sh --demo --json
python3 -m unittest discover -s tests -v
python3 app.py --smoke-test
```

`sh run.sh` opens the desktop application. `diagnostics.sh` also runs under Bash or Dash and defaults to local-only when no argument is supplied. `python3 diagnose.py` performs public DNS/HTTPS checks explicitly, just as on Windows. No VPN settings are changed. Mac and Linux listeners are inspected without opening connections; unavailable snapshots are reported as unknown. Only common loopback and wildcard ports are reported, not addresses or process IDs.

Linux history and preferences use `$XDG_STATE_HOME` (absolute path) or `~/.local/state`; macOS uses `~/Library/Application Support`. Each app uses the `v2rayN-Xray-Repair` subdirectory. The optional autostart setting writes only an app-specific XDG Desktop Entry or macOS LaunchAgent, never modifies VPN autostart, and applies on next graphical login. Existing different entries are not replaced. Monitoring on login requires separate consent. Support for login behavior depends on the desktop/session.

### Native review builds

Development CI tests Windows x64, Linux x64, macOS Intel x64 and Apple Silicon ARM64 separately. Review builds are not official releases.

| Target | Review packages | Launch / installation |
|---|---|---|
| Windows x64 | ZIP | Extract all files and launch XrayDiagnostics.exe |
| Linux x64 | TAR.GZ, DEB, AppImage | Extract the archive, install DEB using the graphical package manager or `sudo apt install ./<file>.deb`, or make the AppImage executable and launch it |
| macOS Intel / Apple Silicon | TAR.GZ, DMG | Mount the appropriate DMG and copy XrayDiagnostics.app to Applications before launching; CLI directory is separate |

For Linux DEB, commands after installation are `xray-diagnostics` and `xray-diagnostics-cli`; the CLI defaults to local-only without arguments. AppImage supports `--cli --local-only`, `--cli --demo`, and other explicit CLI arguments. AppImage needs a stable path to enable autostart. The supported Linux build baseline is Ubuntu 22.04 x64 (glibc 2.35+); older distributions are not guaranteed. Linux prefers an existing StatusNotifierItem host (KDE-compatible D-Bus tray, including Wayland sessions), falling back to an existing XEmbed manager on X11. The source GUI can optionally install `dbus-next==0.2.3`; native Linux review bundles include it. Click the icon to restore the window; monitoring and quit remain in the main window. The tray requires a compatible active desktop panel; desktops without one keep the window accessible. No desktop extensions or services are installed or started. Tk GUI may still require XWayland in Wayland sessions. On macOS, the menu-bar icon can open the window, start/stop monitoring and quit. On POSIX, the window is restored if the tray helper exits. Existing Windows tray and notifications remain unchanged. Linux/macOS alerts are opt-in via Notifications; Test notification sends a local synthetic alert without a network check. Linux uses the existing local D-Bus notification service and never starts it. macOS uses UserNotifications in the .app; permission is requested only on explicit enable/test, and denial or unavailable services are harmless. Actual banner delivery depends on the desktop and OS settings. No raw diagnostics, endpoints or profiles are sent.

Build from a fresh checkout on the target OS: install PyInstaller and Pillow as build dependencies; on Linux additionally install `dbus-next==0.2.3` and on macOS `pyobjc-framework-Cocoa==12.1` and `pyobjc-framework-UserNotifications==12.1`. Run `python3 build_posix.py --smoke-test` then `python3 package_installers.py --smoke-test`. To additionally build AppImage on Linux, supply the verified appimagetool 1.9.1 and type2 runtime 20251108 via `--appimagetool` and `--appimage-runtime`; the script validates both SHA-256 digests. Installer verification extracts DEB, executes AppImage in extraction mode, and verifies/mounts/copies DMG, never installs the test package on the runner. CI also runs `--tray-test` with a graphical X11/macOS tray manager and tests Linux StatusNotifierItem with a simulated watcher on an isolated local D-Bus session, both from source and the actual native bundle. CI also tests Linux notifications with a simulated notification service on a private D-Bus session and probes the bundled macOS UserNotifications framework without requesting permission or sending an alert. These are not real-device delivery tests. The review archive includes available third-party license notices; audit all bundled runtime licenses before formal publication.

All packaged files must remain together when extracted. Review packages are not Developer ID signed/notarized on macOS; Gatekeeper may restrict them. Do not disable system security. A Mac app opened from a mounted DMG or translocated location cannot enable autostart; copy it to a permanent location first. Check SHA256SUMS.txt before testing. See [manual device validation](docs/DEVICE_TESTING.md) and [optional Developer ID signing and notarization](docs/MACOS_DISTRIBUTION.md); those stages require actual devices and a valid Apple identity. Ordinary CI never submits anything to Apple.

## Run on Windows

Open PowerShell in this directory:

```powershell
py .\diagnose.py
```

Run an offline synthetic demo or inspect local processes and listening ports only:

```powershell
py .\diagnose.py --demo
py .\diagnose.py --local-only
py .\diagnose.py --attempts 3 --json
```

The standard run performs DNS and public HTTPS checks using system/environment proxy settings, which can bypass the proxy. Use `--compare-direct` only if you explicitly want an additional comparison with Python proxy settings disabled; that test can expose your connection's source IP to the public endpoints. A VPN or TUN adapter may still route the traffic. Timeouts apply to individual network operations, not the entire run. Reported milliseconds measure elapsed time to HTTP response headers, not ping.

For local log analysis without remote checks: `py .\diagnose.py --log PATH`. The user must select the file; only aggregate counts are reported. No real logs are included in the repository.

Optional report path (must not already exist):

```powershell
py .\diagnose.py --output .\diagnostic-report.txt
```

## Offline stability analysis

```powershell
py .\stability.py --demo
py .\stability.py --demo --json
py -m unittest discover -s tests -v
```

The demo and automated tests use only synthetic records. The module makes no network requests, does not discover logs automatically, and never modifies VPN or system settings. An explicitly selected local log can be analyzed with `--log PATH`; only aggregate counts and statistics are displayed. Accepted requests do not establish connection success.

See the [stability guide (Russian)](docs/stability.md) for limits and interpretation.

## Desktop application (Windows-specific facilities)

Select **Русский / English** in the top-right corner. Language changes take effect immediately and the preference is saved locally. JSON report keys and command-line output remain in English.

```powershell
py .\app.py
```

The interface includes a rolling chart and up to 60 locally persisted measurement summaries. It presents local processes and listening ports, DNS and HTTPS
results, and optional aggregate log statistics. Monitoring is explicitly
started and stopped in the window. It runs three HTTPS checks per endpoint
at each cycle, waiting for the selected interval after the preceding cycle.
No server switching or VPN changes are performed. The tray button hides the window; clicking the tray icon restores it, and its right-click menu can start/stop monitoring or exit. Alerts report HTTPS failure and recovery transitions. A Windows session mutex prevents multiple copies of version 0.6.0 and compatible future versions.

Enable or disable **Автозапуск Windows** in the window. The application adds
only its own current-user startup entry and opens the window on sign-in.
Network checks do not run at sign-in by default. Enable the separate monitor-on-login option explicitly if desired. Keep the application folder
at a stable location; disable autostart before moving it.

```powershell
py .\app.py --smoke-test
py .\app.py --disable-autostart
```

On Windows, native read-only APIs inspect processes and IPv4 TCP listeners
without opening sockets to the local proxy. Only predefined process names and
port states are reported.

Local language, preferences and aggregate history are saved under the current user's LocalAppData
in `v2rayN-Xray-Repair/diagnostics-state.json`. The file contains no raw logs,
addresses, identifiers, configuration, or credentials. Reports are exported only on request.
No telemetry is sent.

## Portable Windows executable

Build offline on Windows using the standard CPython installation, Pillow for
icon generation, and the Windows .NET Framework C# compiler:

```powershell
py .\build_portable.py
```

Open `dist\XrayDiagnostics\XrayDiagnostics.exe`. The adjacent `app` and
`runtime` folders are required. The portable distribution includes CPython,
Tcl/Tk and its license; users do not need a separate Python installation.
The Windows .NET Framework is required for the launcher. No user site-packages
or VPN configuration is bundled. The executable is unsigned.

Disable the previous version's autostart before enabling it in the new
application; an existing entry for another installation is not overwritten.
When using the portable build, the startup entry points to its named launcher.

## Privacy and safety

- Do not upload subscription URLs, UUIDs, passwords, private keys, QR codes, or full configuration files.
- This tool does not read or export v2rayN profile contents.
- Network tests contact public HTTPS endpoints and may be blocked by a firewall, proxy, DNS filter, or network policy.
- A failed endpoint test does not by itself prove that Xray is broken.
- Review the report before sharing it publicly.

## Roadmap

- [x] Read-only Windows diagnostics
- [x] Port and process checks
- [x] Basic DNS/HTTPS checks
- [x] Optional offline log analyzer with aggregate-only output
- [x] Synthetic unit tests for stability analysis
- [x] Windows desktop GUI with optional user-level autostart
- [x] Synthetic unit tests for connection diagnosis
- [x] Experimental Linux/macOS source adapters and terminal launchers
- [ ] Native CI validation and packaging on all target architectures
- [x] Experimental Linux X11 and macOS menu-bar tray implementation
- [x] Experimental Wayland-compatible StatusNotifierItem tray backend
- [x] Experimental opt-in POSIX notification adapters
- [x] Local Developer ID/notarytool preparation script (not executed with a real certificate)
- [ ] Real Wayland/macOS desktop notification delivery validation
- [x] Experimental AppImage, DEB and DMG packaging scripts
- [ ] User-device validation, distribution signing and notarization

## License

This project is distributed under the [SARVAR-UMU Personal and Educational Use License, Version 1.0](LICENSE).

The Software is intended for personal, non-commercial use and individual study. Organizational or commercial use, sale, or provision as a hosted service requires the Licensor's prior written permission, as set out in the License. Redistribution and modification are subject to the License's terms.

Commercial use or sale by companies is prohibited without prior written permission from SARVAR-UMU. For commercial licensing, please contact: tuck2794@proton.me.

Copyright (c) 2026 SARVAR-UMU (also known as Cubernet123131). All rights reserved.

Bundled third-party components are subject to their own licenses.

## Disclaimer

This project is independent and is not affiliated with the v2rayN or Xray projects. Use it at your own risk.
