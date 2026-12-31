# v2rayN-Xray-Repair

A small, safe Windows diagnostic toolkit for **v2rayN** and **Xray-core**.

The first version focuses on read-only diagnostics. It does not modify profiles, subscriptions, routing rules, certificates, or system proxy settings.

## Features

- Detects common v2rayN installation locations.
- Checks whether common local proxy ports are listening.
- Checks whether the Xray process is running.
- Tests basic DNS and HTTPS connectivity to selected public endpoints.
- Writes a diagnostic report with sensitive values deliberately excluded.

## Requirements

- Windows 10/11
- Python 3.10 or newer
- No third-party Python packages

## Run

Open PowerShell in this directory:

```powershell
py .\diagnose.py
```

Optional report path:

```powershell
py .\diagnose.py --output .\diagnostic-report.txt
```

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
- [ ] Optional user-selected log parser with secret redaction
- [ ] GUI
- [ ] Automated tests on Windows

## Disclaimer

This project is independent and is not affiliated with the v2rayN or Xray projects. Use it at your own risk.
