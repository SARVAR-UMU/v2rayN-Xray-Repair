"""Offline checks for fail-closed signing/notarization helpers; no credentials."""
import json
import unittest
from unittest.mock import patch, Mock
from pathlib import Path
import tempfile

import macos_signing as ms

# Synthetic identity/metadata only; never use real certificate information.
FINGERPRINT = "A" * 40
NAME = "Developer ID Application: Example Fixture (ABCDEF1234)"
TEAM = "ABCDEF1234"
LISTING = f'  1) {FINGERPRINT} "{NAME}"\n  2) {"B"*40} "Apple Development: Fixture (ABCDEF1234)"\n'
META = f"Authority={NAME}\nTeamIdentifier={TEAM}\nCodeDirectory v=20500 size=400 flags=0x10000(runtime) hashes=2\n"


class SigningTests(unittest.TestCase):
    def test_identity_matching_rejects_non_developer_id(self):
        self.assertEqual(ms.resolve_identity(NAME, LISTING), (FINGERPRINT, TEAM))
        self.assertEqual(ms.resolve_identity(FINGERPRINT.lower(), LISTING), (FINGERPRINT, TEAM))
        for value in ("-" , "B"*40, "", "Developer ID Application: other"):
            with self.assertRaises(ValueError):
                ms.resolve_identity(value, LISTING)

    def test_signature_metadata_requires_team_and_hardened_runtime(self):
        ms.verify_metadata(META, TEAM)
        with self.assertRaises(ValueError):
            ms.verify_metadata(META, "ZZZZZZ9999")
        with self.assertRaises(ValueError):
            ms.verify_metadata(META.replace("(runtime)", "(adhoc)"), TEAM)
        with self.assertRaises(ValueError):
            ms.verify_metadata(META.replace("Developer ID Application", "Apple Development"), TEAM)
        # Disk images and libraries need valid signatures but no runtime flag.
        ms.verify_metadata(META.replace("(runtime)", ""), TEAM, hardened=False)

    def test_notary_acceptance_only(self):
        good = {"id": "12345678-1234-1234-1234-123456789abc", "status": "Accepted"}
        self.assertEqual(ms.parse_notary_result(json.dumps(good)), good["id"])
        for status in ("Invalid", "In Progress", "Rejected"):
            with self.assertRaises(RuntimeError):
                ms.parse_notary_result(json.dumps({**good, "status": status}))
        with self.assertRaises(ValueError):
            ms.parse_notary_result(json.dumps({"id": "invalid", "status": "Accepted"}))

    def test_cli_tree_checks_executable_and_macho_dependencies(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            executable = path / "XrayDiagnosticsCLI"
            executable.write_bytes(b"\xcf\xfa\xed\xfe" + b"fixture")
            library = path / "libfixture.dylib"
            library.write_bytes(b"\xfe\xed\xfa\xcf" + b"fixture")
            (path / "text.txt").write_text("ordinary text")
            with patch.object(ms, "verify_code") as verify:
                ms.verify_cli_tree(path, TEAM)
                self.assertEqual(verify.call_count, 2)
                verify.assert_any_call(executable, TEAM, hardened=True)
                verify.assert_any_call(library, TEAM, hardened=False)
            executable.write_bytes(b"not Mach-O")
            with patch.object(ms, "verify_code"):
                with self.assertRaises(ValueError):
                    ms.verify_cli_tree(path, TEAM)

    def test_preflight_has_no_upload(self):
        with patch.object(ms, "preflight"), patch.object(ms, "resolve_identity", return_value=(FINGERPRINT, TEAM)), patch.object(
            ms, "notarize_dmg") as notarize, patch.object(ms.sys, "argv", ["macos_signing.py", "--identity", NAME]):
            self.assertEqual(ms.main(), 0)
        notarize.assert_not_called()
