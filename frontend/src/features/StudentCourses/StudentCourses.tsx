import { useNavigate } from "react-router-dom";
import { useFetchMyCourses } from "../../hooks/courses";
import CourseCard from "../CourseManagement/components/CourseCard";

export default function StudentCourses() {
  const navigate = useNavigate();
  const { courses, loading, error, refetch } = useFetchMyCourses(true, true);

  return (
    <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <header>
        <h1 className="text-3xl font-bold text-text">Enrolled courses</h1>
        <p className="mt-2 text-sm text-text-muted">Choose a course to view its materials.</p>
      </header>
      {loading ? <p role="status">Loading courses…</p> : error ? (
        <div role="alert">
          <p>Could not load courses: {error.message}</p>
          <button type="button" onClick={() => void refetch().catch(() => {})} className="mt-3 text-accent underline">Try again</button>
        </div>
      ) : courses.length === 0 ? <p>You are not currently enrolled in any courses.</p> : (
        <div className="grid auto-rows-fr gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {courses.map((course) => (
            <CourseCard key={course.id} course={course} onClick={(selected) => navigate(`/student/courses/${selected.id}`)} />
          ))}
        </div>
      )}
    </main>
  );
}
