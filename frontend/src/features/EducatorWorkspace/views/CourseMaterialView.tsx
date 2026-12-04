import { useState } from "react";
import CourseMaterials from "../../CourseDetails/materials/CourseMaterials";
import { useCourseDetailsStore } from "../../CourseDetails/state/useCourseDetailsStore";
import { useCourseMaterials } from "../../CourseDetails/hooks/useCourseMaterials";
import CourseNoteUpload from "../../CourseDetails/ui/CourseNoteUpload";
import CourseNotePreview from "../../CourseDetails/ui/CourseNotePreview";

export function CourseMaterialView() {
  const courseId = useCourseDetailsStore((state) => state.selectedCourseId);
  const materials = useCourseMaterials(courseId);
  const [showUpload, setShowUpload] = useState(false);

  return (
    <section aria-labelledby="course-notes-heading" className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 id="course-notes-heading" className="text-xl font-semibold text-text">Notes</h2>
          <p className="mt-1 text-sm text-text-muted">Review the notes uploaded to this course.</p>
        </div>
        <button
          type="button"
          aria-expanded={showUpload}
          aria-controls="course-note-upload"
          onClick={() => setShowUpload((current) => !current)}
          className="min-h-11 rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-sm font-semibold text-accent hover:bg-accent/20 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          {showUpload ? "Close upload" : "Upload notes"}
        </button>
      </header>
      <div id="course-note-upload" hidden={!showUpload}>
        <CourseNoteUpload onUploaded={materials.refetch} />
      </div>
      <div className="grid min-w-0 rounded-2xl border border-border bg-surface lg:h-[70dvh] lg:min-h-96 lg:grid-cols-[20rem_minmax(0,1fr)] lg:overflow-hidden">
        <div className="min-h-0 min-w-0 border-b border-border p-4 lg:flex lg:flex-col lg:overflow-hidden lg:border-b-0 lg:border-r">
          <CourseMaterials materials={materials} readOnly={false} />
        </div>
        <div className="min-h-0 min-w-0 p-4 sm:p-5 lg:overflow-y-auto lg:overscroll-contain">
          <EducatorNotePreview />
        </div>
      </div>
    </section>
  );
}

function EducatorNotePreview() {
  const courseId = useCourseDetailsStore((state) => state.selectedCourseId);
  const note = useCourseDetailsStore((state) => state.getSelectedNote());

  if (!note || note.course_id !== courseId) {
    return (
      <section aria-label="Note preview" className="flex min-h-64 flex-col items-center justify-center px-4 py-8 text-center">
        <h3 className="font-semibold text-text">Select a note to preview</h3>
        <p className="mt-2 max-w-sm text-sm leading-6 text-text-muted">Choose a file from the notes list to review its contents.</p>
      </section>
    );
  }

  return (
    <section aria-label="Note preview" className="min-w-0 space-y-4">
      <h3 className="wrap-break-word text-base font-semibold text-text">{note.title}</h3>
      <CourseNotePreview key={`${note.course_id}:${note.id}:${note.file_id}`} note={note} />
    </section>
  );
}
