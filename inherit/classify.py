"""Classify a single artifact by extension + filename heuristics."""
from __future__ import annotations

from pathlib import Path

_CHAT_TOKENS = (
    "i changed you to",
    "spreadsheet table please",
    "hmmm even you know",
    "comprehensive forensic audit",
    "cryptographic recovery dossier",
    "crypto recovery dossier",
    "recovery dossier",
)


def classify_artifact(path: Path) -> str:
    """Return one of: doc | chat | script | code | data | config | archive | other."""
    name = path.name.lower()
    # Filename heuristics for chat exports (case-insensitive substring).
    for token in _CHAT_TOKENS:
        if token in name:
            return "chat"

    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt", ".rst"}:
        return "doc"
    if suffix in {".ps1", ".bat", ".cmd", ".sh"}:
        return "script"
    if suffix in {".py", ".js", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".cpp", ".c", ".h"}:
        return "code"
    if suffix in {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}:
        return "data" if suffix == ".json" else "config"
    if suffix in {".zip", ".tar", ".gz", ".tgz", ".7z", ".rar"}:
        return "archive"
    return "other"
