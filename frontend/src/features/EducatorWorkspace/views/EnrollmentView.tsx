import { useState } from "react";
import { useParams } from "react-router-dom";
import { useLoadEnrollments } from "../hooks";
import type { EnrollmentStudent } from "../../../services/enrollments";

export default function EnrollmentView() {
  const { courseId } = useParams();
  const { students, loading, error, loadEnrollment } =
    useLoadEnrollments(courseId);

  return (
    <section aria-labelledby="enrollment-heading" className="space-y-5">
      <div>
        <h2 id="enrollment-heading" className="text-xl font-semibold text-text">
          Students
        </h2>
        <p className="mt-1 text-sm text-text-muted">
          Students with enrollment records in this course, including inactive enrollments.
        </p>
      </div>
      {loading ? (
        <p role="status">Loading students…</p>
      ) : error ? (
        <div
          role="alert"
          className="rounded-xl border border-border bg-surface p-5"
        >
          <p>Could not load students: {error.message}</p>
          <button
            type="button"
            onClick={() => void loadEnrollment()}
            className="mt-3 rounded text-accent underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Try again
          </button>
        </div>
      ) : (
        <EnrollmentRecords students={students} />
      )}
    </section>
  );
}

function EnrollmentRecords({ students }: { students: EnrollmentStudent[] }) {
  const [page, setPage] = useState(0);
  const pageCount = Math.ceil(students.length / 10);
  const currentPage = Math.min(page, Math.max(0, pageCount - 1));
  const visibleStudents = students.slice(
    currentPage * 10,
    currentPage * 10 + 10,
  );
  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <h3 className="font-semibold text-text">
        {students.length} {students.length === 1 ? "student" : "students"}
      </h3>
      {students.length === 0 ? (
        <p className="mt-5 text-sm text-text-muted">
          No students have enrolled in this course yet.
        </p>
      ) : (
        <>
          <ul className="mt-5 divide-y divide-border">
            {visibleStudents.map((student) => (
              <li key={student.id ?? student.email} className="py-3">
                <p className="wrap-break-word font-medium text-text">
                  {[student.first_name, student.last_name]
                    .filter(Boolean)
                    .join(" ") ||
                    student.username ||
                    student.email}
                </p>
                <p className="wrap-break-word text-sm text-text-muted">{student.email}</p>
              </li>
            ))}
          </ul>
          <nav
            aria-label="Student pages"
            className="mt-4 flex items-center justify-between gap-3"
          >
            <button
              type="button"
              disabled={currentPage === 0}
              onClick={() => setPage(currentPage - 1)}
              className="min-h-11 rounded-lg border border-border px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50"
            >
              Previous
            </button>
            <p role="status" className="text-sm text-text-muted">
              Page {currentPage + 1} of {pageCount}
            </p>
            <button
              type="button"
              disabled={currentPage >= pageCount - 1}
              onClick={() => setPage(currentPage + 1)}
              className="min-h-11 rounded-lg border border-border px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50"
            >
              Next
            </button>
          </nav>
        </>
      )}
    </div>
  );
}
