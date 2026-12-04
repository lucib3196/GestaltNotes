import { useCallback } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { getImage } from "./api";
import type { FeedbackRead } from "./api";
import { useFeedbackQuery } from "./useFeedbackQuery";
import { ImagePreview } from "./ImagePreview";

function SavedImage({ admin, feedback, fileId, name }: { admin: boolean; feedback: string; fileId: string; name: string }) {
  const load = useCallback(async (token: string, signal: AbortSignal) => {
    const blob = await getImage(token, admin, feedback, fileId, signal);
    return new File([blob], name, { type: blob.type });
  }, [admin, feedback, fileId, name]);
  const query = useFeedbackQuery(load);
  return query.data ? <ImagePreview file={query.data} /> : <span role={query.error ? "alert" : "status"}>{query.error ?? "Loading image…"}{query.error ? <button type="button" onClick={query.refetch}>Retry image</button> : null}</span>;
}
export default function FeedbackMarkdown({ text, images = [], feedback, admin = false }: { text: string; images?: File[]; feedback?: FeedbackRead; admin?: boolean }) {
  return <div className="chat-markdown min-w-0 break-words"><ReactMarkdown remarkPlugins={[remarkGfm]} components={{
    img: ({ src, alt }) => {
      const name = src?.startsWith("feedback-image/") ? src.slice("feedback-image/".length) : null;
      const draft = images.find(file => file.name === name);
      if (draft) return <ImagePreview file={draft} />;
      const saved = feedback?.attachments.find(file => file.filename === name);
      if (saved && feedback) return <SavedImage admin={admin} feedback={feedback.id} fileId={saved.id} name={alt || saved.filename} />;
      return <span className="text-text-muted">{alt || "Image unavailable"}</span>;
    },
  }}>{text}</ReactMarkdown></div>;
}
