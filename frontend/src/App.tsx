import { lazy, Suspense } from "react";
import AdminLayout from "./features/admin/AdminLayout";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { HomePage, MyAccount } from "./pages";
import {
  AuthPage,
  PasswordResetGuard,
  RoleRedirect,
  UnauthorizedPage,
} from "./features/Auth";
import { Navigate } from "react-router-dom";
import AppLayout from "./layout/AppLayout";
import { CourseDetails } from "./features/CourseDetails";
import StudentCourses from "./features/StudentCourses/StudentCourses";
import EducatorCourseLayout from "./features/EducatorWorkspace/layout/EducatorCourseLayout";
import ChatPage from "./features/Chat/ChatWorkspace";
import {
  AnnouncementDashboard,
  AnnouncementInbox,
} from "./features/announcements";
import EnrollmentView from "./features/EducatorWorkspace/views/EnrollmentView";
import CourseManagement from "./features/CourseManagement/CourseManagement";
const FeedbackPage = lazy(() => import("./features/feedback/FeedbackPage"));
const AdminFeedbackPage = lazy(() => import("./features/feedback/AdminFeedbackPage"));

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          {/* General roots */}
          <Route path="/" element={<HomePage />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/account" element={<MyAccount />} />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />

          <Route element={<PasswordResetGuard />}>
            <Route path="/annoucements" element={<AnnouncementInbox />} />
            <Route element={<RoleRedirect allow={["admin"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route index element={<Navigate to="announcements" replace />} />
                <Route path="announcements" element={<AnnouncementDashboard />} />
                <Route path="feedback" element={<Suspense fallback={<p role="status">Loading feedback…</p>}><AdminFeedbackPage /></Suspense>} />
              </Route>
            </Route>
            {/* Student Only Roots */}
            <Route
              element={
                <RoleRedirect allow={["admin", "educator", "student"]} />
              }
            >
              <Route path="/feedback" element={<Suspense fallback={<p role="status">Loading feedback…</p>}><FeedbackPage /></Suspense>} />
              <Route path="/chat" element={<ChatPage />} />
              {/* <Route path="/my_content" element={<MyGeneratedContentPage />} />
              <Route path="/lecture" element={<LectureNotes />} />
              <Route path="/homework" element={<HomeworkNotes />} /> */}
            </Route>

            <Route element={<RoleRedirect allow={["student"]} />}>
              <Route path="/student/courses" element={<StudentCourses />} />
              <Route
                path="/student/courses/:courseId"
                element={<CourseDetails student />}
              />
            </Route>

            <Route element={<RoleRedirect allow={["educator"]} />}>
              <Route
                path="/educator"
                element={<Navigate to="/educator/courses" replace />}
              />
              <Route path="/educator/courses" element={<CourseManagement />} />
              <Route
                path="/educator/courses/:courseId"
                element={<EducatorCourseLayout />}
              >
              </Route>
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
