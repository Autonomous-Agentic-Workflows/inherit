import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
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
ALLOWED_PROVIDER_FIELDS = {"name", "status", "items", "sources", "note", "error"}
ALLOWED_ITEM_FIELDS = {"kind", "summary", "count", "contents_inherited"}
ALLOWED_SOURCE_FIELDS = {"kind", "summary"}
ALLOWED_CONNECTOR_FIELDS = {"name", "provider", "status", "sources", "note"}
MAX_INPUT_BYTES = 1_000_000
PROVIDER_STATUSES = {"connected", "partially_connected", "unavailable", "available_not_needed"}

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


class BrainDeliveryError(RuntimeError):
    pass


@dataclass(frozen=True)
class BundlePaths:
    markdown: Path
    inventory: Path
    context_map: Path
    brain_events: Path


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
        if path.stat().st_size > MAX_INPUT_BYTES:
            raise InputError(f"{path} exceeds the {MAX_INPUT_BYTES}-byte input limit")
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: {exc.msg}") from exc

    data = _require_keys(
        raw,
        "input",
        {"workspace", "providers", "connectors"},
        {"workspace", "providers"},
    )
    workspace = _require_keys(
        data["workspace"],
        "workspace",
        ALLOWED_WORKSPACE_FIELDS,
        {"provider", "repository", "default_branch", "working_branch", "visibility", "scanner_present"},
    )
    if not isinstance(workspace["scanner_present"], bool):
        raise InputError("workspace.scanner_present must be a boolean")
    for field in ("provider", "repository", "default_branch", "working_branch", "visibility"):
        if not isinstance(workspace[field], str) or not workspace[field].strip():
            raise InputError(f"workspace.{field} must be a non-empty string")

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
        for field in ("name", "status"):
            if not isinstance(provider[field], str) or not provider[field].strip():
                raise InputError(f"providers[{provider_index}].{field} must be a non-empty string")
        if provider["status"] not in PROVIDER_STATUSES:
            raise InputError(
                f"providers[{provider_index}].status must be one of {', '.join(sorted(PROVIDER_STATUSES))}"
            )
        normalized_items = []
        for item_index, raw_item in enumerate(provider["items"]):
            item = _require_keys(
                raw_item,
                f"providers[{provider_index}].items[{item_index}]",
                ALLOWED_ITEM_FIELDS,
                {"kind", "summary"},
            )
            for field in ("kind", "summary"):
                if not isinstance(item[field], str) or not item[field].strip():
                    raise InputError(
                        f"providers[{provider_index}].items[{item_index}].{field} "
                        "must be a non-empty string"
                    )
            if "count" in item and (not isinstance(item["count"], int) or isinstance(item["count"], bool)):
                raise InputError(f"providers[{provider_index}].items[{item_index}].count must be an integer")
            if "contents_inherited" in item and not isinstance(item["contents_inherited"], bool):
                raise InputError(
                    f"providers[{provider_index}].items[{item_index}].contents_inherited must be a boolean"
                )
            normalized_items.append(sanitize(item))
        normalized_provider_sources = _parse_sources(
            provider.get("sources", []),
            f"providers[{provider_index}].sources",
        )
        normalized_provider = sanitize(
            {**provider, "items": normalized_items, "sources": normalized_provider_sources}
        )
        normalized_providers.append(normalized_provider)

    if workspace["provider"] not in {provider["name"] for provider in normalized_providers}:
        raise InputError(
            "providers must include the workspace.provider value with an explicit connectivity status"
        )

    normalized_connectors = []
    connectors = data.get("connectors", [])
    if not isinstance(connectors, list):
        raise InputError("connectors must be an array")
    for connector_index, raw_connector in enumerate(connectors):
        connector = _require_keys(
            raw_connector,
            f"connectors[{connector_index}]",
            ALLOWED_CONNECTOR_FIELDS,
            {"name", "provider", "status", "sources"},
        )
        for field in ("name", "provider", "status"):
            if not isinstance(connector[field], str) or not connector[field].strip():
                raise InputError(f"connectors[{connector_index}].{field} must be a non-empty string")
        if connector["status"] not in PROVIDER_STATUSES:
            raise InputError(
                f"connectors[{connector_index}].status must be one of "
                f"{', '.join(sorted(PROVIDER_STATUSES))}"
            )
        if "note" in connector and not isinstance(connector["note"], str):
            raise InputError(f"connectors[{connector_index}].note must be a string")
        normalized_connectors.append(
            sanitize(
                {
                    **connector,
                    "sources": _parse_sources(
                        connector["sources"],
                        f"connectors[{connector_index}].sources",
                    ),
                }
            )
        )

    return sanitize(
        {"workspace": workspace, "providers": normalized_providers, "connectors": normalized_connectors}
    )


def _parse_sources(value: Any, location: str) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise InputError(f"{location} must be an array")
    sources = []
    for source_index, raw_source in enumerate(value):
        source = _require_keys(
            raw_source,
            f"{location}[{source_index}]",
            ALLOWED_SOURCE_FIELDS,
            {"kind", "summary"},
        )
        for field in ("kind", "summary"):
            if not isinstance(source[field], str) or not source[field].strip():
                raise InputError(f"{location}[{source_index}].{field} must be a non-empty string")
        sources.append(sanitize(source))
    return sources


def build_sources(source: dict[str, Any]) -> list[dict[str, str]]:
    sources = []
    for connector in source["connectors"]:
        for item in connector["sources"]:
            sources.append(
                {
                    "provider": connector["provider"],
                    "channel": "connector",
                    "connector": connector["name"],
                    "status": connector["status"],
                    **item,
                }
            )
    for provider in source["providers"]:
        for item in provider["sources"]:
            sources.append(
                {
                    "provider": provider["name"],
                    "channel": "provider",
                    "status": provider["status"],
                    **item,
                }
            )
    return sources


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
        "connectors": source["connectors"],
        "sources": build_sources(source),
    }


def build_context_map(inventory: dict[str, Any]) -> dict[str, Any]:
    providers = inventory["providers"]
    connectors = inventory["connectors"]
    unavailable = [provider["name"] for provider in providers if provider["status"] == "unavailable"]
    partial = [provider["name"] for provider in providers if provider["status"] == "partially_connected"]
    unavailable_connectors = [item["name"] for item in connectors if item["status"] == "unavailable"]
    partial_connectors = [item["name"] for item in connectors if item["status"] == "partially_connected"]
    connected = [
        provider["name"]
        for provider in providers
        if provider["status"] in {"connected", "available_not_needed"}
    ]
    connected_connectors = [
        item["name"] for item in connectors if item["status"] in {"connected", "available_not_needed"}
    ]
    repository = str(inventory["workspace"]["repository"])
    slug = repository.rsplit("/", 1)[-1].lower()
    status = "blocked" if unavailable or unavailable_connectors else "active"
    pending = [
        f"{provider['name']}: {provider.get('error') or provider.get('note') or 'connection is incomplete'}"
        for provider in providers
        if provider["status"] in {"unavailable", "partially_connected"}
    ]
    pending.extend(
        f"connector {connector['name']}: "
        f"{connector.get('note') or 'connection is incomplete'}"
        for connector in connectors
        if connector["status"] in {"unavailable", "partially_connected"}
    )
    completed = [f"{name}: {status}" for name, status in _provider_status_pairs(providers)]
    completed.extend(
        f"connector {item['name']}: {item['status']}"
        for item in connectors
        if item["status"] in {"connected", "available_not_needed"}
    )
    source_facts = {
        f"inherit.sources.{item['channel']}.{item['provider']}.{index}":
        f"{item['kind']}: {item['summary']}"
        for index, item in enumerate(inventory["sources"], start=1)
    }
    connector_facts = {
        f"inherit.connectors.{item['name']}": item["status"]
        for item in connectors
    }
    return {
        "version": 1,
        "updated_at": inventory["generated_at"],
        "projects": {
            slug: {
                "name": "inherit cross-provider context",
                "status": status,
                "summary": (
                    f"Sanitized context bundle for {repository}; "
                    f"{len(connected)} ready, {len(partial)} partial, {len(unavailable)} unavailable providers; "
                    f"{len(connected_connectors)} ready, {len(partial_connectors)} partial, "
                    f"{len(unavailable_connectors)} unavailable connectors."
                ),
                "completed": completed,
                "next": pending,
                "owners": ["@conor-ops"],
                "updated_at": inventory["generated_at"],
            }
        },
        "facts": {
            "inherit.repository": repository,
            "inherit.created_by": "@conor-ops",
            "inherit.connected_providers": str(len(connected)),
            "inherit.partial_providers": str(len(partial)),
            "inherit.unavailable_providers": str(len(unavailable)),
            "inherit.connected_connectors": str(len(connected_connectors)),
            "inherit.partial_connectors": str(len(partial_connectors)),
            "inherit.unavailable_connectors": str(len(unavailable_connectors)),
            "inherit.context_sanitized": "true",
            "inherit.sources.count": str(len(inventory["sources"])),
            **source_facts,
            **connector_facts,
        },
        "pending": pending,
    }


def _provider_status_pairs(providers: list[dict[str, Any]]) -> list[tuple[str, str]]:
    return [(str(provider["name"]), str(provider["status"])) for provider in providers]


def build_brain_events(inventory: dict[str, Any], context_map: dict[str, Any]) -> list[dict[str, Any]]:
    semantic_map = {
        "version": context_map["version"],
        "projects": {
            slug: {key: value for key, value in project.items() if key != "updated_at"}
            for slug, project in context_map["projects"].items()
        },
        "facts": context_map["facts"],
        "pending": context_map["pending"],
    }
    canonical_map = json.dumps(semantic_map, sort_keys=True, separators=(",", ":")).encode("utf-8")
    map_hash = hashlib.sha256(canonical_map).hexdigest()
    observed_at = inventory["generated_at"]
    provenance = {
        "repository": inventory["workspace"]["repository"],
        "component": "inherit_context",
        "context_map_sha256": map_hash,
    }
    events = [
        {
            "event_type": "context.map.updated",
            "source": "inherit",
            "source_type": "integration",
            "observed_at": observed_at,
            "owner": "@conor-ops",
            "confidence": 1.0,
            "staleable": True,
            "dedupe_key": f"inherit:context-map:{map_hash}",
            "trace_id": f"inherit:{map_hash[:40]}",
            "caller": "inherit-context",
            "provenance": provenance,
            "payload": {
                "context_map": context_map,
                "sanitized": True,
            },
        }
    ]
    for provider in inventory["providers"]:
        summary = "; ".join(str(item["summary"]) for item in provider["items"])
        if provider.get("note"):
            summary = "; ".join(filter(None, (summary, str(provider["note"]))))
        if provider.get("error"):
            summary = "; ".join(filter(None, (summary, str(provider["error"]))))
        provider_payload = {
            "name": str(provider["name"]),
            "status": str(provider["status"]),
            "summary": summary or "No context items inherited",
        }
        provider_hash = hashlib.sha256(
            json.dumps(provider_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        events.append(
            {
                "event_type": "context.provider.observed",
                "source": f"inherit:{provider['name']}",
                "source_type": "integration",
                "observed_at": observed_at,
                "owner": "@conor-ops",
                "confidence": 1.0 if provider["status"] == "connected" else 0.5,
                "staleable": True,
                "dedupe_key": f"inherit:provider:{provider['name']}:{provider_hash}",
                "trace_id": f"inherit:{map_hash[:40]}",
                "caller": "inherit-context",
                "provenance": {**provenance, "provider": str(provider["name"])},
                "payload": provider_payload,
            }
        )
    return events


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
    if inventory.get("sources"):
        lines.extend(
            [
                "",
                "## Context sources",
                "",
                "| Provider | Ingestion path | Source | Status | Summary |",
                "|---|---|---|---|---|",
            ]
        )
        for source in inventory["sources"]:
            source_name = source.get("connector", source["provider"])
            lines.append(
                f"| {_markdown_cell(source['provider'])} "
                f"| {_markdown_cell(source['channel'])} "
                f"| {_markdown_cell(source_name)} "
                f"| {_markdown_cell(source['status'])} "
                f"| {_markdown_cell(source['kind'] + ': ' + source['summary'])} |"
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


def run(input_path: Path, output_dir: Path) -> BundlePaths:
    source = parse_input(input_path)
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    inventory = build_inventory(source, generated_at)
    context_map = build_context_map(inventory)
    brain_events = build_brain_events(inventory, context_map)
    output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = output_dir / "inherited_context.md"
    inventory_path = output_dir / "memory_inventory.json"
    context_map_path = output_dir / "context_map.json"
    brain_events_path = output_dir / "brain_events.json"
    markdown_path.write_text(render_markdown(inventory), encoding="utf-8")
    inventory_path.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    context_map_path.write_text(json.dumps(context_map, indent=2) + "\n", encoding="utf-8")
    brain_events_path.write_text(json.dumps(brain_events, indent=2) + "\n", encoding="utf-8")
    return BundlePaths(markdown_path, inventory_path, context_map_path, brain_events_path)


def publish_brain_events(events: list[dict[str, Any]], base_url: str, secret: str, timeout: float) -> int:
    endpoint = base_url.rstrip("/") + "/api/v1/brain/events"
    delivered = 0
    for event in events:
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(event).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-Agent-Secret": secret,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                receipt = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise BrainDeliveryError(
                f"Agent-Brain rejected event {event['event_type']} with HTTP {exc.code}: {detail}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise BrainDeliveryError(f"Agent-Brain delivery failed for {event['event_type']}: {exc}") from exc
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise BrainDeliveryError(
                f"Agent-Brain returned an invalid receipt for {event['event_type']}"
            ) from exc
        if not isinstance(receipt, dict) or receipt.get("accepted") is not True:
            raise BrainDeliveryError(f"Agent-Brain did not accept event {event['event_type']}")
        delivered += 1
    return delivered


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build a sanitized cross-provider context bundle.")
    parser.add_argument("input", type=Path, help="Path to a bounded provider snapshot JSON file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Directory for all four generated context artifacts (default: current directory)",
    )
    parser.add_argument(
        "--brain-url",
        help="Optional Agent-Brain base URL. When set, generated events are delivered after writing local outputs.",
    )
    parser.add_argument(
        "--brain-secret-env",
        default="BRAIN_AGENT_SECRET",
        help="Environment variable containing the Agent-Brain secret (default: BRAIN_AGENT_SECRET)",
    )
    parser.add_argument(
        "--brain-timeout",
        type=float,
        default=30.0,
        help="Agent-Brain request timeout in seconds (default: 30)",
    )
    return parser


def main() -> int:
    args = create_parser().parse_args()
    try:
        if args.brain_timeout <= 0:
            raise InputError("--brain-timeout must be greater than zero")
        paths = run(args.input.resolve(), args.output_dir.resolve())
        events = json.loads(paths.brain_events.read_text(encoding="utf-8"))
        if args.brain_url:
            secret = os.environ.get(args.brain_secret_env)
            if not secret:
                raise BrainDeliveryError(
                    f"{args.brain_secret_env} is required when --brain-url is set"
                )
            delivered = publish_brain_events(events, args.brain_url, secret, args.brain_timeout)
            print(f"delivered {delivered} events to Agent-Brain")
    except (InputError, BrainDeliveryError, OSError, ValueError) as exc:
        print(f"inherit-context: {exc}", file=sys.stderr)
        return 2
    print(paths.markdown)
    print(paths.inventory)
    print(paths.context_map)
    print(paths.brain_events)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

