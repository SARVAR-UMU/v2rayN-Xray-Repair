# v2rayN-Xray-Repair

A small, safe Windows diagnostic toolkit for **v2rayN** and **Xray-core**.

Version 0.3.0 focuses on read-only connection diagnostics. It does not modify profiles, subscriptions, routing rules, certificates, or system proxy settings.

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
- [ ] GUI
- [x] Synthetic unit tests for connection diagnosis
- [ ] Automated Windows CI

## Disclaimer

This project is independent and is not affiliated with the v2rayN or Xray projects. Use it at your own risk.
