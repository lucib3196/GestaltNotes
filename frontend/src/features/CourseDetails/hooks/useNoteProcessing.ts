import { isAxiosError } from "axios";
import { useEffect, useRef, useState } from "react";
import { useStartLectureProcessing } from "../../../hooks/processing";
import { useAuth } from "../../Auth";
import type { CourseNoteOverview } from "../../../services/courses";
import { LectureRunsAPI, ProcessingTasksAPI, type LectureProcessingStatus } from "../../../services/processing";
import { useCourseDetailsStore } from "../state";
import { activeRun, getDisplayStatus, isProcessingBusy } from "../materials/processingStatus";

export type RefreshNote = (note: CourseNoteOverview) => Promise<CourseNoteOverview>;
type PollResult = { courseId: string; noteId: string; taskId: string; processing: LectureProcessingStatus };
type PollError = Omit<PollResult, "processing"> & { message: string };

function failureMessage(cause: unknown): string {
  const detail = isAxiosError<{ detail?: unknown }>(cause) ? cause.response?.data.detail : undefined;
  return typeof detail === "string" ? detail : cause instanceof Error ? cause.message
    : "The request failed. Check the job status and try again.";
}

export function useNoteProcessing(note: CourseNoteOverview, onRefresh: RefreshNote) {
  const { user, userData } = useAuth();
  const { startProcessing, task, loading: starting } = useStartLectureProcessing();
  const setNoteProcessing = useCourseDetailsStore((state) => state.setNoteProcessing);
  const [polled, setPolled] = useState<PollResult | null>(null);
  const [pollError, setPollError] = useState<PollError | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [stopping, setStopping] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [refreshingTaskId, setRefreshingTaskId] = useState<string | null>(null);
  const actionLock = useRef(false);
  const noteRef = useRef(note);
  useEffect(() => { noteRef.current = note; }, [note]);

  const startedTask = task?.course_id === note.course_id && task.note_id === note.id ? task : null;
  const knownActive = note.processing.active_run ??
    (activeRun(note.processing.latest_run?.status) ? note.processing.latest_run : null);
  const taskId = startedTask?.task_id ?? knownActive?.celery_task_id ?? null;
  const currentPoll = polled?.courseId === note.course_id && polled.noteId === note.id &&
    polled.taskId === taskId ? polled : null;
  const processing = currentPoll?.processing ?? note.processing;
  const awaitingRun = startedTask !== null && !currentPoll &&
    processing.latest_run?.celery_task_id !== startedTask.task_id;
  const currentRun = awaitingRun ? null : processing.active_run ?? processing.latest_run;
  const refreshing = taskId !== null && refreshingTaskId === taskId;
  const requestError = pollError?.courseId === note.course_id && pollError.noteId === note.id &&
    pollError.taskId === taskId ? pollError.message : null;
  const status = getDisplayStatus(
    { ...note, processing: { ...processing, latest_run: currentRun } },
    starting, awaitingRun ? "PENDING" : currentRun?.status, refreshing,
  );
  const busy = isProcessingBusy(status);
  const canManage = userData?.roles.includes("educator") ?? false;

  async function start(operation: "extract" | "reembed") {
    const allowed = operation === "extract" ? processing.can_process : processing.can_reembed;
    if (actionLock.current || busy || !allowed || !canManage) return;
    actionLock.current = true;
    setActionError(null);
    setPollError(null);
    try { await startProcessing(note.course_id, note.id, operation); }
    catch (cause) { setActionError(failureMessage(cause)); }
    finally { actionLock.current = false; }
  }

  async function stop() {
    if (!user || !currentRun || actionLock.current || !canManage) return;
    actionLock.current = true;
    setStopping(true);
    setActionError(null);
    try {
      const token = await user.getIdToken();
      const response = await ProcessingTasksAPI.cancelRun(token, note.course_id, note.id, currentRun.id);
      if (taskId) setPolled({ courseId: note.course_id, noteId: note.id, taskId, processing: response });
      setNoteProcessing(note.id, response);
      setAttempt((value) => value + 1);
    } catch (cause) { setActionError(failureMessage(cause)); }
    finally { actionLock.current = false; setStopping(false); }
  }

  useEffect(() => {
    if (!taskId) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const controller = new AbortController();
    const courseId = note.course_id;
    const noteId = note.id;
    const pollingTaskId = taskId;
    async function poll() {
      try {
        if (!user) throw new Error("You must be signed in to check processing.");
        const token = await user.getIdToken();
        if (!active) return;
        const response = await LectureRunsAPI.getStatus(token, courseId, noteId, controller.signal);
        if (!active) return;
        setPollError(null);
        setPolled({ courseId, noteId, taskId: pollingTaskId, processing: response });
        setNoteProcessing(noteId, response);
        const run = response.latest_run;
        if (!response.active_run && run && !activeRun(run.status)) {
          setRefreshingTaskId(pollingTaskId);
          try { await onRefresh(noteRef.current); }
          catch {
            if (active) setPollError({ courseId, noteId, taskId: pollingTaskId,
              message: "Couldn’t refresh the processing result. Check again." });
          } finally { if (active) setRefreshingTaskId(null); }
          return;
        }
        timer = setTimeout(() => void poll(), 2_000);
      } catch {
        if (active) {
          setPollError({ courseId, noteId, taskId: pollingTaskId,
            message: "Couldn’t check progress. The job may still be running." });
          timer = setTimeout(() => void poll(), 4_000);
        }
      }
    }
    void poll();
    return () => { active = false; controller.abort(); clearTimeout(timer); };
  }, [taskId, note.course_id, note.id, user, onRefresh, setNoteProcessing, attempt]);

  const taskError = actionError ?? (currentRun?.status === "FAILURE"
    ? currentRun.error_message ?? "Processing failed. You can retry the job." : null);
  return {
    status, stage: currentRun?.stage, updatedAt: currentRun?.updated_at, errorMessage: taskError,
    actions: {
      canManage, busy: starting || refreshing || busy,
      stopping: stopping || status === "stopping",
      canStop: !awaitingRun && !!processing.active_run,
      canProcess: processing.can_process && !processing.has_blocks,
      canReembed: processing.can_reembed,
      failed: currentRun?.status === "FAILURE" || currentRun?.status === "REVOKED",
      requestError, taskError,
      onProcess: () => void start("extract"), onReembed: () => void start("reembed"),
      onStop: () => void stop(),
      onCheck: () => { setActionError(null); setAttempt((value) => value + 1); },
    },
  };
}
