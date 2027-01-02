"""Build the portable Windows distribution offline from an installed CPython runtime.

No installed third-party site-packages, user settings or VPN files are copied.
Pillow is used only for building the icon, not by the packaged application.
"""
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
PORTABLE = ROOT / "dist" / "XrayDiagnostics"
SOURCE_FILES = ("app.py", "diagnose.py", "windows_state.py", "stability.py", "startup.py", "state_store.py", "windows_ui.py", "i18n.py",
                "platform_state.py", "posix_state.py", "desktop_platform.py", "posix_startup.py", "posix_tray.py", "x11_tray.py", "macos_tray.py", "sni_tray.py", "posix_notifications.py")


def make_icon(path):
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((8, 8, 248, 248), radius=52, fill="#111827")
    draw.polygon([(128, 27), (215, 62), (208, 154), (181, 197), (128, 229),
                  (75, 197), (48, 154), (41, 62)], fill="#087ea4")
    draw.polygon([(128, 43), (199, 72), (192, 152), (168, 186), (128, 210),
                  (88, 186), (64, 152), (57, 72)], fill="#1e293b")
    draw.line([(58, 130), (91, 130), (110, 97), (132, 166),
               (151, 110), (170, 130), (198, 130)], fill="#67e8f9", width=11, joint="curve")
    img.save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32),
                                        (48, 48), (64, 64), (128, 128), (256, 256)])


def ignore(_directory, names):
    return [name for name in names if name in {"__pycache__", "site-packages", "test", "tests"}
            or name.endswith((".pyc", ".pyo", ".pth"))]


def copy_runtime(target):
    base = Path(sys.base_prefix)
    target.mkdir()
    for name in ("python.exe", "pythonw.exe", f"python{sys.version_info.major}{sys.version_info.minor}.dll",
                 "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"):
        source = base / name
        if source.is_file():
            shutil.copy2(source, target / name)
        elif name not in ("vcruntime140_1.dll", "python3.dll"):
            raise FileNotFoundError("Required runtime file missing: " + name)
    # Copy only standard-library top-level modules and packages.
    library = target / "Lib"
    library.mkdir()
    standard = sys.stdlib_module_names | {"_sysconfigdata", "encodings"}
    for source in (base / "Lib").iterdir():
        if source.is_dir() and source.name in standard:
            shutil.copytree(source, library / source.name, ignore=ignore)
        elif source.is_file() and source.suffix == ".py" and source.stem in standard:
            shutil.copy2(source, library / source.name)
    dlls = target / "DLLs"
    dlls.mkdir()
    for source in (base / "DLLs").iterdir():
        if source.is_file() and (source.suffix.lower() == ".dll"
                                or (source.suffix.lower() == ".pyd"
                                    and source.stem in standard and not source.stem.startswith("_test"))):
            shutil.copy2(source, dlls / source.name)
    shutil.copytree(base / "tcl", target / "tcl", ignore=ignore)


def main():
    if PORTABLE.exists():
        raise SystemExit("Distribution already exists; choose a fresh build directory.")
    app = PORTABLE / "app"
    app.mkdir(parents=True)
    for name in SOURCE_FILES:
        shutil.copy2(ROOT / name, app / name)
    icon = app / "XrayDiagnostics.ico"
    make_icon(icon)
    shutil.copy2(icon, ROOT / "XrayDiagnostics.ico")
    copy_runtime(PORTABLE / "runtime")
    for name in ("LICENSE", "README.md", "README.ru.md", "RELEASE_NOTES.md"):
        if (ROOT / name).is_file():
            shutil.copy2(ROOT / name, PORTABLE / name)
    shutil.copytree(ROOT / "docs", PORTABLE / "docs")
    csc = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    if not csc.is_file():
        csc = Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe")
    subprocess.run([str(csc), "/nologo", "/target:winexe", "/platform:anycpu",
                    "/reference:System.Windows.Forms.dll", "/win32icon:" + str(icon),
                    "/out:" + str(PORTABLE / "XrayDiagnostics.exe"),
                    str(ROOT / "launcher.cs")], check=True)
    print("Portable application built.")
    subprocess.run([str(PORTABLE / "XrayDiagnostics.exe"), "--smoke-test"],
                   check=True, timeout=40)
    print("Portable executable smoke test passed.")


if __name__ == "__main__":
    main()
