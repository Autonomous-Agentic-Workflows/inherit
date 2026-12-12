"""inherit — sanitized context bundling for agent and model artifacts.

Implements the pipeline described in this repository's ARCHITECTURE.md:

  1. Source selection -> 2. Inspection -> 3. Sanitization
  -> 4. Inventory generation -> 5. Bundle emission.

Outputs: ``inherited_context.md`` (human-readable) and
``memory_inventory.json`` (machine-readable). Standard library only.
"""
from __future__ import annotations

__all__ = [
    "classify",
    "cli",
    "redact",
    "scanner",
    "sensitive",
]

__version__ = "0.1.0"
