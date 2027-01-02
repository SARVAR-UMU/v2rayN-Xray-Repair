"""Local Developer ID signing checks and explicit DMG notarization.

No credentials are read from files or environment variables. Apple identity and
notary credentials must already be in the local Mac's Keychain. No GitHub
secrets, publishing or upload happens from ordinary review builds.
"""
import argparse
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from diagnose import VERSION
from package_installers import build_dmg, sha256

ROOT = Path(__file__).resolve().parent
IDENTITY_PATTERN = re.compile(r'^\s*\d+\)\s+([A-Fa-f0-9]{40})\s+"(Developer ID Application: [^"]+)"\s*$')
TEAM_PATTERN = re.compile(r"\(([A-Z0-9]{10})\)$")
MACHO_MAGIC = {b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf",
               b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca",
               b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca"}


def capture(*args, timeout=60):
    return subprocess.run([str(x) for x in args], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, timeout=timeout)


def resolve_identity(value, listing=None):
    """Match a unique valid Developer ID Application identity, not ad hoc."""
    if listing is None:
        listing = capture("/usr/bin/security", "find-identity", "-v", "-p", "codesigning").stdout
    matches = []
    for line in listing.splitlines():
        match = IDENTITY_PATTERN.match(line)
        if not match:
            continue
        fingerprint, name = match.groups()
        team = TEAM_PATTERN.search(name)
        if team and (value == name or value.upper() == fingerprint.upper()):
            matches.append((fingerprint.upper(), team.group(1)))
    if len(matches) != 1:
        raise ValueError("A unique valid Developer ID Application identity in your Keychain is required")
    return matches[0]


def verify_metadata(metadata, team, hardened=True):
    if not any(line.startswith("Authority=Developer ID Application: ") for line in metadata.splitlines()):
        raise ValueError("Developer ID Application signature missing")
    if f"TeamIdentifier={team}" not in metadata.splitlines():
        raise ValueError("Unexpected signature team")
    if hardened and not re.search(r"^CodeDirectory .*flags=.*\bruntime\b", metadata, re.MULTILINE):
        raise ValueError("Hardened runtime missing")


def verify_code(path, team, bundle=False, hardened=True):
    flags = ["--deep"] if bundle else []
    capture("/usr/bin/codesign", "--verify", "--strict", *flags, str(path))
    result = capture("/usr/bin/codesign", "--display", "--verbose=4", str(path))
    verify_metadata(result.stdout + "\n" + result.stderr, team, hardened)


def verify_cli_tree(folder, team):
    """Every Mach-O file in the separate CLI directory must have valid signing."""
    main_checked = False
    for path in folder.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as file:
            if file.read(4) not in MACHO_MAGIC:
                continue
        # Hardened runtime is required on executables; linked libraries need
        # valid Developer ID signatures, not necessarily a runtime flag.
        executable = path == folder / "XrayDiagnosticsCLI"
        verify_code(path, team, hardened=executable)
        main_checked |= executable
    if not main_checked:
        raise ValueError("Native signed CLI executable missing")


def verify_stage(stage, team):
    app = stage / "XrayDiagnostics.app"
    cli = stage / "XrayDiagnosticsCLI"
    if not app.is_dir() or not cli.is_dir():
        raise ValueError("Build a signed native bundle first")
    verify_code(app, team, bundle=True)
    verify_cli_tree(cli, team)


def parse_notary_result(raw):
    result = json.loads(raw)
    submission = result.get("id")
    if not isinstance(submission, str) or not re.fullmatch(r"[a-fA-F0-9-]{36}", submission):
        raise ValueError("Invalid notarization submission ID")
    if result.get("status") != "Accepted":
        raise RuntimeError(f"Apple did not accept submission {submission}; inspect it using notarytool log")
    return submission


def preflight():
    if sys.platform != "darwin" or platform.machine().lower() not in ("x86_64", "arm64", "aarch64"):
        raise ValueError("Run on a supported Mac with Xcode command line tools")
    capture("/usr/bin/xcrun", "--find", "notarytool")
    capture("/usr/bin/xcrun", "--find", "stapler")


def notarize_dmg(stage, identity, team, profile, output):
    """Only invoked after explicit --submit, not during CI or normal builds."""
    verify_stage(stage, team)
    output = Path(output)
    if output.exists():
        raise FileExistsError("Output directory already exists; choose a fresh distribution directory")
    with tempfile.TemporaryDirectory(prefix="xray-notary-") as temp:
        dmg = Path(temp) / (stage.name + "-notarized.dmg")
        # This copies the signed app and CLI using ditto and tests them from the image.
        build_dmg(stage, dmg, smoke=True, tray_test=True)
        capture("/usr/bin/codesign", "--sign", identity, "--timestamp", "--identifier",
                "org.sarvar-umu.XrayDiagnostics.diskimage", dmg)
        verify_code(dmg, team, hardened=False)
        # Submit only the signed outer DMG; no logs or user configuration included.
        result = capture("/usr/bin/xcrun", "notarytool", "submit", dmg, "--keychain-profile", profile,
                         "--wait", "--output-format", "json", timeout=3600)
        submission = parse_notary_result(result.stdout)
        print("Apple notarization accepted:", submission)
        log = capture("/usr/bin/xcrun", "notarytool", "log", submission, "--keychain-profile", profile)
        if json.loads(log.stdout).get("issues"):
            raise RuntimeError(f"Notary log reports issues for {submission}; review before distribution")
        capture("/usr/bin/xcrun", "stapler", "staple", dmg, timeout=300)
        capture("/usr/bin/xcrun", "stapler", "validate", dmg, timeout=300)
        verify_code(dmg, team, hardened=False)
        capture("/usr/bin/hdiutil", "verify", dmg, timeout=300)
        capture("/usr/sbin/spctl", "--assess", "--type", "open", "--context", "context:primary-signature", dmg)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.mkdir()
        target = output / dmg.name
        shutil.copy2(dmg, target)
        (output / "SHA256SUMS.txt").write_text(f"{sha256(target)}  {target.name}\n", encoding="utf-8")
        print("Local notarized candidate:", target.name)
        return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", required=True, help="Developer ID Application name or SHA-1 fingerprint in Keychain")
    parser.add_argument("--notary-profile", help="existing local Keychain notarytool profile (not a password)")
    parser.add_argument("--submit", action="store_true", help="explicitly submit the signed DMG to Apple")
    args = parser.parse_args()
    try:
        preflight()
        identity, team = resolve_identity(args.identity)
        if not args.submit:
            print("Local signing identity and tools available; no build or upload performed.")
            return 0
        if not args.notary_profile:
            parser.error("--submit requires --notary-profile")
        arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
        stage = ROOT / "dist" / f"XrayDiagnostics-v{VERSION}-macos-{arch}"
        notarize_dmg(stage, identity, team, args.notary_profile, ROOT / "distribution" / stage.name)
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        # Never print subprocess environment, credentials, full notarization logs or command lines.
        print("Signing/notarization stopped:", type(error).__name__, file=sys.stderr)
        if type(error) in (ValueError, RuntimeError, FileExistsError):
            print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
