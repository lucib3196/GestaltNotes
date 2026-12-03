import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../Auth";
import {
  EnrollmentManagementAPI,
  type EnrollmentStudent,
  type EnrollmentSummary,
} from "../../services/enrollments";

export function useLoadEnrollments(courseId: string | undefined) {
  const { user } = useAuth();
  const [summary, setSummary] = useState<EnrollmentSummary | null>(null);
  const [students, setStudents] = useState<EnrollmentStudent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const requestId = useRef(0);
  const loadEnrollment = useCallback(async () => {
    const request = ++requestId.current;
    if (!user || !courseId) {
      setSummary(null);
      setStudents([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);

    try {
      const token = await user.getIdToken();
      const [nextSummary, nextStudents] = await Promise.all([
        EnrollmentManagementAPI.getSummary(token, courseId),
        EnrollmentManagementAPI.listStudents(token, courseId),
      ]);
      if (request === requestId.current) {
        setSummary(nextSummary);
        setStudents(nextStudents);
      }
    } catch (err) {
      if (request === requestId.current)
        setError(
          err instanceof Error ? err : new Error("Unable to load enrollment."),
        );
    } finally {
      if (request === requestId.current) setLoading(false);
    }
  }, [courseId]);

  useEffect(() => {
    let active = true;
    queueMicrotask(() => {
      if (active) void loadEnrollment();
    });
    return () => {
      active = false;
      requestId.current += 1;
    };
  }, [loadEnrollment]);

  return { summary, students, loading, error, loadEnrollment };
}
