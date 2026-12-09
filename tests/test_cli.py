import json
import tempfile
import unittest
from pathlib import Path

from inherit_context.cli import InputError, parse_input, run, sanitize


class InheritContextTests(unittest.TestCase):
    def snapshot(self, summary="Safe operational summary"):
        return {
            "workspace": {
                "provider": "local",
                "repository": "owner/repository",
                "default_branch": "main",
                "working_branch": "feature/context",
                "visibility": "private",
                "scanner_present": True,
            },
            "providers": [
                {
                    "name": "example",
                    "status": "connected",
                    "items": [{"kind": "authentication", "summary": summary}],
                }
            ],
        }

    def test_sanitizes_sensitive_values(self):
        raw = "mail me at person@example.com with token ghp_abcdefghijklmnopqrstuvwxyz"
        result = sanitize(raw)
        self.assertNotIn("person@example.com", result)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz", result)
        self.assertIn("[REDACTED_EMAIL]", result)

    def test_preserves_long_branch_names_without_over_redacting(self):
        branch = "conor-ops-inherit-provider-context"
        self.assertEqual(branch, sanitize(branch))

    def test_rejects_unexpected_fields(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "provider.json"
            snapshot = self.snapshot()
            snapshot["providers"][0]["credentials"] = "must-not-pass"
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaises(InputError):
                parse_input(path)

    def test_generates_both_outputs_with_credit(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            input_path = root / "providers.json"
            output_dir = root / "output"
            input_path.write_text(json.dumps(self.snapshot()), encoding="utf-8")

            markdown_path, inventory_path = run(input_path, output_dir)

            self.assertTrue(markdown_path.is_file())
            self.assertTrue(inventory_path.is_file())
            inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
            self.assertEqual("@conor-ops", inventory["created_by"])
            self.assertTrue(inventory["bundle"]["sanitized"])
            self.assertIn("@conor-ops", markdown_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

