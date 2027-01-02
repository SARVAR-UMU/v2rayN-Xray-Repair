"""Build experimental native Linux/macOS bundles on the target OS.

Requires PyInstaller as a build-only dependency. No configuration or logs are
copied. Review-only tarballs are not signed, notarized or official releases.
"""

import argparse
import hashlib
import importlib.metadata as metadata
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from diagnose import VERSION

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True, timeout=600)


def build(name, entry, gui=False, identity=None):
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
            "--name", name, "--distpath", str(DIST), "--workpath", str(ROOT / "build"),
            "--specpath", str(ROOT / "build")]
    if gui and sys.platform == "darwin":
        args += ["--windowed", "--osx-bundle-identifier", "org.sarvar-umu.XrayDiagnostics",
                 "--hidden-import", "AppKit", "--hidden-import", "Foundation", "--hidden-import", "UserNotifications"]
    if identity:
        args += ["--codesign-identity", identity]
    args.append(str(ROOT / entry))
    run(*args)


def copy_licenses(stage):
    """Keep the available upstream license/notice files separate from our license."""
    names = ("PyInstaller", "pyobjc-core", "pyobjc-framework-Cocoa", "pyobjc-framework-UserNotifications", "dbus-next")
    for name in names:
        try:
            distribution = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        for entry in distribution.files or ():
            if not any(part.endswith(".dist-info") or part.endswith(".egg-info") for part in entry.parts):
                continue
            if not (entry.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")) or "licenses" in entry.parts):
                continue
            path = distribution.locate_file(entry)
            if path.is_file():
                dest = stage / "third-party-licenses" / name / entry.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dest)
    (stage / "THIRD_PARTY_NOTICES.txt").write_text(
        "The project's license does not apply to third-party components.\n"
        "Python and Tcl/Tk: upstream license terms; PyInstaller: bootloader exception and upstream terms.\n"
        "macOS status item and notifications: PyObjC core, Cocoa and UserNotifications (MIT); see third-party-licenses.\n"
        "Linux StatusNotifierItem: dbus-next (MIT); see third-party-licenses.\n"
        "AppImage runtime: upstream terms at https://github.com/AppImage/type2-runtime.\n"
        "Review builds only; audit bundled runtime and dependency notices before an official release.\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke-test", action="store_true", help="run packaged synthetic GUI and CLI checks (needs a graphical session)")
    parser.add_argument("--tray-test", action="store_true", help="require a working native tray during smoke test")
    parser.add_argument("--codesign-identity", help="local Developer ID Application identity (macOS, optional; requires --smoke-test)")
    args = parser.parse_args()
    identity = team = None
    if args.codesign_identity:
        if sys.platform != "darwin" or not args.smoke_test:
            parser.error("--codesign-identity requires macOS and --smoke-test")
        from macos_signing import resolve_identity
        identity, team = resolve_identity(args.codesign_identity)
    if not (sys.platform.startswith("linux") or sys.platform == "darwin"):
        parser.error("Build Linux/macOS artifacts on their respective operating systems")
    if DIST.exists():
        parser.error("dist already exists; use a fresh checkout/build directory")
    if platform.machine().lower() not in {"x86_64", "amd64", "arm64", "aarch64"}:
        parser.error("Unsupported architecture")
    arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    os_label = "macos" if sys.platform == "darwin" else "linux"
    bundle_name = f"XrayDiagnostics-v{VERSION}-{os_label}-{arch}"
    build("XrayDiagnostics", "app.py", gui=True, identity=identity)
    build("XrayDiagnosticsCLI", "diagnose.py", identity=identity)
    gui = DIST / ("XrayDiagnostics.app" if sys.platform == "darwin" else "XrayDiagnostics")
    cli = DIST / "XrayDiagnosticsCLI"
    executable = gui / ("Contents/MacOS/XrayDiagnostics" if sys.platform == "darwin" else "XrayDiagnostics")
    if args.smoke_test:
        run(str(executable), "--smoke-test")
        run(str(cli / "XrayDiagnosticsCLI"), "--demo", "--json")
        if args.tray_test:
            run(str(executable), "--tray-test")
    stage = DIST / bundle_name
    stage.mkdir()
    shutil.move(str(gui), stage / gui.name)
    shutil.move(str(cli), stage / cli.name)
    for name in ("LICENSE", "README.md", "README.ru.md", "RELEASE_NOTES.md"):
        shutil.copy2(ROOT / name, stage / name)
    shutil.copytree(ROOT / "docs", stage / "docs")
    # Python installations commonly provide a runtime license alongside the executable.
    for name in ("LICENSE.txt", "LICENSE"):
        path = Path(sys.base_prefix) / name
        if path.is_file():
            shutil.copy2(path, stage / "Python-LICENSE.txt")
            break
    copy_licenses(stage)
    if identity:
        from macos_signing import verify_stage
        verify_stage(stage, team)
    archive = DIST / (bundle_name + ".tar.gz")
    with tarfile.open(archive, "w:gz") as handle:
        handle.add(stage, arcname=stage.name)
    digest = hashlib.sha256()
    with archive.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    (DIST / "SHA256SUMS.txt").write_text(f"{digest.hexdigest()}  {archive.name}\n", encoding="utf-8")
    print("Review build:", archive.name)


if __name__ == "__main__":
    main()
