import { Link, Outlet, useParams } from "react-router-dom";
import { useGetCourse } from "../../../hooks/courses";
import CourseHeader from "../../CourseDetails/ui/CourseHeader";
import { CourseDetailsProvider } from "../../CourseDetails/state";
import EnrollmentView from "../views/EnrollmentView";
import { useState } from "react";
import { CourseMaterialView } from "../views/CourseMaterialView";

type Mode = "enrollments" | "courseMaterials";
const Modes: Mode[] = ["enrollments", "courseMaterials"];
export default function EducatorCourseLayout() {
  const { courseId } = useParams();
  const { course, loading, error } = useGetCourse(courseId);
  const [mode, setMode] = useState<Mode>("courseMaterials");

  if (loading) return <p role="status">Loading course…</p>;
  if (error) return <p role="alert">{error.message}</p>;
  if (!course || !courseId) return <p>Course not found.</p>;

  return (
    <CourseDetailsProvider key={courseId} course={course}>
      <main className="mx-auto w-full max-w-6xl space-y-8 px-4 py-8">
        <Link to="/educator/courses">← My courses</Link>
        <CourseHeader readOnly={false} />
        {Modes.map((v) => (
          <div onClick={() => setMode(v)}>{v}</div>
        ))}
        {mode === "enrollments" && <EnrollmentView />}
        {mode === "courseMaterials" && <CourseMaterialView />}

        <Outlet />
      </main>
    </CourseDetailsProvider>
  );
}
