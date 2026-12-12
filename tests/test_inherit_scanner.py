"""Tests for the inherit scanner.

Following the ARCHITECTURE.md contract in this repository
(Autonomous-Agentic-Workflows/inherit):
1. Source selection — bounded input directory
2. Inspection — read local agent/model/workflow artifacts
3. Sanitization — sensitive material masked/excluded
4. Inventory generation — memory_inventory.json
5. Bundle emission — inherited_context.md
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from inherit.classify import classify_artifact
from inherit.redact import redact_text
from inherit.scanner import (  # noqa: I001
    InheritScanResult,
    scan_root,
)
from inherit.sensitive import is_sensitive_path


# ----------------------------- classification --------------------------------

def test_classify_artifact_markdown_doc() -> None:
    assert classify_artifact(Path("foo.md")) == "doc"


def test_classify_artifact_chat_export() -> None:
    # ChatGPT-style pastes live in Downloads
    assert classify_artifact(Path("I changed you to 3.6 can you double check.md")) == "chat"


def test_classify_artifact_ps1_script() -> None:
    assert classify_artifact(Path("cleanup.ps1")) == "script"


def test_classify_artifact_bat_script() -> None:
    assert classify_artifact(Path("run.bat")) == "script"


def test_classify_artifact_python_code() -> None:
    assert classify_artifact(Path("orchestrator.py")) == "code"


def test_classify_artifact_json_data() -> None:
    assert classify_artifact(Path("agents.json")) == "data"


def test_classify_artifact_unknown() -> None:
    assert classify_artifact(Path("logo.png")) == "other"


# ----------------------------- sensitivity -----------------------------------

def test_sensitive_path_local_recovery() -> None:
    assert is_sensitive_path(Path("C:/Users/jayla/local-recovery/notes.txt"))


def test_sensitive_path_masterrecovery3() -> None:
    assert is_sensitive_path(Path("C:/Users/jayla/MasterRecovery3/x.py"))


def test_sensitive_path_wallet_recovery_wizard() -> None:
    assert is_sensitive_path(Path("C:/Users/jayla/wallet-recovery-wizard-abc/x.py"))


def test_sensitive_path_copilot_local_recovery_worktree() -> None:
    assert is_sensitive_path(Path("C:/Users/jayla/copilot-worktrees/local-recovery/x.py"))


def test_safe_path_projects() -> None:
    assert not is_sensitive_path(Path("C:/Users/jayla/Projects/inherit/README.md"))


def test_safe_path_documents() -> None:
    assert not is_sensitive_path(Path("C:/Users/jayla/Documents/hehe.md"))


# ----------------------------- redaction --------------------------------------

def test_redact_text_masks_bip39_seed() -> None:
    needle = (
        "abandon abandon abandon abandon abandon abandon abandon abandon "
        "abandon abandon abandon about"
    )
    out = redact_text(f"my seed is {needle} ok")
    assert needle not in out
    assert "[REDACTED:seed]" in out


def test_redact_text_masks_wif_mainnet_uncompressed() -> None:
    # '5...' WIF mainnet uncompressed — 51 base58 chars (regex length contract).
    needle = "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ"
    assert len(needle) == 51
    out = redact_text(f"my wif is {needle} ok")
    assert needle not in out
    assert "[REDACTED:wif]" in out


def test_redact_text_masks_wif_mainnet_compressed() -> None:
    # 'L...' WIF mainnet compressed — 52 base58 chars (regex length contract).
    needle = "L1aW4aubDFB7yfras2S9xqQKA6sQXLTdKfmJmZxWXvqbdh7WRiqa"
    assert len(needle) == 52
    out = redact_text(f"my wif is {needle} ok")
    assert needle not in out
    assert "[REDACTED:wif]" in out


def test_redact_text_masks_btc_address() -> None:
    out = redact_text("send to 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa please")
    assert "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa" not in out
    assert "[REDACTED:btc-addr]" in out


def test_redact_text_masks_eth_address() -> None:
    out = redact_text("send to 0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb0 ok")
    assert "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb0" not in out
    assert "[REDACTED:eth-addr]" in out


def test_redact_text_masks_wif() -> None:
    wif = "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ"
    out = redact_text(f"wif: {wif}")
    assert wif not in out
    assert "[REDACTED:wif]" in out


def test_redact_text_passes_normal_prose() -> None:
    txt = "Conor runs 208 Fence and Gate in Meridian, Idaho."
    assert redact_text(txt) == txt


# ----------------------------- end-to-end scan --------------------------------

def test_scan_root_writes_both_artifacts(tmp_path: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "README.md").write_text("# Test\nHello world\n", encoding="utf-8")
    (root / "orchestrator.py").write_text("print('hi')\n", encoding="utf-8")
    (root / "agents.json").write_text(json.dumps({"a": 1}), encoding="utf-8")

    out_dir = tmp_path / "ctx"
    result = scan_root(root=root, out_dir=out_dir, root_label="test-root")

    assert isinstance(result, InheritScanResult)
    assert (out_dir / "inherited_context.md").exists()
    assert (out_dir / "memory_inventory.json").exists()

    inv = json.loads((out_dir / "memory_inventory.json").read_text(encoding="utf-8"))
    assert inv["root_label"] == "test-root"
    assert inv["total_artifacts"] == 3
    paths = {row["path"] for row in inv["items"]}
    assert "README.md" in paths
    assert "orchestrator.py" in paths
    assert "agents.json" in paths


def test_scan_root_excludes_sensitive_paths(tmp_path: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    (root / "ok").mkdir()
    (root / "ok").joinpath("safe.md").write_text("safe", encoding="utf-8")
    # Create a sensitive-named subdir that the scanner must exclude.
    sensitive = root / "local-recovery"
    sensitive.mkdir()
    sensitive.joinpath("secret.md").write_text("very secret", encoding="utf-8")

    out_dir = tmp_path / "ctx"
    scan_root(root=root, out_dir=out_dir, root_label="t")

    inv = json.loads((out_dir / "memory_inventory.json").read_text(encoding="utf-8"))
    paths = {row["path"] for row in inv["items"]}
    assert any("ok/safe.md" in p for p in paths)
    assert not any("local-recovery" in p for p in paths)


def test_scan_root_redacts_inventory_text(tmp_path: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    seed = (
        "abandon abandon abandon abandon abandon abandon abandon abandon abandon "
        "abandon abandon about"
    )
    (root / "note.md").write_text(f"seed: {seed}\n", encoding="utf-8")

    out_dir = tmp_path / "ctx"
    scan_root(root=root, out_dir=out_dir, root_label="t")

    md = (out_dir / "inherited_context.md").read_text(encoding="utf-8")
    inv_text = (out_dir / "memory_inventory.json").read_text(encoding="utf-8")
    assert seed not in md
    assert seed not in inv_text


def test_scan_root_handles_binary_files(tmp_path: Path) -> None:
    """Binary files should be classified but not crash, and produce a preview only."""
    root = tmp_path / "src"
    root.mkdir()
    (root / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)

    out_dir = tmp_path / "ctx"
    # Pass empty suffixes to admit ALL files (including binaries).
    scan_root(
        root=root, out_dir=out_dir, root_label="t", suffixes=()
    )

    inv = json.loads((out_dir / "memory_inventory.json").read_text(encoding="utf-8"))
    assert inv["total_artifacts"] == 1
    assert inv["items"][0]["classification"] == "other"
    # preview_sha256 should be present (not the raw bytes)
    assert "preview_sha256" in inv["items"][0]


def test_scan_root_respects_max_size(tmp_path: Path) -> None:
    root = tmp_path / "src"
    root.mkdir()
    big = root / "big.md"
    big.write_text("x" * (3 * 1024 * 1024), encoding="utf-8")  # 3 MiB

    out_dir = tmp_path / "ctx"
    scan_root(root=root, out_dir=out_dir, root_label="t", max_preview_bytes=1024 * 1024)

    inv = json.loads((out_dir / "memory_inventory.json").read_text(encoding="utf-8"))
    big_row = next(r for r in inv["items"] if r["path"].endswith("big.md"))
    assert big_row["truncated"] is True


# ----------------------------- cli --------------------------------------------

def test_cli_main_invokes_scan(capsys, tmp_path: Path, monkeypatch) -> None:
    from inherit import cli  # noqa: I001

    src = tmp_path / "src"
    src.mkdir()
    (src / "a.md").write_text("hello", encoding="utf-8")
    out = tmp_path / "ctx"

    monkeypatch.setattr(
        "sys.argv",
        ["inherit", "scan", str(src), "--out", str(out), "--label", "t"],
    )
    rc = cli.main()
    captured = capsys.readouterr()
    assert rc == 0
    assert (out / "inherited_context.md").exists()
    assert (out / "memory_inventory.json").exists()
    assert "scanned" in captured.out.lower()
