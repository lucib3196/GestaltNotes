import api from "../../config/api";
import type { Course } from "../courses";

export interface CourseVectorStore {
  course_id: string;
  namespace_key: string;
  collection_name: string;
  description: string | null;
  embedding_model: string;
  provider: "astra" | "postgres";
  status: "pending" | "ready" | "failed" | "archived";
}

export interface CourseChatContext {
  course: Omit<Course, "storage_prefix"> & {
    created_at: string;
    updated_at: string;
  };
  vectorstore: CourseVectorStore | null;
}



export async function getCourseChatContext(token: string): Promise<CourseChatContext[]> {
  const response = await api.get<CourseChatContext[]>("/courses/me/chat-context", {
    headers: { Authorization: `Bearer ${token}` },
  });
  return response.data;
}
