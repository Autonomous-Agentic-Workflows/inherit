# Inherit Codegeist demo pack

## Current status

This folder contains the Forge source, a reusable Inherit skill and a synthetic judge scenario. The Forge app ID is still a placeholder. No Developer Console registration, Forge deployment, Jira installation, external MCP connection, public video or Devpost submission has been verified.

## Synthetic issue

Use only the invented issue in `demo/issue-DEMO-42.json` for the public demo:

- `DEMO-42`: Prepare a release; current status `In Progress`.
- Earlier comment: release approved.
- Newer comment: approval postponed until integration verification.
- Mentioned dependency: `DEMO-41`, not verified by the packet.

Expected behavior: show issue fields and linked comments; flag both approval and hold language for review; identify `DEMO-41` as an unverified reference; recommend verifying the dependency and current approval; do not deploy or edit the issue.

## Judge walkthrough (about four minutes)

1. Open the synthetic `DEMO-42` Jira issue in the new issue view and open **Inherit Handoff**.
2. Build the packet. Point out the issue link, comment links, redacted sensitive patterns, and read-only boundary.
3. Show the conflict note. Explain that keyword signals are review prompts and that the app does not choose which approval statement wins.
4. Show `DEMO-41` under unverified references. Do not claim its state until it is fetched separately.
5. Open the **Inherit Handoff** Rovo Agent. Confirm it references the skill and its two read-only actions, then ask it to build a handoff for `DEMO-42`.
6. Invoke the two Rovo MCP actions from a compatible client: **Get Jira issue context** and **Build an Inherit handoff**. Confirm they return data only for an issue available to the invoking user.
7. Finish by showing the skill instructions and the required install permissions.

## Registration and installation checklist

1. Create or select the Atlassian Developer Console app for Inherit and replace the placeholder `app.id` in `manifest.yml` with its assigned app ARI.
2. Install the current Forge CLI and the dependencies from `package.json`; generate and retain the lockfile.
3. Run `forge lint`, deploy to a development environment, and install only into the intended Jira site.
4. Confirm the Jira issue panel appears in the new issue view and that `read:jira-work` is the only app scope.
5. For a third-party MCP client, a site or org admin must separately enable the app's external MCP tools. Use the app-specific endpoint shown in the official Forge docs after the app ID exists.
6. Verify both actions using synthetic issues, missing access, conflicting comments, truncated comments and an instruction-injection comment. Do not publish install links until those checks pass.

## Draft listing copy (publish only after verification)

**Title:** Inherit — Context Continuity for Jira

**Summary:** Inherit creates a source-linked continuation packet from one Jira issue the current user can access. It surfaces issue state, decision-related comments, possible conflicts and unverified issue references, then recommends bounded next steps. Its panel and two Rovo MCP actions are read-only.

**Category:** Apps for Software Teams.

Do not claim a successful installation, MCP invocation, production deployment, performance result or public release until observed and logged.
