# v2rayN-Xray-Repair

A small, safe Windows diagnostic toolkit for **v2rayN** and **Xray-core**.

Version 0.6.1 focuses on read-only connection diagnostics. It does not modify profiles, subscriptions, routing rules, certificates, or system proxy settings.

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

- Windows 10/11
- Python 3.10 or newer
- No third-party Python packages

## Run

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

## Windows desktop application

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
- [ ] Automated Windows CI

## License

This project is distributed under the [SARVAR-UMU Personal and Educational Use License, Version 1.0](LICENSE).

The Software is intended for personal, non-commercial use and individual study. Organizational or commercial use, sale, or provision as a hosted service requires the Licensor's prior written permission, as set out in the License. Redistribution and modification are subject to the License's terms.

Commercial use or sale by companies is prohibited without prior written permission from SARVAR-UMU. For commercial licensing, please contact: tuck2794@proton.me.

Copyright (c) 2026 SARVAR-UMU (also known as Cubernet123131). All rights reserved.

Bundled third-party components are subject to their own licenses.

## Disclaimer

This project is independent and is not affiliated with the v2rayN or Xray projects. Use it at your own risk.
