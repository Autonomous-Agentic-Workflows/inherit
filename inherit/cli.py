"""CLI entry point for the inherit scanner.

Usage:
    inherit scan <ROOT> --out <OUT_DIR> --label <LABEL>
                       [--sensitive-file <SENSITIVE_REPOS.txt>]
                       [--max-preview-bytes <N>]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable

from .scanner import scan_root
from .sensitive import DEFAULT_TOKENS, SensitiveFilter


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="inherit", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    scan_p = sub.add_parser("scan", help="Scan a bounded root directory.")
    scan_p.add_argument("root", type=Path, help="Source directory to scan.")
    scan_p.add_argument("--out", type=Path, required=True, help="Output directory.")
    scan_p.add_argument("--label", required=True, help="Label for this scan root.")
    scan_p.add_argument(
        "--sensitive-file",
        type=Path,
        default=None,
        help="Path to a SENSITIVE_REPOS.txt exclusion list (one substring per line).",
    )
    scan_p.add_argument(
        "--max-preview-bytes",
        type=int,
        default=64 * 1024,
        help="Cap on preview bytes per artifact (default 64 KiB).",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "scan":
        tokens: Iterable[str] = DEFAULT_TOKENS
        if args.sensitive_file is not None:
            tokens = SensitiveFilter.from_file(args.sensitive_file)._tokens  # noqa: SLF001
        result = scan_root(
            root=args.root,
            out_dir=args.out,
            root_label=args.label,
            sensitive_tokens=tokens,
            max_preview_bytes=args.max_preview_bytes,
        )
        print(
            f"[inherit] scanned {result.total_artifacts} artifacts under "
            f"{result.root_label} -> {args.out} "
            f"(skipped_sensitive={result.skipped_sensitive}, "
            f"redactions={sum(result.redaction_tags_seen.values())})"
        )
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
