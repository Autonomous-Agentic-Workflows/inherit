"""Redaction helpers for the inherit scanner.

Pattern catalogue follows this repository's ARCHITECTURE.md boundaries:
- Never publish secrets, private keys, seed phrases, passphrases, or wallet
  identifiers.
"""
from __future__ import annotations

import re
from typing import Iterable

# BIP-39 seeds: a sequence of 12/15/18/21/24 lowercase dictionary words.
# We don't ship the full wordlist; instead we look for a long run of lower-case
# 3-8 char tokens that look like dictionary words (heuristic, conservative).
_BIP39_WORD = r"\b[a-z]{3,8}\b"
_BIP39_SEED = re.compile(
    rf"(?:{_BIP39_WORD}\s+){{11,23}}{_BIP39_WORD}",
)

# WIF: starts with 5/K/L (mainnet) or 9/c (testnet), base58, 51-52 chars.
_WIF = re.compile(r"\b[5KL9c][1-9A-HJ-NP-Za-km-z]{50,51}\b")

# Legacy P2PKH Bitcoin addresses (1...), P2SH (3...), bech32 (bc1...).
_BTC_ADDR = re.compile(r"\b(?:[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[ac-hj-np-z02-9]{11,71})\b")

# Ethereum / EVM hex addresses.
_ETH_ADDR = re.compile(r"\b0x[a-fA-F0-9]{40}\b")

# Generic "passphrase:" / "seed:" / "wif:" / "private key:" hint + content.
# Conservative — only matches obvious inline-secret phrasing.
_HINT_PATTERNS = [
    (re.compile(r"(?i)(passphrase|seed phrase|recovery phrase|mnemonic)\s*[:=]\s*([^\n\r]{8,200})"),
     "[REDACTED:seed]"),
    (re.compile(r"(?i)(wif|private key|priv(?:ate)?\s*key)\s*[:=]\s*([^\n\r]{20,80})"),
     "[REDACTED:wif]"),
]


def redact_text(text: str) -> str:
    """Apply all redaction rules to *text* and return the sanitized copy."""
    out = text
    out = _BIP39_SEED.sub("[REDACTED:seed]", out)
    out = _WIF.sub("[REDACTED:wif]", out)
    out = _BTC_ADDR.sub("[REDACTED:btc-addr]", out)
    out = _ETH_ADDR.sub("[REDACTED:eth-addr]", out)
    for pattern, replacement in _HINT_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


REDACTION_TAGS: tuple[str, ...] = (
    "[REDACTED:seed]",
    "[REDACTED:wif]",
    "[REDACTED:btc-addr]",
    "[REDACTED:eth-addr]",
)


def has_redaction_tag(text: str) -> bool:
    return any(tag in text for tag in REDACTION_TAGS)
