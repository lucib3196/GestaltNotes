import type { CourseNoteOverview } from "../../../services/courses";
import {
  useNoteProcessing,
  type RefreshNote,
} from "../hooks/useNoteProcessing";
import { CourseNoteCard } from "../ui/CourseNoteCard";
import { CourseNoteDetails } from "../ui/CourseNoteDetails";
import { ProcessingActions } from "./ui/ProcessingActions";
import { ProcessingBadge } from "./ui/ProcessingBadge";
import { useCourseDetailsStore } from "../state";
export function NoteOverviewBox({
  note,
  onRefresh,
  readOnly = false,
}: {
  note: CourseNoteOverview;
  onRefresh: RefreshNote;
  readOnly?: boolean;
}) {
  const processing = useNoteProcessing(note, onRefresh);
  const checkedIds = useCourseDetailsStore((s) => s.checkedNoteIds);
  const selected = useCourseDetailsStore((s) => s.selectedNoteID);
  const selectNote = useCourseDetailsStore((s) => s.selectNote);
  const toggle = useCourseDetailsStore((s) => s.toggleCheckedNote);

  const checked = checkedIds.includes(note.id);

  return (
    <CourseNoteCard selected={selected === note.id}>
      <div className="flex items-center gap-3">
        {!readOnly && <input
          type="checkbox"
          aria-label={`Select ${note.title}`}
          checked={checked}
          onChange={() => toggle(note.id)}
          className="h-4 w-4 shrink-0 cursor-pointer accent-accent focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
        />}
        <button
          type="button"
          onClick={() => selectNote(note.id)}
          aria-pressed={selected === note.id}
          className="flex min-w-0 flex-1 items-center gap-3 rounded-lg py-2 text-left focus-visible:outline-2 focus-visible:outline-accent"
        >
          <CourseNoteDetails note={note} />
        </button>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2">
        <span className="text-xs capitalize text-text-muted">
          {note.resource_type}
        </span>
        <div className="flex flex-wrap items-center justify-end gap-2">
          <ProcessingBadge status={processing.status} stage={processing.stage} />
          {processing.updatedAt && (
            <time dateTime={processing.updatedAt} className="text-xs text-text-muted"
              title={new Date(processing.updatedAt).toLocaleString()}>
              Updated {new Date(processing.updatedAt).toLocaleTimeString()}
            </time>
          )}
          <ProcessingActions {...processing.actions} />

        </div>
      </div>
    </CourseNoteCard>
  );
}
