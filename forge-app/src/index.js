import api, { route } from "@forge/api";
import Resolver from "@forge/resolver";
import { buildHandoffPacket, normalizeIssueKey, sanitizeIssue } from "./handoff.js";

const resolver = new Resolver();
const COMMENT_PAGE_SIZE = 100;

function requestedIssueKey(payload, context) {
  return normalizeIssueKey(
    payload?.issueKey
      ?? payload?.context?.jira?.issueKey
      ?? payload?.context?.issueKey
      ?? context?.issueKey,
  );
}

async function fetchIssueContext(issueKey, sourceUrlHint = "") {
  const issueResponse = await api.asUser().requestJira(
    route`/rest/api/3/issue/${issueKey}?fields=summary,status,description,issuetype,updated`,
  );
  if (!issueResponse.ok) {
    throw new Error(`Jira could not return ${issueKey} (HTTP ${issueResponse.status}). Check the issue key and your access.`);
  }
  const issue = await issueResponse.json();

  const commentsResponse = await api.asUser().requestJira(
    route`/rest/api/3/issue/${issueKey}/comment?startAt=0&maxResults=${COMMENT_PAGE_SIZE}&orderBy=-created`,
  );
  if (!commentsResponse.ok) {
    throw new Error(`Jira returned ${issueKey}, but could not return its comments (HTTP ${commentsResponse.status}).`);
  }
  const comments = await commentsResponse.json();
  return sanitizeIssue(issue, comments, sourceUrlHint);
}

async function getIssueContext(request) {
  const issueKey = requestedIssueKey(request?.payload, request?.context);
  return fetchIssueContext(
    issueKey,
    request?.context?.siteUrl
      ?? request?.context?.location
      ?? request?.payload?.context?.jira?.url
      ?? "",
  );
}

async function buildIssueHandoff(request) {
  const issueKey = requestedIssueKey(request?.payload, request?.context);
  const sourceUrlHint = request?.context?.siteUrl
    ?? request?.context?.location
    ?? request?.payload?.context?.jira?.url
    ?? "";
  const issueContext = await fetchIssueContext(issueKey, sourceUrlHint);
  return buildHandoffPacket(issueContext);
}

resolver.define("getIssueContext", getIssueContext);
resolver.define("buildHandoffPacket", buildIssueHandoff);

export const handler = resolver.getDefinitions();

// Rovo action handlers receive the action payload and Forge invocation context.
export async function getIssueContextAction(payload, context) {
  return fetchIssueContext(
    requestedIssueKey(payload, context),
    context?.siteUrl ?? context?.location ?? payload?.context?.jira?.url ?? "",
  );
}

export async function buildHandoffAction(payload, context) {
  const issueKey = requestedIssueKey(payload, context);
  const sourceUrlHint = context?.siteUrl ?? context?.location ?? payload?.context?.jira?.url ?? "";
  return buildHandoffPacket(await fetchIssueContext(issueKey, sourceUrlHint));
}
