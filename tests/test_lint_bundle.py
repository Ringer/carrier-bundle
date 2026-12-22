"""Tests for scripts/lint_bundle.py. Run: python3 -I -m unittest discover -s tests -v"""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("lint_bundle", os.path.join(ROOT, "scripts", "lint_bundle.py"))
lint_bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lint_bundle)

LIVE = os.path.join(ROOT, "android", "carrier-bundle.json")
TEST = os.path.join(ROOT, "android", "test", "carrier-bundle.json")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class LintTest(unittest.TestCase):

    def test_live_bundle_clean(self):
        self.assertEqual(lint_bundle.lint(LIVE, read(LIVE)), [])

    def test_current_test_bundle_clean(self):
        self.assertEqual(lint_bundle.lint(TEST, read(TEST)), [])

    def test_duplicate_key_rejected(self):
        problems = lint_bundle.lint(LIVE, '{"version": 1, "version": 2}')
        self.assertTrue(any("version" in p and "twice" in p for p in problems), problems)

    def test_nested_duplicate_key_rejected(self):
        problems = lint_bundle.lint(LIVE, '{"apns": [{"apn": "a", "apn": "b"}]}')
        self.assertTrue(any("apn" in p and "twice" in p for p in problems), problems)

    def test_nan_rejected(self):
        self.assertTrue(lint_bundle.lint(LIVE, '{"version": NaN}'))

    def test_invalid_json_rejected(self):
        self.assertTrue(lint_bundle.lint(LIVE, '{"version": 1,}'))

    def test_test_path_requires_test_channel(self):
        self.assertTrue(lint_bundle.lint(TEST, '{"version": 2}'))
        self.assertTrue(lint_bundle.lint(TEST, '{"version": 2, "channel": "live"}'))
        self.assertEqual(lint_bundle.lint(TEST, '{"version": 2, "channel": "test"}'), [])

    def test_live_path_rejects_test_channel(self):
        self.assertTrue(lint_bundle.lint(LIVE, '{"version": 2, "channel": "test"}'))
        self.assertEqual(lint_bundle.lint(LIVE, '{"version": 2, "channel": "live"}'), [])
        self.assertEqual(lint_bundle.lint(LIVE, '{"version": 2}'), [])

    def test_bare_filename_inside_test_folder_is_test(self):
        here = os.getcwd()
        os.chdir(os.path.join(ROOT, "android", "test"))
        try:
            self.assertTrue(lint_bundle.lint("carrier-bundle.json", '{"version": 2}'))
            self.assertEqual(lint_bundle.lint("carrier-bundle.json", '{"version": 2, "channel": "test"}'), [])
        finally:
            os.chdir(here)

    def test_relative_dots_resolved(self):
        self.assertTrue(lint_bundle.lint("android/x/../test/carrier-bundle.json", '{"version": 2}'))

    def test_outside_channel_folders_rejected(self):
        self.assertTrue(lint_bundle.lint("/elsewhere/carrier-bundle.json", '{"version": 2}'))

    def test_unknown_channel_rejected(self):
        self.assertTrue(lint_bundle.lint(LIVE, '{"version": 2, "channel": "beta"}'))


if __name__ == "__main__":
    unittest.main()
