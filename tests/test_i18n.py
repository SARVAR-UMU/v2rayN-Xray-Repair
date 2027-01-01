"""Synthetic localization tests, no network or Windows settings changes."""
import ast
import tempfile
import unittest
from pathlib import Path
import i18n
import state_store
import stability
import diagnose

class LanguageTests(unittest.TestCase):
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state_store.save({"language": "en"}, path)
            self.assertEqual(state_store.load(path)["language"], "en")
            self.assertEqual(state_store.clean({"language": ["invalid"]})["language"], "ru")
            self.assertEqual(state_store.clean({})["language"], "ru")

    def test_templates(self):
        self.assertEqual(i18n.tr("en", "{value} мс", value=120), "120 ms")
        self.assertEqual(i18n.tr("ru", "{value} мс", value=120), "120 мс")
        self.assertEqual(i18n.tr("en", "Успешно {ok} из {total} HTTPS-проверок.", ok=2, total=3),
                         "Succeeded: 2 of 3 HTTPS checks.")

    def test_all_ui_keys(self):
        tree = ast.parse((Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "tr":
                index = 1 if isinstance(node.func.value, ast.Name) and node.func.value.id == "i18n" else 0
                arg = node.args[index]
                if isinstance(arg, ast.Constant):
                    self.assertIn(arg.value, i18n.EN)
        for key in ("Открыть", "Старт / стоп мониторинга", "Выход"):
            self.assertNotEqual(i18n.tr("en", key), key)

    def test_metrics_and_status(self):
        report = stability.analyze(stability.DEMO)
        self.assertTrue(set(report["events"]) <= i18n.METRICS.keys())
        self.assertTrue(set(report["latency"]) <= i18n.METRICS.keys())
        self.assertEqual(i18n.metric("en", "TIMEOUT"), "Timeout")
        self.assertEqual(i18n.translate_status("en", "ru", "Checking..."), "Проверка выполняется...")
        self.assertEqual(i18n.translate_status("ru", "en", "Готово к проверке"), "Ready to check")

if __name__ == "__main__":
    unittest.main()
