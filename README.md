# inherit

`inherit` builds sanitized context bundles from local agent and model artifacts so autonomous workflow tools can resume with useful memory without exposing sensitive source material. It is part of the [Autonomous Agentic Workflows](https://github.com/Autonomous-Agentic-Workflows) organization.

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

If scripts are added in this repository, prefer a project-local virtual environment and install dependencies from the repository's dependency manifest before running them:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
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
- `memory_inventory.json` - machine-readable inventory of discovered memory/context items.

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
- There is no bundled orchestrator yet.
- When a scanner or packager is added, run the repository's documented inheritance command from the repo root and review the generated bundle before sharing it.

### Configuration guide
- The primary outputs are `inherited_context.md` and `memory_inventory.json`.
- Keep source selection bounded and review sanitized output before promotion.

### Security considerations
- Do not include secrets, tokens, keys, account identifiers, or full wallet identifiers in bundles.
- Keep the scanner conservative and opt-in; avoid broad filesystem collection by default.
