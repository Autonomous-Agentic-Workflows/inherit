import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ALLOWED_WORKSPACE_FIELDS = {
    "provider",
    "repository",
    "default_branch",
    "working_branch",
    "visibility",
    "scanner_present",
}
ALLOWED_PROVIDER_FIELDS = {"name", "status", "items", "note", "error"}
ALLOWED_ITEM_FIELDS = {"kind", "summary", "count", "contents_inherited"}

SENSITIVE_PATTERNS = (
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[REDACTED_EMAIL]"),
    (re.compile(r"https?://[^\s)>\"]+", re.I), "[REDACTED_URL]"),
    (
        re.compile(
            r"\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b",
            re.I,
        ),
        "[REDACTED_ID]",
    ),
    (
        re.compile(
            r"(?i)\b(api[_ -]?key|access[_ -]?token|secret|password|client[_ -]?secret)"
            r"\s*[:=]\s*['\"]?[^,\s'\"]+"
        ),
        lambda match: f"{match.group(1)}=[REDACTED_SECRET]",
    ),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]+\b"), "[REDACTED_TOKEN]"),
    (
        re.compile(r"(?=\b[A-Za-z0-9_-]*[0-9])(?=\b[A-Za-z0-9_-]*[A-Za-z])\b[A-Za-z0-9_-]{32,}\b"),
        "[REDACTED_VALUE]",
    ),
)


class InputError(ValueError):
    pass


def _require_keys(value: Any, location: str, allowed: set[str], required: set[str] | None = None) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError(f"{location} must be an object")
    unexpected = set(value) - allowed
    if unexpected:
        raise InputError(f"{location} contains unsupported fields: {', '.join(sorted(unexpected))}")
    missing = (required or set()) - set(value)
    if missing:
        raise InputError(f"{location} is missing fields: {', '.join(sorted(missing))}")
    return value


def sanitize(value: Any) -> Any:
    if isinstance(value, str):
        sanitized = value
        for pattern, replacement in SENSITIVE_PATTERNS:
            sanitized = pattern.sub(replacement, sanitized)
        return sanitized
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if isinstance(value, dict):
        return {key: sanitize(item) for key, item in value.items()}
    return value


def parse_input(path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: {exc.msg}") from exc

    data = _require_keys(raw, "input", {"workspace", "providers"}, {"workspace", "providers"})
    workspace = _require_keys(
        data["workspace"],
        "workspace",
        ALLOWED_WORKSPACE_FIELDS,
        {"provider", "repository", "default_branch", "working_branch", "visibility", "scanner_present"},
    )
    if not isinstance(workspace["scanner_present"], bool):
        raise InputError("workspace.scanner_present must be a boolean")

    providers = data["providers"]
    if not isinstance(providers, list):
        raise InputError("providers must be an array")

    normalized_providers = []
    for provider_index, raw_provider in enumerate(providers):
        provider = _require_keys(
            raw_provider,
            f"providers[{provider_index}]",
            ALLOWED_PROVIDER_FIELDS,
            {"name", "status", "items"},
        )
        if not isinstance(provider["items"], list):
            raise InputError(f"providers[{provider_index}].items must be an array")
        normalized_items = []
        for item_index, raw_item in enumerate(provider["items"]):
            item = _require_keys(
                raw_item,
                f"providers[{provider_index}].items[{item_index}]",
                ALLOWED_ITEM_FIELDS,
                {"kind", "summary"},
            )
            if "count" in item and (not isinstance(item["count"], int) or isinstance(item["count"], bool)):
                raise InputError(f"providers[{provider_index}].items[{item_index}].count must be an integer")
            if "contents_inherited" in item and not isinstance(item["contents_inherited"], bool):
                raise InputError(
                    f"providers[{provider_index}].items[{item_index}].contents_inherited must be a boolean"
                )
            normalized_items.append(sanitize(item))
        normalized_provider = sanitize({**provider, "items": normalized_items})
        normalized_providers.append(normalized_provider)

    return sanitize({"workspace": workspace, "providers": normalized_providers})


def build_inventory(source: dict[str, Any], generated_at: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "generated_at": generated_at,
        "created_by": "@conor-ops",
        "bundle": {
            "sanitized": True,
            "excluded_categories": [
                "account identifiers",
                "email addresses",
                "private message contents",
                "direct-message names",
                "access tokens",
                "provider URLs",
                "raw provider payloads",
            ],
        },
        "workspace": source["workspace"],
        "providers": source["providers"],
    }


def _markdown_cell(value: str) -> str:
    return value.replace("|", "&#124;").replace("\n", " ")


def render_markdown(inventory: dict[str, Any]) -> str:
    workspace = inventory["workspace"]
    lines = [
        "# Inherited Context",
        "",
        f"Generated: {inventory['generated_at']}",
        "",
        "## Ownership",
        "",
        "Created and maintained by **Conor Gold ([@conor-ops](https://github.com/conor-ops))**.",
        "",
        "## Scope",
        "",
        "This bundle is generated locally from bounded provider snapshots. It excludes "
        "account identifiers, email addresses, private message contents, direct-message names, "
        "tokens, provider URLs, and raw provider payloads.",
        "",
        "## Current work",
        "",
        f"- Provider: `{_markdown_cell(str(workspace['provider']))}`",
        f"- Repository: `{_markdown_cell(str(workspace['repository']))}`",
        f"- Default branch: `{_markdown_cell(str(workspace['default_branch']))}`",
        f"- Working branch: `{_markdown_cell(str(workspace['working_branch']))}`",
        f"- Repository visibility: `{_markdown_cell(str(workspace['visibility']))}`",
        "",
        "## Provider inventory",
        "",
        "| Provider | Status | Inherited operational context |",
        "|---|---|---|",
    ]
    for provider in inventory["providers"]:
        summaries = [item["summary"] for item in provider["items"]]
        if provider.get("note"):
            summaries.append(provider["note"])
        if provider.get("error"):
            summaries.append(f"Error: {provider['error']}")
        detail = "; ".join(str(summary) for summary in summaries) or "No context items inherited"
        lines.append(
            f"| {_markdown_cell(str(provider['name']))} "
            f"| {_markdown_cell(str(provider['status']))} "
            f"| {_markdown_cell(detail)} |"
        )
    lines.extend(
        [
            "",
            "## Handoff guidance",
            "",
            "- Review both generated files before sharing or committing them.",
            "- Keep source snapshots bounded and out of version control when they contain private data.",
            "- Re-run provider discovery when connections change.",
            "- Treat unavailable and partially connected providers as blockers, not inherited context.",
            "",
        ]
    )
    return "\n".join(lines)


def run(input_path: Path, output_dir: Path) -> tuple[Path, Path]:
    source = parse_input(input_path)
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    inventory = build_inventory(source, generated_at)
    output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = output_dir / "inherited_context.md"
    inventory_path = output_dir / "memory_inventory.json"
    markdown_path.write_text(render_markdown(inventory), encoding="utf-8")
    inventory_path.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    return markdown_path, inventory_path


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build a sanitized cross-provider context bundle.")
    parser.add_argument("input", type=Path, help="Path to a bounded provider snapshot JSON file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Directory for inherited_context.md and memory_inventory.json (default: current directory)",
    )
    return parser


def main() -> int:
    args = create_parser().parse_args()
    try:
        markdown_path, inventory_path = run(args.input.resolve(), args.output_dir.resolve())
    except (InputError, OSError) as exc:
        print(f"inherit-context: {exc}", file=sys.stderr)
        return 2
    print(markdown_path)
    print(inventory_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

