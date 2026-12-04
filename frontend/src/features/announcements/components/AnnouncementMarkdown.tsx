import { useCallback, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeMathjax from "rehype-mathjax";
import { AnnouncementManagementAPI, UserAnnouncementsAPI } from "../../../services/announcements";
import { useAnnouncementQuery } from "../hooks/useAnnouncementQuery";

import { announcementImageReference, announcementImageTypes } from "../utils";

function BlobImage({ data, alt }: { data: Blob; alt: string }) {
  const image = useRef<HTMLImageElement>(null);
  useEffect(() => {
    if (!image.current) return;
    const element = image.current;
    const objectUrl = URL.createObjectURL(data);
    element.src = objectUrl;
    return () => {
      element.removeAttribute("src");
      URL.revokeObjectURL(objectUrl);
    };
  }, [data]);
  return <img ref={image} alt={alt} className="max-h-80 max-w-full rounded-lg object-contain" />;
}

function AnnouncementImage({ announcementId, fileId, alt, admin }: {
  announcementId: string;
  fileId: string;
  alt: string;
  admin: boolean;
}) {
  const load = useCallback(async (token: string, signal: AbortSignal) => {
    const client = admin ? AnnouncementManagementAPI : UserAnnouncementsAPI;
    const blob = await client.getImage(token, announcementId, fileId, signal);
    if (!announcementImageTypes.some((type) => type === blob.type)) {
      throw new Error("Unsupported image format.");
    }
    return blob;
  }, [admin, announcementId, fileId]);
  const { data, error, refetch } = useAnnouncementQuery(load);
  if (data) return <BlobImage data={data} alt={alt} />;
  if (error) return (
    <span className="text-text-muted">
      {alt} (image unavailable){" "}
      <button type="button" className="text-accent underline" onClick={() => void refetch()}>Retry image</button>
    </span>
  );
  return <span role="status" className="text-text-muted">Loading image…</span>;
}

export default function AnnouncementMarkdown({ announcementId, admin = false, pendingImages, children }: {
  announcementId?: string;
  admin?: boolean;
  pendingImages?: Readonly<Record<string, File>>;
  children: string;
}) {
  return (
    <div className="chat-markdown min-w-0 break-words text-text">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeMathjax]}
        components={{
          img: ({ src, alt }) => {
            const fileId = src?.match(announcementImageReference)?.[1];
            const pending = fileId ? pendingImages?.[fileId] : undefined;
            if (pending) return <BlobImage data={pending} alt={alt || pending.name} />;
            if (fileId && announcementId) return (
              <AnnouncementImage
                announcementId={announcementId}
                fileId={fileId}
                alt={alt || "Announcement image"}
                admin={admin}
              />
            );
            return <span className="text-text-muted">{alt || "Image unavailable"}</span>;
          },
          a: ({ href, children: label }) => {
            if (!href) return <span>{label}</span>;
            if (/^https?:\/\//i.test(href)) return (
              <a href={href} target="_blank" rel="noopener noreferrer">{label}</a>
            );
            return <a href={href}>{label}</a>;
          },
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
