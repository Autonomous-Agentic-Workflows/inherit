# inherit

`inherit` builds sanitized context bundles from local agent and model artifacts so autonomous workflow tools can resume with useful memory without exposing sensitive source material. It is part of the [Autonomous Agentic Workflows](https://github.com/Autonomous-Agentic-Workflows) organization.

## Purpose

The project is intended to:

- scan selected local agent, model, and workflow artifacts;
- extract non-sensitive operational context;
- produce a portable `inherited_context.md` summary; and
- emit a `memory_inventory.json` index that downstream agents can inspect.

Use it for context handoff, audit preparation, and cross-agent continuity. Do not use it to publish secrets or private recovery material.

## Implementation

The `inherit` package now lives in this repository (directory `inherit/`, tests in `tests/`). It was previously implemented out-of-tree in `agent-hub/ops/inherit/`; that copy remains in agent-hub as an archive only and will be removed by a follow-up PR. This repo is the single source of truth: the package is installable as `inherit` (standard library only) and ships `SENSITIVE_REPOS.txt` as package data.

## Setup

Clone the repository and enter the workspace:

```powershell
git clone https://github.com/Autonomous-Agentic-Workflows/inherit.git
cd inherit
```

If scripts are added in this repository, prefer a project-local virtual environment and install the package (editable, with test extras) before running its tooling:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

## Usage examples

The expected workflow is:

1. choose a bounded source directory containing agent or workflow artifacts;
2. run the repository's inheritance scanner or packaging command;
3. review the generated `inherited_context.md` and `memory_inventory.json`; and
4. remove or mask any sensitive values before sharing results.

Example review commands after a context bundle is generated:

```powershell
Get-Content inherited_context.md
Get-Content memory_inventory.json
```

## Outputs

- `inherited_context.md` - human-readable sanitized context summary.
- `memory_inventory.json` - machine-readable inventory of discovered context items.

## Jira and Rovo extension (release candidate)

The `forge-app/` directory contains the planned Jira issue panel, two read-only Rovo MCP actions, a Rovo Agent linked to its skill, and a synthetic judge scenario. Registration, installation, and external MCP invocation are not yet verified; the Forge manifest still needs its registered app ID. See [`forge-app/README.md`](forge-app/README.md) and [`forge-app/DEMO.md`](forge-app/DEMO.md).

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
- There is no bundled orchestrator. The packaged CLI is `inherit`:
  `inherit scan <ROOT> --out <OUT_DIR> --label <LABEL> [--sensitive-file SENSITIVE_REPOS.txt] [--max-preview-bytes N]`
- Run it from the repo root (or anywhere — it is installed) and review the generated bundle before sharing it.

### Configuration guide
- The primary outputs are `inherited_context.md` and `memory_inventory.json`.
- Keep source selection bounded and review sanitized output before promotion.

### Security considerations
- Do not include secrets, tokens, keys, account identifiers, or full wallet identifiers in bundles.
- Keep the scanner conservative and opt-in by default.
