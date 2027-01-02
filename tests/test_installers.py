"""Synthetic package layouts and checksums; never install on the host."""
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import package_installers as p
import posix_startup


class InstallerTests(unittest.TestCase):
    def test_debian_version_sorting(self):
        self.assertEqual(p.deb_version("0.7.0-alpha.2"), "0.7.0~alpha.2")
        self.assertEqual(p.deb_version("0.7.0"), "0.7.0")
        with self.assertRaises(ValueError):
            p.deb_version("0.7.0\nInjected: yes")

    def fixture(self, root):
        stage = root / "stage"
        for name in ("XrayDiagnostics", "XrayDiagnosticsCLI"):
            (stage / name).mkdir(parents=True)
            (stage / name / name).write_bytes(b"mock executable")
        (stage / "LICENSE").write_text("mock license", encoding="utf-8")
        return stage

    @patch.object(p, "icon", side_effect=lambda path: (path.parent.mkdir(parents=True, exist_ok=True), path.write_bytes(b"icon")))
    def test_deb_layout(self, _):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage, dest = self.fixture(root), root / "deb"
            p.deb_layout(stage, dest, "0.7.0-alpha.2", "amd64")
            control = (dest / "DEBIAN/control").read_text()
            self.assertIn("Architecture: amd64", control)
            self.assertIn("Version: 0.7.0~alpha.2", control)
            self.assertEqual(list((dest / "DEBIAN").iterdir()), [dest / "DEBIAN/control"])
            self.assertTrue((dest / "usr/lib/xray-diagnostics/XrayDiagnostics/XrayDiagnostics").is_file())
            self.assertIn("--local-only", (dest / "usr/bin/xray-diagnostics-cli").read_text())
            self.assertTrue((dest / "usr/share/doc/xray-diagnostics/copyright").is_file())

    @patch.object(p, "icon", side_effect=lambda path: (path.parent.mkdir(parents=True, exist_ok=True), path.write_bytes(b"icon")))
    def test_appdir_layout(self, _):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage, dest = self.fixture(root), root / "AppDir"
            p.appdir_layout(stage, dest)
            self.assertIn("--cli", (dest / "AppRun").read_text())
            self.assertTrue((dest / "usr/lib/xray-diagnostics/XrayDiagnosticsCLI/XrayDiagnosticsCLI").is_file())
            self.assertIn("Exec=AppRun", (dest / (p.APP_ID + ".desktop")).read_text())
            self.assertTrue((dest / (p.APP_ID + ".png")).is_file())

    def test_checksums_only_packages(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "example.deb").write_bytes(b"abc")
            (root / "example.dmg").write_bytes(b"xyz")
            (root / "not-a-package.txt").write_bytes(b"not included")
            p.update_checksums(root)
            self.assertEqual((root / "SHA256SUMS.txt").read_text(),
                             f"{hashlib.sha256(b'abc').hexdigest()}  example.deb\n{hashlib.sha256(b'xyz').hexdigest()}  example.dmg\n")

    def test_reject_unverified_appimage_tool(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tool = root / "tool"
            tool.write_bytes(b"unverified")
            with self.assertRaises(ValueError):
                p.build_appimage(root, root / "result.AppImage", tool, tool, False)
            self.assertFalse((root / "result.AppImage").exists())

    @unittest.skipIf(os.name == "nt", "POSIX executable path only")
    def test_appimage_autostart_points_to_original(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "Original.AppImage"
            image.write_bytes(b"fixture")
            image.chmod(0o755)
            with patch.object(posix_startup.sys, "platform", "linux"), patch.object(posix_startup.sys, "frozen", True, create=True), patch.dict(os.environ, {"APPIMAGE": str(image)}):
                self.assertEqual(posix_startup.arguments(), [str(image), "--startup"])
                image.unlink()
                with self.assertRaises(OSError):
                    posix_startup.arguments()

    def test_macos_mounted_image_not_autostarted(self):
        if os.name == "nt":
            self.skipTest("POSIX path semantics")
        with patch.object(posix_startup.sys, "platform", "darwin"), patch.object(posix_startup.sys, "frozen", True, create=True), patch.object(posix_startup.sys, "executable", "/Volumes/Review/XrayDiagnostics.app/Contents/MacOS/XrayDiagnostics"):
            with self.assertRaises(OSError):
                posix_startup.arguments()


if __name__ == "__main__":
    unittest.main()
