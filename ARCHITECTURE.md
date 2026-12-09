# inherit — Architecture

`inherit` is a sanitized context-bundling tool. Its job is to inspect bounded source material, extract non-sensitive operational context, and emit handoff artifacts that other agents can read safely.

## Pipeline

1. **Provider collection** — an MCP server, workflow, or human creates a bounded provider snapshot.
2. **Source selection** — the operator passes one explicit JSON snapshot to `inherit-context`.
3. **Validation** — unknown fields and invalid types are rejected.
4. **Sanitization** — common sensitive values are excluded or masked recursively.
5. **Inventory generation** — validated items are indexed into machine-readable metadata.
6. **Bundle emission** — human-readable and machine-readable artifacts are written together.

## Expected outputs

| File | Purpose |
| --- | --- |
| `inherited_context.md` | Sanitized summary for human review |
| `memory_inventory.json` | Machine-readable inventory of discovered context items |

## Boundaries

- Keep the source set bounded and explicit.
- Never publish secrets, private keys, seed phrases, passphrases, or wallet identifiers.
- Prefer conservative defaults and reviewable output.
- Keep provider network access in the surrounding orchestrator; the local packager is offline by design.
- Preserve project ownership in generated bundles and documentation.
