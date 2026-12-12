"""inherit scanner — implements the ARCHITECTURE.md contract in this
repository (Autonomous-Agentic-Workflows/inherit).

Pipeline:
  1. Source selection — bounded input directory (root arg).
  2. Inspection — walk local agent/model/workflow artifacts.
  3. Sanitization — apply SENSITIVE_REPOS exclusion + regex redaction.
  4. Inventory generation — memory_inventory.json (machine-readable).
  5. Bundle emission — inherited_context.md (human-readable summary).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .classify import classify_artifact
from .redact import REDACTION_TAGS, redact_text
from .sensitive import DEFAULT_TOKENS, SensitiveFilter, is_sensitive_path

# Default file globs to consider (text-like artifacts only by default).
DEFAULT_TEXT_SUFFIXES: tuple[str, ...] = (
    ".md", ".markdown", ".txt", ".rst",
    ".py", ".js", ".ts", ".tsx", ".go", ".rs", ".java", ".kt",
    ".ps1", ".bat", ".cmd", ".sh",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".html", ".css", ".xml",
)

# Skip noisy / large build artifacts by default.
DEFAULT_EXCLUDE_DIRS: tuple[str, ...] = (
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".git",
    ".idea",
    ".vscode",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
)


@dataclass
class InheritScanResult:
    root_label: str
    root_path: Path
    out_dir: Path
    total_artifacts: int = 0
    skipped_sensitive: int = 0
    redaction_tags_seen: dict[str, int] = field(default_factory=dict)
    items: list[dict] = field(default_factory=list)

    def to_inventory(self) -> dict:
        return {
            "schema": "inherit.memory_inventory/v1",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "root_label": self.root_label,
            "root_path": str(self.root_path),
            "total_artifacts": self.total_artifacts,
            "skipped_sensitive": self.skipped_sensitive,
            "redaction_summary": self.redaction_tags_seen,
            "items": self.items,
        }

    def to_context_md(self) -> str:
        lines: list[str] = []
        lines.append(f"# Inherited Context — {self.root_label}")
        lines.append("")
        lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
        lines.append(f"Root: `{self.root_path}`")
        lines.append("")
        lines.append("## Summary")
        lines.append("")
        lines.append(f"- Total artifacts: **{self.total_artifacts}**")
        lines.append(f"- Skipped (sensitive): **{self.skipped_sensitive}**")
        lines.append("- Redaction tags applied:")
        for tag, count in self.redaction_tags_seen.items():
            lines.append(f"  - `{tag}`: {count}")
        lines.append("")

        # Group by classification for human readability.
        by_class: dict[str, list[dict]] = {}
        for item in self.items:
            by_class.setdefault(item["classification"], []).append(item)

        if not by_class:
            lines.append("_No artifacts discovered (root may be empty or fully excluded)._")
            return "\n".join(lines) + "\n"

        lines.append("## Artifacts by class")
        lines.append("")
        for cls in sorted(by_class.keys()):
            rows = by_class[cls]
            lines.append(f"### {cls} ({len(rows)})")
            lines.append("")
            lines.append("| Path | Size (KB) | Modified | Preview SHA256 (8) |")
            lines.append("|------|-----------|----------|--------------------|")
            for row in rows[:50]:  # cap per-class preview in the human doc
                rel = row["path"]
                size_kb = f"{row['size_bytes'] / 1024:.1f}"
                mtime = row["mtime"][:10] if row.get("mtime") else ""
                sha = row.get("preview_sha256", "")[:8]
                lines.append(f"| `{rel}` | {size_kb} | {mtime} | `{sha}` |")
            if len(rows) > 50:
                lines.append(f"| _…{len(rows) - 50} more omitted from human summary, see inventory JSON_ | | | |")
            lines.append("")

        lines.append("---")
        lines.append("")
        lines.append("Full inventory: see `memory_inventory.json`.")
        lines.append("Sanitization policy: see `ARCHITECTURE.md` in this repository.")
        return "\n".join(lines) + "\n"


def _walk(
    root: Path,
    suffixes: tuple[str, ...],
    exclude_dirs: tuple[str, ...],
    sensitive: SensitiveFilter,
) -> Iterable[Path]:
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        # skip excluded dirs (check ALL path parts)
        parts_lower = {part.lower() for part in p.parts}
        if any(d.lower() in parts_lower for d in exclude_dirs):
            continue
        if sensitive.is_sensitive(p):
            continue
        # If suffixes is the empty tuple, accept everything.
        if suffixes and p.suffix.lower() not in suffixes:
            continue
        yield p


def _preview_sha256(path: Path, max_bytes: int) -> str:
    """Hash the first *max_bytes* of the file (not the whole thing — large files
    would be wasteful, and we only need a stable identifier for the inventory)."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        h.update(f.read(max_bytes))
    return h.hexdigest()


def _read_text_limited(path: Path, max_bytes: int) -> str:
    try:
        data = path.read_bytes()[:max_bytes]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def scan_root(
    root: Path | str,
    out_dir: Path | str,
    root_label: str,
    *,
    sensitive_tokens: Iterable[str] = DEFAULT_TOKENS,
    suffixes: tuple[str, ...] = DEFAULT_TEXT_SUFFIXES,
    exclude_dirs: tuple[str, ...] = DEFAULT_EXCLUDE_DIRS,
    max_preview_bytes: int = 64 * 1024,
) -> InheritScanResult:
    """Scan *root* and emit inherited_context.md + memory_inventory.json in *out_dir*.

    Returns the populated InheritScanResult so the caller can also run an audit.
    """
    root = Path(root).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sensitive = SensitiveFilter(sensitive_tokens)

    result = InheritScanResult(root_label=root_label, root_path=root, out_dir=out_dir)

    for p in _walk(root, suffixes, exclude_dirs, sensitive):
        rel = p.relative_to(root)
        size = p.stat().st_size
        mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat()
        sha = _preview_sha256(p, max_preview_bytes)
        cls = classify_artifact(p)

        truncated = size > max_preview_bytes
        preview_redacted = ""
        redacted_count: dict[str, int] = {}
        if cls in {"doc", "chat", "code", "script", "config", "data"}:
            text = _read_text_limited(p, max_preview_bytes)
            preview_redacted = redact_text(text)
            for tag in REDACTION_TAGS:
                cnt = preview_redacted.count(tag) - text.count(tag)
                if cnt > 0:
                    redacted_count[tag] = cnt

        item = {
            "path": str(rel).replace("\\", "/"),
            "abs_path": str(p),
            "classification": cls,
            "size_bytes": size,
            "mtime": mtime,
            "preview_sha256": sha,
            "truncated": truncated,
            "preview_redacted": preview_redacted,
            "redactions_applied": redacted_count,
        }
        result.items.append(item)
        result.total_artifacts += 1
        for tag, cnt in redacted_count.items():
            result.redaction_tags_seen[tag] = result.redaction_tags_seen.get(tag, 0) + cnt

    # Count skipped-sensitive: walk again, just to report volume. Cheap-ish.
    for p in root.rglob("*"):
        if p.is_file() and sensitive.is_sensitive(p):
            result.skipped_sensitive += 1

    # Emit artifacts.
    inv_path = out_dir / "memory_inventory.json"
    md_path = out_dir / "inherited_context.md"
    inv_path.write_text(
        json.dumps(result.to_inventory(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    md_path.write_text(result.to_context_md(), encoding="utf-8")
    return result
