import type { AnnouncementCategory } from "../../services/announcements";

export function formatDate(value: string | null) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
        year: "numeric",
      });
}

export const announcementCategories: Record<AnnouncementCategory, string> = {
  general: "General update",
  feature: "New feature",
  fix: "Bug fix",
  maintenance: "Maintenance",
};

export function announcementCategoryLabel(category?: AnnouncementCategory) {
  return category ? announcementCategories[category] ?? announcementCategories.general : announcementCategories.general;
}

export const announcementImageTypes = ["image/png", "image/jpeg", "image/webp"] as const;
export const announcementImageReference = /^announcement-image\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i;
