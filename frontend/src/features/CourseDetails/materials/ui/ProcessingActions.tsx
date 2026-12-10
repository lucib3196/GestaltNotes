import { FiRefreshCw, FiSquare } from "react-icons/fi";

type Props = {
  canManage: boolean;
  busy: boolean;
  stopping: boolean;
  canStop: boolean;
  canProcess: boolean;
  canReembed: boolean;
  failed: boolean;
  requestError: string | null;
  taskError: string | null;
  onProcess: () => void;
  onReembed: () => void;
  onStop: () => void;
  onCheck: () => void;
};

export function ProcessingActions({ canManage, busy, stopping, canStop, canProcess,
  canReembed, failed, requestError, taskError, onProcess, onReembed, onStop, onCheck }: Props) {
  const buttonClass = "inline-flex min-h-9 items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50";
  return (
    <>
      {requestError && (
        <button type="button" onClick={onCheck} className={`${buttonClass} text-accent hover:bg-accent/10`}>
          <FiRefreshCw aria-hidden="true" /> Check again
        </button>
      )}
      {canManage && canStop ? (
        <button type="button" onClick={onStop} disabled={stopping}
          className={`${buttonClass} text-red-600 hover:bg-red-500/10 dark:text-red-400`}>
          <FiSquare aria-hidden="true" /> {stopping ? "Stopping…" : "Stop job"}
        </button>
      ) : canManage && canReembed ? (
        <button type="button" onClick={onReembed} disabled={busy}
          className={`${buttonClass} bg-accent/10 text-accent enabled:hover:bg-accent/20`}>
          {failed ? "Retry embedding" : "Re-embed"}
        </button>
      ) : canManage && canProcess ? (
        <button type="button" onClick={onProcess} disabled={busy}
          className={`${buttonClass} bg-accent/10 text-accent enabled:hover:bg-accent/20`}>
          {failed ? "Retry extraction" : "Extract"}
        </button>
      ) : null}
      {(requestError || taskError) && (
        <p role="alert" className="basis-full text-xs leading-5 text-red-600 dark:text-red-400">
          {requestError || taskError}
        </p>
      )}
    </>
  );
}
