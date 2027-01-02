# macOS Developer ID signing and notarization / Подпись и нотарификация

**Prepared workflow only.** Ordinary GitHub review builds are not Developer
ID-signed or notarized. The new signing path requires a real Mac and a valid
Developer ID Application identity in your own Keychain. No release is published
by these scripts.

**Подготовленная процедура, не выполненная нотарификация.** Необходим
реальный Mac, действующий сертификат Developer ID Application (участие
в Apple Developer Program) и настроенный локальный профиль notarytool в
Связке ключей. GitHub CI не использует ключи и не отправляет сборки в Apple.

Official references:
- [PyInstaller macOS signing](https://pyinstaller.org/en/stable/feature-notes.html#macos-binary-code-signing)
- [Apple: Packaging Mac software for distribution](https://developer.apple.com/documentation/xcode/packaging-mac-software-for-distribution)
- [Apple: Customizing the notarization workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow)

## Local preflight / Проверка готовности

On a Mac with Xcode command line tools, install the build dependencies specified
in the README, including PyObjC Cocoa and UserNotifications. In the Mac's
Keychain, install your own valid Developer ID Application certificate with its
private key through the official Apple process. Then inspect valid identities:

```sh
security find-identity -v -p codesigning
```

Create a notarytool profile **locally**, using Apple's interactive setup:

```sh
xcrun notarytool store-credentials "xray-notary"
```

Use the official Apple instructions for the appropriate account/team and
credentials. Never paste passwords, private keys, recovery codes, API keys,
certificates with private keys or notary credentials into chat or GitHub.
No secrets are required by the ordinary PR workflow.

Preflight checks the tools and the valid Developer ID identity, without building
or uploading anything. Replace the placeholder with your own Developer ID
Application certificate name or SHA-1 fingerprint as shown by `security`:

```sh
python3 macos_signing.py --identity "YOUR_DEVELOPER_ID_APPLICATION_IDENTITY"
```

## Build, sign and verify / Сборка, подпись, проверка

Use a fresh authorized checkout for each architecture on its target Mac.
Existing review build directories are not overwritten. PyInstaller signs the
GUI and the separate CLI using the explicitly selected identity and hardened
runtime. The script verifies the resulting signatures and team before proceeding:

```sh
python3 build_posix.py --smoke-test --tray-test --codesign-identity "YOUR_DEVELOPER_ID_APPLICATION_IDENTITY"
```

The intermediate archive remains a review package, not the distribution
artifact. Do not distribute it as notarized. Signed GUI and CLI signatures and
runtime must be tested on a real Mac.

## Submit DMG to Apple / Явная отправка DMG в Apple

Run this **only when you intend to submit the signed installer to Apple's
notary service**. No release is created on GitHub:

```sh
python3 macos_signing.py --identity "YOUR_DEVELOPER_ID_APPLICATION_IDENTITY" --notary-profile "xray-notary" --submit
```

The script verifies the signed inner app and CLI, creates and smoke-tests a DMG,
signs the outer DMG with a secure timestamp, submits that **DMG only**, requires
an Accepted response, checks the notary log for issues, staples and validates the
ticket, re-verifies signature/image integrity and checks Gatekeeper assessment.
The candidate and final SHA-256 checksum are written to a fresh local
`distribution/` subdirectory only after all checks pass. The directory is ignored
by Git. If Apple rejects the submission, inspect its log by submission ID locally;
do not retry blindly or weaken code signing, Gatekeeper or hardened runtime.

Сценарий не создаёт GitHub Release и не отправляет исходники, настройки VPN
или отчёты. В Apple отправляется только подписанный DMG с приложением, CLI и
документацией. Наличие скрипта не означает успешной подписи или нотарификации.
Необходимы проверка сертификата/идентификатора команды, реальные проверки на Mac,
аудит лицензий и отдельное разрешение владельца на публикацию.
