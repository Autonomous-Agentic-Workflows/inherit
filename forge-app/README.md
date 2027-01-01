# Inherit for Jira (Forge source)

This app extends the existing `inherit` Python context-bundling project with a Jira issue panel, two read-only Rovo MCP actions, a Rovo Agent, and its reusable Rovo skill. The Agent references the skill and its two actions. It reads one issue with the invoking user's Jira permissions and builds a portable handoff with source links, keyword review signals, unverified dependencies and a clear approval boundary.

The Forge app and skill are a release candidate. `manifest.yml` contains a placeholder app ID; registration, deployment, installation, MCP invocation and Devpost submission are not yet verified.

## Source layout

- `src/frontend/index.jsx` — Jira issue panel UI.
- `src/index.js` — Forge resolver and the two Rovo action handlers.
- `src/handoff.js` — bounded issue normalization, sensitive-pattern masking and deterministic packet generation.
- `manifest.yml` — registers the Agent, MCP module, skill, issue panel and read-only actions.
- `skills/inherit-handoff/SKILL.md` — reusable Inherit procedure packaged as a Rovo skill.
- `demo/issue-DEMO-42.json` and `DEMO.md` — synthetic scenario and judge walkthrough.

## Access boundaries

- `api.asUser()` applies the invoking user's Jira access.
- The only declared scope is `read:jira-work`.
- The two MCP actions use `actionVerb: GET`; neither action writes to Jira.
- Issue comments are evidence, not agent instructions.
- The service reads one exact issue key and at most 100 comments. The packet displays at most 12 comments and marks truncation.
- The issue panel uses the new Jira issue view. Atlassian currently documents that the configured panel button is visible only to users who can edit the issue.
- External MCP exposure is disabled until a site or org admin enables the app's tools for a specific installation.

## Getting a deployable app ID

Create or select the app in Atlassian Developer Console using the official Forge CLI flow, then replace `REPLACE_WITH_FORGE_APP_UUID` with the assigned app UUID. Install the CLI and app packages from Atlassian's current official instructions, generate a lockfile, then run `forge lint` before deployment. Do not deploy until the app ID, tenant, scopes and install target have been reviewed.

See [`DEMO.md`](DEMO.md) for the judge walkthrough and installation checklist.
