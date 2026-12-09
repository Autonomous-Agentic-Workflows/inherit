# Inherited Context

Generated: 2026-12-09T05:29:47Z

## Ownership

Created and maintained by **Conor Gold ([@conor-ops](https://github.com/conor-ops))**.

## Scope

This bundle is generated locally from bounded provider snapshots. It excludes account identifiers, email addresses, private message contents, direct-message names, tokens, provider URLs, and raw provider payloads.

## Current work

- Provider: `github_copilot`
- Repository: `Autonomous-Agentic-Workflows/inherit`
- Default branch: `main`
- Working branch: `conor-ops-inherit-provider-context`
- Repository visibility: `private`

## Provider inventory

| Provider | Status | Inherited operational context |
|---|---|---|
| github_copilot | connected | Active coding provider for the current repository workspace |
| github | connected | Current repository metadata and branch context; Authenticated access verified |
| slack | connected | Authenticated profile access verified; 14 active conversations or channels: 3 channels and 11 direct or group conversations |
| basic_memory | connected | Default project is available; No notes, observations, or relations changed in the last 30 days |
| cloudflare | connected | Authenticated access verified; account details omitted |
| atlassian | partially_connected | Authenticated user access verified; No accessible sites or products reported |
| octopus_deploy | unavailable | Error: Invalid endpoint URL |
| composio | partially_connected | No active GitHub, Slack, Notion, Gmail, Atlassian, or Google Drive connection; Identity discovery failed because no endpoint base URL is configured |
| firecrawl | available_not_needed | Public research capability only; no private user context inherited |

## Context sources

| Provider | Ingestion path | Source | Status | Summary |
|---|---|---|---|---|
| github | connector | github-mcp-server | connected | repository: Repository metadata available through the GitHub connector |
| github | provider | github | connected | repository: Current repository metadata and branch context available through the GitHub provider |

## Handoff guidance

- Review both generated files before sharing or committing them.
- Keep source snapshots bounded and out of version control when they contain private data.
- Re-run provider discovery when connections change.
- Treat unavailable and partially connected providers as blockers, not inherited context.
