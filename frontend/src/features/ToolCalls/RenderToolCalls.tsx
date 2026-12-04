import type { Message } from "@langchain/langgraph-sdk";
import Markdown from "../../components/Markdown/MarkdownRenderer";
import { renderContent } from "../Chat/ui/messages/renderMessageContent";

import { getArtifactData } from "./artifacts";
import { resolveToolComponent } from "./resolveToolComponent";
export function RenderToolCall({ message }: { message: Message }) {
  if (message.type !== "tool") return null;

  const artifact: unknown = message.artifact;
  const data = getArtifactData(artifact);
  const entry = resolveToolComponent(message);
  const toolCompact = entry?.compact;
  const toolRender = entry && entry.render(data);

  if (message.status === "error") {
    return <div>Error</div>;
  }

  if (entry?.presentation === "context") {
    return (
      
      <details className="min-w-0 rounded-lg border border-border p-3">
        <summary className="cursor-pointer text-sm text-text-muted">
          Course sources
        </summary>
        <div className="mt-3 space-y-3">
          {/* {message.content.length > 0 ? (
            <Markdown>{renderContent(message.content)}</Markdown>
          ) : null} */}
          {toolRender}
        </div>
      </details>
    );
  }

  return (
    <div className={`flex min-w-0 flex-col`}>
      {message.content.length > 0 && (
        <div
          className={`self-start rounded-xl border border-border bg-surface text-sm text-text ${entry?.compact ? "px-3 py-2" : "px-4 py-3"}`}
        >
          <Markdown>{renderContent(message.content)}</Markdown>
          {toolCompact ? toolRender : null}
        </div>
      )}
      {!toolCompact ? toolRender : null}
    </div>
  );
}
