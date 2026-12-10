import api from "../../config/api";
import type { CourseEnrollment, EnrollmentStudent, EnrollmentSummary } from "./types";

const base = "/courses";
function authHeaders(token: string) { return { Authorization: `Bearer ${token}` }; }

export class EnrollmentManagementAPI {
  static async enrollStudent(token: string, courseId: string, studentId: string): Promise<CourseEnrollment> {
    const res = await api.post<CourseEnrollment>(`${base}/${encodeURIComponent(courseId)}/enrollments/${encodeURIComponent(studentId)}`, undefined, { headers: authHeaders(token) });
    return res.data;
  }
  static async unenrollStudent(token: string, courseId: string, studentId: string): Promise<void> {
    await api.delete(`${base}/${encodeURIComponent(courseId)}/enrollments/${encodeURIComponent(studentId)}`, { headers: authHeaders(token) });
  }
  static async listStudents(token: string, courseId: string): Promise<EnrollmentStudent[]> {
    const res = await api.get<EnrollmentStudent[]>(`${base}/${encodeURIComponent(courseId)}/students`, { headers: authHeaders(token) });
    return res.data;
  }
  static async getSummary(token: string, courseId: string): Promise<EnrollmentSummary> {
    const res = await api.get<EnrollmentSummary>(`${base}/${encodeURIComponent(courseId)}/summary`, { headers: authHeaders(token) });
    return res.data;
  }
}
