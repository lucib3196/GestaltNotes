export interface CourseEnrollment {
  student_id: string;
  course_id: string;
  enrolled_at: string;
  active: boolean;
}

export interface EnrollmentStudent {
  id: string | null;
  first_name: string | null;
  last_name: string | null;
  username: string | null;
  email: string;
}

export interface EnrollmentSummary {
  course_id: string;
  active_students: number;
  inactive_students: number;
  total_enrollments: number;
}
