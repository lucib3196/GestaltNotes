import type { AnnouncementCategory } from "../../../services/announcements";
import AnnouncementCategoryBadge from "./AnnouncementCategoryBadge";
import AnnouncementMarkdown from "./AnnouncementMarkdown";

interface Props {
  announcementId?: string;
  pendingImages?: Readonly<Record<string, File>>;
  category: AnnouncementCategory;
  title: string;
  message: string;
  version: string;
}

export default function AnnouncementPreview({
  announcementId,
  pendingImages,
  category,
  title,
  message,
  version,
}: Props) {
  return (
    <section
      aria-label="Announcement preview"
      className="min-w-0 rounded-2xl border border-border bg-bg p-6"
    >
      <p className="text-xs font-semibold uppercase tracking-widest text-text-soft">
        User preview
      </p>
      <div className="mt-7 flex items-center gap-2">
        <AnnouncementCategoryBadge category={category} />
        {version.trim() && (
          <span className="font-mono text-xs text-text-soft">
            v{version.trim()}
          </span>
        )}
      </div>
      <h3 className="mt-5 break-words text-2xl font-semibold leading-tight">
        {title.trim() || "Your announcement title"}
      </h3>
      <div className="mt-4 min-w-0 break-words text-sm leading-7">
        <AnnouncementMarkdown announcementId={announcementId} pendingImages={pendingImages} admin>
          {message.trim() || "Your message will appear here as you write."}
        </AnnouncementMarkdown>
      </div>
    </section>
  );
}
