# Security Policy

## Strict secret-handling rule

Never publish or commit any of the following:

- VPN subscription URLs, subscription contents, or provider account links
- UUIDs, passwords, private keys, tokens, cookies, QR codes, or authentication headers
- Real server addresses or provider-specific connection details unless the provider explicitly authorizes publication
- Raw v2rayN/Xray profiles, exported configurations, or unredacted diagnostic logs

## Safe reporting

The current diagnostic utility does not read profile contents. Before sharing any report, review it for personal information and network identifiers.

If you suspect a secret was committed:
1. Do not repeat it in an issue or discussion.
2. Revoke or rotate it with the provider immediately.
3. Contact the repository maintainer privately.
4. Remove it from the repository and history where appropriate; deleting a file in a later commit does not invalidate an exposed credential.

## Contribution requirements

All future parsers and diagnostics must:
- redact sensitive values by default;
- avoid uploading diagnostics automatically;
- require explicit user consent before exporting a report;
- include tests proving that sample secrets are redacted.

This project is independent and is not affiliated with any VPN provider.
