# inherit

`inherit` builds sanitized context bundles from local agent and model artifacts so autonomous workflow tools can resume with useful memory without exposing sensitive source material. It is part of the [Autonomous Agentic Workflows](https://github.com/Autonomous-Agentic-Workflows) organization.

Created and maintained by **Conor Gold ([@conor-ops](https://github.com/conor-ops))**. See [CREDITS.md](CREDITS.md).

## Purpose

The project is intended to:

- scan selected local agent, model, and workflow artifacts;
- extract non-sensitive operational context;
- produce a portable `inherited_context.md` summary; and
- emit a `memory_inventory.json` index that downstream agents can inspect.

Use it for context handoff, audit preparation, and cross-agent continuity. Do not use it to publish secrets or private recovery material.

## Setup

Clone the repository and enter the workspace:

```powershell
git clone https://github.com/Autonomous-Agentic-Workflows/inherit.git
cd inherit
```

The local runner uses only the Python standard library:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install --editable .
```

## Usage examples

The local workflow is:

1. copy `providers.example.json` to a file outside version control, such as `$HOME\provider-context.json`;
2. populate it with bounded metadata collected from the providers in the current task;
3. run `inherit-context` against that snapshot; and
4. review the generated `inherited_context.md` and `memory_inventory.json` before sharing them.

```powershell
inherit-context $HOME\provider-context.json --output-dir .
```

The command rejects unknown fields, recursively redacts common email, URL, identifier, token, and secret patterns, and writes both output files only after the complete input has been validated. It does not read outside the explicitly supplied snapshot and does not contact external providers.

Review commands:

```powershell
Get-Content inherited_context.md
Get-Content memory_inventory.json
python -m unittest discover -s tests -v
```

## Outputs

- `inherited_context.md` - human-readable sanitized context summary.
- `memory_inventory.json` - validated provider inventory.
- `sources` in `memory_inventory.json` - source records collected through provider connectors and directly through providers.
- `context_map.json` - Agent-Brain-compatible shared context map.
- `brain_events.json` - typed events ready for Agent-Brain ingestion.

## Connect the pipeline to Agent-Brain

The local command always writes the complete chain:

```text
provider snapshot -> inherited context -> context map -> Agent-Brain events
```

Declare connector-backed sources in the optional top-level `connectors` array and provider-native sources in each provider's optional `sources` array. The generated inventory unifies both forms with an explicit `channel`, provider, status, and sanitized summary; the context map and brain event include those sources for downstream consumers.

Only providers and connectors verified by the operator should appear in a snapshot. Add Claude, ChatGPT, Codex, Grok, Gemini, Google Workspace, AGY, gcloud, VS Code, or any other source only after collecting its actual authenticated metadata; the packager does not create placeholder connections or claim to authenticate to external services.

To keep setup offline and safe, ingestion is opt-in. Start or deploy Agent-Brain, set its secret in the environment, then publish the generated events:

```powershell
$env:BRAIN_AGENT_SECRET = Read-Host "Agent-Brain secret"
inherit-context $HOME\provider-context.json --output-dir . --brain-url http://127.0.0.1:8000
Remove-Item Env:BRAIN_AGENT_SECRET
```

Use `--brain-secret-env <NAME>` when the secret is stored under a different environment variable. The secret is never accepted on the command line or written into any generated artifact. Local outputs are still written if remote delivery fails, and the command returns a failure so orchestrators do not mistake partial delivery for success.

## Contributing

- Keep scanners conservative and opt-in; avoid broad filesystem collection by default.
- Never commit raw secrets, private keys, seed phrases, passphrases, API tokens, account identifiers, emails, or full wallet/address identifiers.
- Document new inputs, outputs, and sanitization behavior in this README when behavior changes.
- Keep examples generic and safe to run from a clean checkout.

For related tooling, see [Autonomous Agentic Workflows](https://github.com/Autonomous-Agentic-Workflows).

## Repository hardening quick reference

### Architecture overview
See `ARCHITECTURE.md` for the context-bundle pipeline and sanitization boundaries. This repository extracts non-sensitive operational context and publishes it as portable handoff material.

### Setup instructions
1. Clone the repository.
2. Create a virtual environment if you add or run scripts locally.
3. Install dependencies from the repository manifest before executing any future tooling.

### How to run orchestrators
- Use `inherit-context <snapshot.json> --output-dir <directory>` to package provider metadata.
- The optional provider-specific collection step belongs in the caller's MCP or workflow environment; this repository deliberately owns only bounded, sanitized packaging.

### Configuration guide
- The primary outputs are `inherited_context.md` and `memory_inventory.json`.
- Use the strict schema in `providers.example.json`.
- Keep source snapshots private and review sanitized output before promotion.
- `context_map.json` uses Agent-Brain's shared-map shape.
- `brain_events.json` uses the Agent-Brain event-ingestion contract.
- Pass `--brain-url` only when live delivery is desired.

### Security considerations
- Do not include secrets, tokens, keys, account identifiers, or full wallet identifiers in bundles.
- Keep the scanner conservative and opt-in; avoid broad filesystem collection by default.
- Unknown input fields are rejected rather than silently copied into generated outputs.
- External provider credentials are never stored in this repository.
