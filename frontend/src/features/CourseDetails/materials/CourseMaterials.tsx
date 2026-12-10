import type { useCourseMaterials } from "../hooks/useCourseMaterials";
import { NoteOverviewBox } from "./NoteOverviewBox";
import { useCourseDetailsStore } from "../state";
import { useEffect } from "react";
import DeleteCourseMaterials from "./DeleteCourseMaterials";
type Props = {
  materials: ReturnType<typeof useCourseMaterials>;
  readOnly?: boolean;
};

export default function CourseMaterials({
  materials,
  readOnly = false,
}: Props) {
  const {
    notes,
    loading,
    error,
    refetch,
    refreshNote,
    removeDeletedMaterials,
  } = materials;
  const setNotes = useCourseDetailsStore((s) => s.setNotes);
  useEffect(() => setNotes(notes), [notes, setNotes]);

  return (
    <section
      aria-label="Course materials"
      aria-busy={loading}
      className="flex max-h-[75dvh] min-h-0 min-w-0 flex-col gap-3 overflow-hidden lg:max-h-none lg:flex-1"
    >
      <header className="flex shrink-0 items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-text">Course materials</h2>
        {!loading && !error && (
          <span className="text-sm text-text-muted">
            {notes.length} {notes.length === 1 ? "file" : "files"}
          </span>
        )}
      </header>

      {!readOnly && !loading && !error && (
        <DeleteCourseMaterials onDeleted={removeDeletedMaterials} />
      )}

      <div className="min-h-0 overflow-y-auto overscroll-contain lg:flex-1">
        {loading ? (
          <p role="status" className="text-sm text-text-muted">
            Loading materials…
          </p>
        ) : error ? (
          <div role="alert" className="rounded-xl bg-surface-muted p-4">
            <p className="text-sm text-text-muted">{error.message}</p>
            <button
              type="button"
              onClick={() => void refetch().catch(() => {})}
              className="mt-2 rounded text-sm text-accent underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              Try again
            </button>
          </div>
        ) : notes.length === 0 ? (
          <p className="rounded-xl bg-surface-muted/40 p-6 text-sm text-text-muted">
            No course materials yet.
          </p>
        ) : (
          <ul className="space-y-2">
            {notes.map((note) => (
              <li key={note.id} className="min-w-0">
                <NoteOverviewBox
                  note={note}
                  onRefresh={refreshNote}
                  readOnly={readOnly}
                />
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
