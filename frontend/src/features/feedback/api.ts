import api from "../../config/api";

export const categories = [
  "bug",
  "feature_request",
  "ai_response",
  "usability",
  "other",
] as const;
export type Category = (typeof categories)[number];
export interface FeedbackSummary {
  id: string;
  user_id: string;
  category: Category;
  description: string;
  allow_follow_up: boolean;
  status: string;
  created_at: string;
  updated_at: string;
}
export interface FeedbackRead extends FeedbackSummary {
  attachments: { id: string; filename: string; content_type: string | null }[];
}
const config = (token: string, signal?: AbortSignal) => ({
  headers: { Authorization: `Bearer ${token}` },
  signal,
});
const base = (admin: boolean) => (admin ? "/admin/feedback" : "/feedback");
export async function listFeedback(
  token: string,
  admin: boolean,
  offset: number,
  signal: AbortSignal,
  filters: Record<string, string> = {},
) {
  return (
    await api.get<FeedbackSummary[]>(base(admin), {
      ...config(token, signal),
      params: { ...filters, offset, limit: 20 },
    })
  ).data;
}
export async function getFeedback(
  token: string,
  admin: boolean,
  id: string,
  signal: AbortSignal,
) {
  return (
    await api.get<FeedbackRead>(
      `${base(admin)}/${encodeURIComponent(id)}`,
      config(token, signal),
    )
  ).data;
}
export async function getImage(
  token: string,
  admin: boolean,
  id: string,
  fileId: string,
  signal: AbortSignal,
) {
  return (
    await api.get<Blob>(
      `${base(admin)}/${encodeURIComponent(id)}/attachments/${encodeURIComponent(fileId)}`,
      { ...config(token, signal), responseType: "blob" },
    )
  ).data;
}
export async function submitFeedback(
  token: string,
  category: Category,
  description: string,
  followUp: boolean,
  images: File[],
) {
  const body = new FormData();
  body.append("category", category);
  body.append("description", description.trim());
  body.append("allow_follow_up", String(followUp));
  images.forEach((image) => body.append("images", image));
  return (
    await api.post<FeedbackRead>("/feedback/with-images", body, config(token))
  ).data;
}

export async function deleteFeedback(token: string, id: string) {
  await api.delete(`/feedback/${encodeURIComponent(id)}`, config(token));
}
