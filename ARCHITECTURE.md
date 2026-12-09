# inherit — Architecture

`inherit` is a sanitized context-bundling tool. Its job is to inspect bounded source material, extract non-sensitive operational context, and emit handoff artifacts that other agents can read safely.

## Pipeline

1. **Provider collection** — an MCP server, workflow, or human creates a bounded provider snapshot.
2. **Source selection** — the operator passes one explicit JSON snapshot to `inherit-context`.
3. **Validation** — unknown fields and invalid types are rejected.
4. **Sanitization** — common sensitive values are excluded or masked recursively.
5. **Inventory generation** — validated items are indexed into machine-readable metadata.
6. **Context generation** — the inventory becomes `inherited_context.md` and `memory_inventory.json`.
7. **Context-map projection** — provider context is projected into the Agent-Brain shared-map shape.
8. **Brain event projection** — the map and provider observations become deduplicated Agent-Brain events.
9. **Optional delivery** — events can be sent to `POST /api/v1/brain/events` with an environment-provided secret.

## Expected outputs

| File | Purpose |
| --- | --- |
| `inherited_context.md` | Sanitized summary for human review |
| `memory_inventory.json` | Machine-readable inventory of discovered context items |
| `context_map.json` | Agent-Brain-compatible shared context map |
| `brain_events.json` | Typed, deduplicated Agent-Brain ingestion events |

## Boundaries

- Keep the source set bounded and explicit.
- Never publish secrets, private keys, seed phrases, passphrases, or wallet identifiers.
- Prefer conservative defaults and reviewable output.
- Keep provider network access in the surrounding orchestrator; the local packager is offline by design.
- Preserve project ownership in generated bundles and documentation.
- Network publication is explicit and opt-in through `--brain-url`.
