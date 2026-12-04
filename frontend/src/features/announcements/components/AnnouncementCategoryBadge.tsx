import type { AnnouncementCategory } from "../../../services/announcements";

import { announcementCategoryLabel } from "../utils";

export default function AnnouncementCategoryBadge({ category }: { category?: AnnouncementCategory }) {
  return (
    <span className="rounded-full bg-accent/10 px-2.5 py-1 text-xs font-semibold text-accent">
      {announcementCategoryLabel(category)}
    </span>
  );
}
