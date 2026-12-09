import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from inherit_context.cli import InputError, parse_input, publish_brain_events, run, sanitize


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
                    "name": "local",
                    "status": "connected",
                    "items": [{"kind": "authentication", "summary": summary}],
                    "sources": [
                        {"kind": "provider_workspace", "summary": "Local project metadata"}
                    ],
                }
            ],
            "connectors": [
                {
                    "name": "github-repositories",
                    "provider": "github",
                    "status": "connected",
                    "sources": [
                        {"kind": "repository", "summary": "Repository metadata"}
                    ],
                }
            ]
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

    def test_rejects_unknown_provider_status(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "provider.json"
            snapshot = self.snapshot()
            snapshot["providers"][0]["status"] = "mystery"
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaises(InputError):
                parse_input(path)

    def test_rejects_missing_workspace_provider_state(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "provider.json"
            snapshot = self.snapshot()
            snapshot["providers"][0]["name"] = "example"
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaisesRegex(InputError, "workspace.provider"):
                parse_input(path)

    def test_example_contains_only_verified_connector_and_real_workspace(self):
        example_path = Path(__file__).parents[1] / "providers.example.json"
        snapshot = parse_input(example_path)
        unverified = {
            "claude",
            "chatgpt",
            "codex",
            "grok",
            "gemini",
            "google_workspace",
            "agy",
            "gcloud",
            "vscode",
        }

        provider_names = {provider["name"] for provider in snapshot["providers"]}
        connector_providers = {connector["provider"] for connector in snapshot["connectors"]}
        self.assertEqual("Autonomous-Agentic-Workflows/inherit", snapshot["workspace"]["repository"])
        self.assertFalse(unverified & provider_names)
        self.assertFalse(unverified & connector_providers)
        self.assertEqual(["github-mcp-server"], [connector["name"] for connector in snapshot["connectors"]])

    def test_generates_both_outputs_with_credit(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            input_path = root / "providers.json"
            output_dir = root / "output"
            input_path.write_text(json.dumps(self.snapshot()), encoding="utf-8")

            paths = run(input_path, output_dir)

            self.assertTrue(paths.markdown.is_file())
            self.assertTrue(paths.inventory.is_file())
            self.assertTrue(paths.context_map.is_file())
            self.assertTrue(paths.brain_events.is_file())
            inventory = json.loads(paths.inventory.read_text(encoding="utf-8"))
            self.assertEqual("@conor-ops", inventory["created_by"])
            self.assertTrue(inventory["bundle"]["sanitized"])
            self.assertIn("@conor-ops", paths.markdown.read_text(encoding="utf-8"))

            context_map = json.loads(paths.context_map.read_text(encoding="utf-8"))
            self.assertEqual(1, context_map["version"])
            self.assertIn("repository", context_map["projects"])
            self.assertEqual(["@conor-ops"], context_map["projects"]["repository"]["owners"])

            events = json.loads(paths.brain_events.read_text(encoding="utf-8"))
            self.assertEqual("context.map.updated", events[0]["event_type"])
            self.assertIn("context_map", events[0]["payload"])
            self.assertEqual("context.provider.observed", events[1]["event_type"])
            self.assertEqual(
                [
                    ("github", "connector", "repository"),
                    ("local", "provider", "provider_workspace"),
                ],
                [
                    (source["provider"], source["channel"], source["kind"])
                    for source in inventory["sources"]
                ],
            )
            self.assertEqual("2", context_map["facts"]["inherit.sources.count"])
            self.assertIn("inherit.sources.connector.github.1", context_map["facts"])

    @patch("inherit_context.cli.urllib.request.urlopen")
    def test_publishes_events_to_agent_brain(self, urlopen):
        receipt = json.dumps({"accepted": True, "duplicate": False}).encode("utf-8")
        urlopen.return_value.__enter__.return_value.read.return_value = receipt
        events = [
            {
                "event_type": "context.map.updated",
                "source": "inherit",
                "payload": {},
            }
        ]

        delivered = publish_brain_events(
            events,
            "http://brain.example",
            "test-secret",
            1.0,
        )

        self.assertEqual(1, delivered)
        request = urlopen.call_args.args[0]
        self.assertEqual("http://brain.example/api/v1/brain/events", request.full_url)
        self.assertEqual("test-secret", request.get_header("X-agent-secret"))


if __name__ == "__main__":
    unittest.main()

