import React, { useState } from "react";
import ForgeReconciler, {
  Button,
  CodeBlock,
  Heading,
  Text,
  useProductContext,
} from "@forge/react";
import { invoke } from "@forge/bridge";

const App = () => {
  const context = useProductContext();
  const issueKey = context?.issue?.key ?? context?.platformContext?.issueKey ?? "";
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [packet, setPacket] = useState("");

  const createPacket = async () => {
    if (!issueKey) return;
    setLoading(true);
    setError("");
    setPacket("");
    try {
      const result = await invoke("buildHandoffPacket", { issueKey });
      if (!result || typeof result.markdown !== "string") {
        throw new Error("No handoff packet was returned.");
      }
      setPacket(result.markdown);
    } catch {
      setError("Could not build the handoff. Check your Jira access and try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <Heading as="h2">Inherit Handoff</Heading>
      <Text>
        Read-only context from this Jira issue, with evidence links and uncertainty clearly marked.
      </Text>
      <Text>{issueKey ? `Issue: ${issueKey}` : "Jira issue context is not available in this view."}</Text>
      <Button
        appearance="primary"
        isDisabled={!issueKey || loading}
        onClick={createPacket}
      >
        {loading ? "Building handoff…" : "Build source-linked handoff"}
      </Button>
      {error ? <Text>{error}</Text> : null}
      {packet ? <CodeBlock language="markdown" text={packet} showLineNumbers={false} shouldWrapLongLines /> : null}
    </>
  );
};

ForgeReconciler.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
