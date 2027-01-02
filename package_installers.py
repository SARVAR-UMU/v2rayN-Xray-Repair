"""Build and check review-only installers from an existing native bundle.

No installation into the host, system changes or release publication. The
AppImage build tools and their runtime must be supplied, not fetched here.
"""

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from diagnose import VERSION

PACKAGE = "xray-diagnostics"
APP_ID = "org.sarvar-umu.XrayDiagnostics"
ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
TOOL_HASH = "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
RUNTIME_HASH = "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"
DESKTOP = """[Desktop Entry]
Type=Application
Name=Xray Connection Diagnostics
Comment=Read-only network diagnostics
Exec=xray-diagnostics
Icon=org.sarvar-umu.XrayDiagnostics
Terminal=false
Categories=Network;
"""
APP_RUN = '''#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ "${1:-}" = "--cli" ]; then
    shift
    if [ "$#" -eq 0 ]; then set -- --local-only; fi
    exec "$ROOT/usr/lib/xray-diagnostics/XrayDiagnosticsCLI/XrayDiagnosticsCLI" "$@"
fi
exec "$ROOT/usr/lib/xray-diagnostics/XrayDiagnostics/XrayDiagnostics" "$@"
'''


def run(*args, env=None):
    subprocess.run([str(x) for x in args], check=True, timeout=600, env=env)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def update_checksums(directory):
    directory = Path(directory)
    outputs = [p for p in directory.iterdir() if p.is_file() and
               (p.name.endswith((".tar.gz", ".deb", ".AppImage", ".dmg", ".zip")))]
    (directory / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(p)}  {p.name}\n" for p in sorted(outputs)), encoding="utf-8")


def write(path, content, executable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755 if executable else 0o644)


def copy_bundle(stage, destination):
    for name in ("XrayDiagnostics", "XrayDiagnosticsCLI"):
        shutil.copytree(stage / name, destination / name, symlinks=True)


def copy_docs(stage, to):
    to.mkdir(parents=True, exist_ok=True)
    for name in ("LICENSE", "README.md", "README.ru.md", "RELEASE_NOTES.md", "Python-LICENSE.txt", "THIRD_PARTY_NOTICES.txt"):
        if (stage / name).is_file():
            shutil.copy2(stage / name, to / name)
    if (stage / "third-party-licenses").is_dir():
        shutil.copytree(stage / "third-party-licenses", to / "third-party-licenses", symlinks=True)
    if (stage / "docs").is_dir():
        shutil.copytree(stage / "docs", to / "docs", symlinks=True)


def deb_version(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-zA-Z0-9.]+)?", version):
        raise ValueError("Invalid version")
    return version.replace("-", "~", 1)


def icon(path):
    # Reuse the project's existing icon, not an operating-system logo.
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(ROOT / "XrayDiagnostics.ico") as source:
        source.convert("RGBA").save(path, "PNG")


def deb_layout(stage, dest, version, arch):
    control = (f"Package: {PACKAGE}\nVersion: {deb_version(version)}\nArchitecture: {arch}\n"
               "Maintainer: SARVAR-UMU\nSection: utils\nPriority: optional\n"
               "Depends: libc6 (>= 2.35), libx11-6, libxext6, libxrender1, libxss1, libxft2, libfontconfig1, libxcb1, zlib1g\n"
               "Description: Xray Connection Diagnostics (experimental review build)\n"
               " Read-only connection diagnostics; no VPN, services or system settings are modified.\n")
    write(dest / "DEBIAN/control", control)
    copy_bundle(stage, dest / "usr/lib" / PACKAGE)
    for command, binary in ((PACKAGE, "XrayDiagnostics"), (PACKAGE + "-cli", "XrayDiagnosticsCLI")):
        default = 'if [ "$#" -eq 0 ]; then set -- --local-only; fi\n' if command.endswith("-cli") else ""
        write(dest / "usr/bin" / command,
              '#!/bin/sh\nset -eu\nROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)\n' + default +
              f'exec "$ROOT/lib/{PACKAGE}/{binary}/{binary}" "$@"\n', True)
    write(dest / "usr/share/applications" / (APP_ID + ".desktop"), DESKTOP)
    icon(dest / "usr/share/icons/hicolor/256x256/apps" / (APP_ID + ".png"))
    docs = dest / "usr/share/doc" / PACKAGE
    copy_docs(stage, docs)
    shutil.copy2(stage / "LICENSE", docs / "copyright")


def build_deb(stage, target, version, smoke, tray_test=False):
    with tempfile.TemporaryDirectory(prefix="xray-deb-") as temp:
        base = Path(temp)
        dest = base / "package"
        deb_layout(stage, dest, version, "amd64")
        run("desktop-file-validate", dest / "usr/share/applications" / (APP_ID + ".desktop"))
        run("dpkg-deb", "--root-owner-group", "--build", dest, target)
        run("dpkg-deb", "--info", target)
        if smoke:
            extracted = base / "extracted"
            run("dpkg-deb", "--extract", target, extracted)
            run(extracted / "usr/bin" / PACKAGE, "--smoke-test")
            run(extracted / "usr/bin" / (PACKAGE + "-cli"), "--demo", "--json")
            if tray_test:
                run(extracted / "usr/bin" / PACKAGE, "--tray-test")


def appdir_layout(stage, appdir):
    copy_bundle(stage, appdir / "usr/lib" / PACKAGE)
    copy_docs(stage, appdir / "usr/share/doc" / PACKAGE)
    write(appdir / "AppRun", APP_RUN, True)
    # Desktop integration uses the AppImage launch entry; root metadata is required.
    write(appdir / (APP_ID + ".desktop"), DESKTOP.replace("Exec=xray-diagnostics", "Exec=AppRun"))
    icon(appdir / (APP_ID + ".png"))


def build_appimage(stage, target, tool, runtime, smoke, tray_test=False):
    tool, runtime = Path(tool).resolve(), Path(runtime).resolve()
    if sha256(tool) != TOOL_HASH or sha256(runtime) != RUNTIME_HASH:
        raise ValueError("AppImage build tool or runtime failed SHA-256 verification")
    with tempfile.TemporaryDirectory(prefix="xray-appimage-") as temp:
        appdir = Path(temp) / "XrayDiagnostics.AppDir"
        appdir_layout(stage, appdir)
        run("desktop-file-validate", appdir / (APP_ID + ".desktop"))
        env = {**os.environ, "ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1"}
        run(tool, "--runtime-file", runtime, appdir, target, env=env)
        target.chmod(0o755)
        if smoke:
            run(target, "--appimage-extract-and-run", "--smoke-test")
            run(target, "--appimage-extract-and-run", "--cli", "--demo", "--json")
            if tray_test:
                run(target, "--appimage-extract-and-run", "--tray-test")


def build_dmg(stage, target, smoke, tray_test=False):
    with tempfile.TemporaryDirectory(prefix="xray-dmg-") as temp:
        base = Path(temp)
        source = base / "contents"
        source.mkdir()
        for name in ("XrayDiagnostics.app", "XrayDiagnosticsCLI"):
            run("/usr/bin/ditto", stage / name, source / name)
        copy_docs(stage, source / "Documentation")
        (source / "Applications").symlink_to("/Applications", target_is_directory=True)
        run("/usr/bin/hdiutil", "create", "-srcfolder", source, "-volname", "Xray Diagnostics Review", "-format", "UDZO", "-ov", target)
        run("/usr/bin/hdiutil", "verify", target)
        if smoke:
            mount = base / "mounted"
            mount.mkdir()
            run("/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, target)
            try:
                assert (mount / "Applications").is_symlink()
                # Test a copy just as a user would copy the app off the read-only volume.
                copied = base / "copied"
                copied.mkdir()
                run("/usr/bin/ditto", mount / "XrayDiagnostics.app", copied / "XrayDiagnostics.app")
                run("/usr/bin/ditto", mount / "XrayDiagnosticsCLI", copied / "XrayDiagnosticsCLI")
                run(copied / "XrayDiagnostics.app/Contents/MacOS/XrayDiagnostics", "--smoke-test")
                run(copied / "XrayDiagnosticsCLI/XrayDiagnosticsCLI", "--demo", "--json")
                if tray_test:
                    run(copied / "XrayDiagnostics.app/Contents/MacOS/XrayDiagnostics", "--tray-test")
            finally:
                run("/usr/bin/hdiutil", "detach", mount)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--appimagetool", type=Path)
    parser.add_argument("--appimage-runtime", type=Path)
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--tray-test", action="store_true", help="also require a working tray during smoke testing")
    args = parser.parse_args()
    machine = platform.machine().lower()
    if machine not in {"x86_64", "amd64", "arm64", "aarch64"}:
        parser.error("Unsupported architecture")
    arch = "arm64" if machine in {"arm64", "aarch64"} else "x64"
    if sys.platform.startswith("linux") and arch == "x64":
        label = f"XrayDiagnostics-v{VERSION}-linux-x64"
        stage = DIST / label
        if not (stage / "XrayDiagnostics").is_dir():
            parser.error("Run build_posix.py first")
        build_deb(stage, DIST / (label + ".deb"), VERSION, args.smoke_test, args.tray_test)
        if (args.appimagetool is None) != (args.appimage_runtime is None):
            parser.error("Both AppImage tool and runtime are required")
        if args.appimagetool:
            build_appimage(stage, DIST / (label + ".AppImage"), args.appimagetool, args.appimage_runtime, args.smoke_test, args.tray_test)
    elif sys.platform == "darwin":
        label = f"XrayDiagnostics-v{VERSION}-macos-{arch}"
        stage = DIST / label
        if not (stage / "XrayDiagnostics.app").is_dir():
            parser.error("Run build_posix.py first")
        build_dmg(stage, DIST / (label + ".dmg"), args.smoke_test, args.tray_test)
    else:
        parser.error("Installer review builds are supported on Linux x64 and macOS")
    update_checksums(DIST)


if __name__ == "__main__":
    main()
