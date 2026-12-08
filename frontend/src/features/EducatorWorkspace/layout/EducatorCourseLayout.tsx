import { Link, Outlet, useParams, useSearchParams } from "react-router-dom";
import { useGetCourse } from "../../../hooks/courses";
import CourseHeader from "../../CourseDetails/ui/CourseHeader";
import { CourseDetailsProvider } from "../../CourseDetails/state";
import EnrollmentView from "../views/EnrollmentView";
import { CourseMaterialView } from "../views/CourseMaterialView";

const views = [
  { value: "notes", label: "Notes" },
  { value: "students", label: "Students" },
] as const;

export default function EducatorCourseLayout() {
  const { courseId } = useParams();
  const { course, loading, error } = useGetCourse(courseId);
  const [searchParams, setSearchParams] = useSearchParams();
  const view = searchParams.get("view") === "students" ? "students" : "notes";

  function changeView(nextView: "notes" | "students") {
    setSearchParams((current) => {
      const next = new URLSearchParams(current);
      if (nextView === "notes") next.delete("view");
      else next.set("view", nextView);
      return next;
    });
  }

  if (loading) return <p role="status">Loading course…</p>;
  if (error) return <p role="alert">{error.message}</p>;
  if (!course || !courseId) return <p>Course not found.</p>;

  return (
    <CourseDetailsProvider key={courseId} course={course}>
      <section aria-label="Educator course" className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8 sm:px-6">
        <Link
          to="/educator/courses"
          className="inline-flex rounded text-sm text-text-muted hover:text-text focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
        >
          ← My courses
        </Link>
        <CourseHeader readOnly={false} />
        <div role="group" aria-label="Course view" className="flex gap-2 border-b border-border pb-3">
          {views.map((item) => (
            <button
              key={item.value}
              type="button"
              aria-pressed={view === item.value}
              aria-controls="educator-course-view"
              onClick={() => changeView(item.value)}
              className={`min-h-11 rounded-lg px-5 py-2 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
                view === item.value
                  ? "bg-accent/10 text-accent"
                  : "text-text-muted hover:bg-surface-muted hover:text-text"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div id="educator-course-view" key={`${courseId}:${view}`}>
          {view === "students" ? <EnrollmentView /> : <CourseMaterialView />}
        </div>
        <Outlet />
      </section>
    </CourseDetailsProvider>
  );
}
