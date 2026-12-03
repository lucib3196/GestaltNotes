import { useState } from "react";
import { useParams } from "react-router-dom";
import { useLoadEnrollments } from "../hooks";
import type {
  EnrollmentStudent,
  EnrollmentSummary,
} from "../../../services/enrollments";


export default function EnrollmentView() {
  const { courseId } = useParams();
  const { students, summary, loading, error, loadEnrollment } =
    useLoadEnrollments(courseId);

  return (
    <section aria-labelledby="enrollment-heading" className="space-y-5">
      <div>
        <h2 id="enrollment-heading" className="text-xl font-semibold text-text">
          Enrollment
        </h2>
        <p className="mt-1 text-sm text-text-muted">
          Current enrollment records for this course.
        </p>
      </div>
      {loading ? (
        <p role="status">Loading enrollment…</p>
      ) : error ? (
        <div
          role="alert"
          className="rounded-xl border border-border bg-surface p-5"
        >
          <p>Could not load enrollment: {error.message}</p>
          <button
            type="button"
            onClick={() => void loadEnrollment()}
            className="mt-3 text-accent underline"
          >
            Try again
          </button>
        </div>
      ) : summary ? (
        <>
          <EnrollmentSummary summary={summary} />
          <EnrollmentRecords students={students} />
        </>
      ) : null}
    </section>
  );
}



function EnrollmentSummary({ summary }: { summary?: EnrollmentSummary }) {
  if (!summary) return;

  return (
    <dl className="grid gap-4 sm:grid-cols-3">
      {[
        ["Active", summary.active_students],
        ["Inactive", summary.inactive_students],
        ["Total records", summary.total_enrollments],
      ].map(([label, count]) => (
        <div
          key={label}
          className="rounded-xl border border-border bg-surface p-5"
        >
          <dt className="text-sm text-text-muted">{label}</dt>
          <dd className="mt-2 text-3xl font-semibold text-text">{count}</dd>
        </div>
      ))}
    </dl>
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
      <h3 className="font-semibold text-text">Enrolled users</h3>
      <p className="mt-1 text-sm text-text-muted">
        Includes active and inactive records.
      </p>
      {students.length === 0 ? (
        <p className="mt-5 text-sm text-text-muted">
          No enrollment records yet.
        </p>
      ) : (
        <>
          <ul className="mt-5 divide-y divide-border">
            {visibleStudents.map((student) => (
              <li key={student.id ?? student.email} className="py-3">
                <p className="font-medium text-text">
                  {[student.first_name, student.last_name]
                    .filter(Boolean)
                    .join(" ") ||
                    student.username ||
                    student.email}
                </p>
                <p className="text-sm text-text-muted">{student.email}</p>
              </li>
            ))}
          </ul>
          <nav
            aria-label="Enrollment pages"
            className="mt-4 flex items-center justify-between gap-3"
          >
            <button
              type="button"
              disabled={currentPage === 0}
              onClick={() => setPage(currentPage - 1)}
              className="rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-50"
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
              className="rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-50"
            >
              Next
            </button>
          </nav>
        </>
      )}
    </div>
  );
}