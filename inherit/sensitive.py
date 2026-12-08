"""Load the SENSITIVE_REPOS exclusion list and decide if a path is sensitive.

The exclusion list is plain text — one substring per line.  Empty lines and
lines starting with '#' are ignored.  A path is sensitive if ANY of the
substring tokens appears anywhere in its (lowercased) absolute path.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

DEFAULT_TOKENS: tuple[str, ...] = (
    "local-recovery",
    "masterrecovery3",
    "masterrecoveryagents",
    "wallet-recovery-wizard",
    "btcrecover",
    "btc-recover",
    "bitget-wallet-cli",
    "wallet-recovery",
)


class SensitiveFilter:
    def __init__(self, tokens: Iterable[str]) -> None:
        self._tokens: tuple[str, ...] = tuple(t.strip().lower() for t in tokens if t.strip())

    @classmethod
    def from_file(cls, path: Path) -> "SensitiveFilter":
        if not path.exists():
            return cls(DEFAULT_TOKENS)
        text = path.read_text(encoding="utf-8", errors="ignore")
        tokens = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        return cls(tokens or DEFAULT_TOKENS)

    def is_sensitive(self, path: Path) -> bool:
        s = str(path).replace("\\", "/").lower()
        return any(tok in s for tok in self._tokens)


def is_sensitive_path(path: Path, tokens: Iterable[str] = DEFAULT_TOKENS) -> bool:
    """Convenience wrapper used by tests."""
    return SensitiveFilter(tokens).is_sensitive(path)
