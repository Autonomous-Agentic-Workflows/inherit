# inherit — Architecture

`inherit` is a sanitized context-bundling tool. Its job is to inspect bounded source material, extract non-sensitive operational context, and emit handoff artifacts that other agents can read safely.

## Pipeline

1. **Source selection** — the operator chooses a bounded input directory.
2. **Inspection** — the scanner reads local agent, model, or workflow artifacts.
3. **Sanitization** — sensitive material is excluded or masked.
4. **Inventory generation** — discovered items are indexed into machine-readable metadata.
5. **Bundle emission** — a human-readable context summary is written for downstream use.

## Expected outputs

| File | Purpose |
| --- | --- |
| `inherited_context.md` | Sanitized summary for human review |
| `memory_inventory.json` | Machine-readable inventory of discovered context items |

## Boundaries

- Keep the source set bounded and explicit.
- Never publish secrets, private keys, seed phrases, passphrases, or wallet identifiers.
- Prefer conservative defaults and reviewable output.
