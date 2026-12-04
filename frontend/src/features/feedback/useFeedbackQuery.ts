import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../Auth";
import axios from "axios";

type Loader<T> = (token: string, signal: AbortSignal) => Promise<T>;
export function feedbackError(cause: unknown): string {
  if (axios.isAxiosError(cause)) {
    const detail: unknown = cause.response?.data?.detail;
    if (typeof detail === "string") return detail;
  }
  return "Could not complete the feedback request. Please try again.";
}
export function useFeedbackQuery<T>(loader: Loader<T>) {
  const { user } = useAuth();
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<{ uid: string; loader: Loader<T>; version: number; data?: T; error?: string }>();
  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const token = await user.getIdToken();
        if (controller.signal.aborted) return;
        const data = await loader(token, controller.signal);
        if (!controller.signal.aborted) setState({ uid: user.uid, loader, version, data });
      } catch (cause) {
        if (!controller.signal.aborted) setState({ uid: user.uid, loader, version, error: feedbackError(cause) });
      }
    })();
    return () => controller.abort();
  }, [user, loader, version]);
  const current = state?.uid === user?.uid && state?.loader === loader && state.version === version ? state : undefined;
  const refetch = useCallback(() => setVersion(previous => previous + 1), []);
  return { data: current?.data, error: current?.error, loading: !!user && !current, refetch };
}
