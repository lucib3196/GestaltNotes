import { useState, type ReactNode } from "react";
import { createCourseDetailsStore } from "./store";
import { CourseDetailsContext } from "./context";
import type { Course } from "../../../services/courses";

export function CourseDetailsProvider({
  course,
  children,
}: {
  course: Course,
  children: ReactNode;
}) {
  const [store] = useState(() => createCourseDetailsStore(course));

  return (
    <CourseDetailsContext.Provider value={store}>
      {children}
    </CourseDetailsContext.Provider>
  );
}
