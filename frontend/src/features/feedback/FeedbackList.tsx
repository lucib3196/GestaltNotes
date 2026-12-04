import { useCallback, useState } from "react";
import { deleteFeedback, getFeedback, getImage, listFeedback } from "./api";
import { useFeedbackQuery } from "./useFeedbackQuery";
import { ImagePreview } from "./ImagePreview";

import FeedbackMarkdown from "./FeedbackMarkdown";
import { useAuth } from "../Auth";
import { feedbackError } from "./useFeedbackQuery";
import { Dialog, DialogPanel, DialogTitle, Description } from "@headlessui/react";

function DeleteAction({ id, onDeleted }: { id: string; onDeleted: () => void }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function remove() {
    if (!user || pending) return;
    setPending(true); setError("");
    try { await deleteFeedback(await user.getIdToken(), id); onDeleted(); }
    catch (cause) { setError(feedbackError(cause)); }
    finally { setPending(false); }
  }
  return <><button className="mt-4 text-red-500" onClick={() => setOpen(true)}>Delete feedback</button>
    <Dialog open={open} onClose={() => { if (!pending) setOpen(false); }} className="relative z-50">
      <div className="fixed inset-0 bg-black/50" aria-hidden="true" />
      <div className="fixed inset-0 flex items-center justify-center p-4"><DialogPanel className="w-full max-w-md space-y-4 rounded-xl border border-border bg-bg p-6">
        <DialogTitle className="text-xl font-semibold">Delete feedback?</DialogTitle>
        <Description>This permanently deletes your feedback request and its screenshots. This cannot be undone.</Description>
        {error ? <p role="alert">{error}</p> : null}
        <div className="flex justify-end gap-4"><button autoFocus disabled={pending} onClick={() => setOpen(false)}>Cancel</button><button disabled={pending} onClick={() => void remove()} className="text-red-500">{pending ? "Deleting…" : "Delete"}</button></div>
      </DialogPanel></div>
    </Dialog>
  </>;
}
function Attachment({ admin, id, fileId, filename }: { admin: boolean; id: string; fileId: string; filename: string }) {
  const load = useCallback(async (token: string, signal: AbortSignal) => {
    const blob = await getImage(token, admin, id, fileId, signal);
    return new File([blob], filename, { type: blob.type });
  }, [admin, id, fileId, filename]);
  const query = useFeedbackQuery(load);
  return <figure className="rounded-xl border border-border p-3">{query.data ? <ImagePreview file={query.data} /> : <p role={query.error ? "alert" : "status"}>{query.error ?? "Loading image…"}</p>}{query.error ? <button onClick={query.refetch} className="text-accent">Retry</button> : null}<figcaption className="mt-2 break-all text-xs text-text-muted">{filename}</figcaption></figure>;
}
function Details({ admin, id, onDeleted }: { admin: boolean; id: string; onDeleted: () => void }) {
  const load = useCallback((token: string, signal: AbortSignal) => getFeedback(token, admin, id, signal), [admin, id]);
  const query = useFeedbackQuery(load);
  if (!query.data) return <div role={query.error ? "alert" : "status"}>{query.error ?? "Loading submission…"}{query.error ? <button onClick={query.refetch} className="ml-3 text-accent">Retry</button> : null}</div>;
  const item = query.data;
  return <article className="min-w-0 rounded-2xl border border-border bg-surface p-6">
    <h2 className="text-xl font-semibold">Feedback details</h2>
    <p className="mt-2 text-sm text-text-muted">{item.category.replaceAll("_", " ")} · {item.status.replaceAll("_", " ")}</p>
    <p className="mt-2 text-xs text-text-muted">Submitted {new Date(item.created_at).toLocaleString()}</p>
    {admin ? <p className="mt-2 break-all text-xs text-text-muted">User: {item.user_id} · Follow-up {item.allow_follow_up ? "allowed" : "not requested"}</p> : null}
    <div className="my-6"><FeedbackMarkdown text={item.description} feedback={item} admin={admin} /></div>
    {!admin ? <DeleteAction id={id} onDeleted={onDeleted} /> : null}
    <div className="grid gap-4">{item.attachments.filter(file => !item.description.includes(`feedback-image/${file.filename}`)).map(file => <Attachment key={file.id} admin={admin} id={id} fileId={file.id} filename={file.filename} />)}</div>
    {item.attachments.length === 0 ? <p className="text-sm text-text-muted">No screenshots attached.</p> : null}
  </article>;
}
export default function FeedbackList({ admin = false }: { admin?: boolean }) {
  const [offset, setOffset] = useState(0);
  const [filters, setFilters] = useState<Record<string, string>>({});
  function filter(key: string, value: string) {
    setOffset(0); setSelected(null);
    setFilters(previous => { const next = { ...previous }; if (value) next[key] = value; else delete next[key]; return next; });
  }
  const [selected, setSelected] = useState<string | null>(null);
  const load = useCallback((token: string, signal: AbortSignal) => listFeedback(token, admin, offset, signal, filters), [admin, offset, filters]);
  const query = useFeedbackQuery(load);
  const rows = query.data ?? [];
  function page(next: number) { setOffset(next); setSelected(null); }
  return <section className="space-y-5">
    <div className="flex items-center justify-between"><h2 className="text-xl font-semibold">{admin ? "User feedback" : "My feedback"}</h2><button onClick={query.refetch} disabled={query.loading} className="text-accent disabled:opacity-50">Refresh</button></div>
    {admin ? <fieldset className="flex flex-wrap items-end gap-4 rounded-xl border border-border p-4"><legend>Filter feedback</legend>
      <label>Category<select className="block bg-surface" value={filters.category ?? ""} onChange={event => filter("category", event.target.value)}><option value="">All categories</option>{["bug", "feature_request", "ai_response", "usability", "other"].map(value => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></label>
      <label>Status<select className="block bg-surface" value={filters.status ?? ""} onChange={event => filter("status", event.target.value)}><option value="">All statuses</option>{["new", "reviewed", "needs_clarification", "linked", "dismissed"].map(value => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></label>
      <label>Addressed<select className="block bg-surface" value={filters.addressed ?? ""} onChange={event => filter("addressed", event.target.value)}><option value="">All feedback</option><option value="true">Addressed</option><option value="false">Not addressed</option></select></label>
      <label>Submitted from<input className="block" type="date" value={filters.created_from?.slice(0, 10) ?? ""} onChange={event => filter("created_from", event.target.value ? `${event.target.value}T00:00:00Z` : "")} /></label>
      <label>Submitted before<input className="block" type="date" value={filters.created_before?.slice(0, 10) ?? ""} onChange={event => filter("created_before", event.target.value ? `${event.target.value}T00:00:00Z` : "")} /></label>
      <button onClick={() => { setFilters({}); page(0); }}>Clear filters</button>
      <p className="w-full text-sm text-text-muted">Addressed means reviewed, linked, or dismissed. Dates use UTC; the end date is exclusive.</p>
    </fieldset> : null}
    {query.loading ? <p role="status">Loading feedback…</p> : null}
    {query.error ? <p role="alert">{query.error}</p> : null}
    {!query.loading && !query.error && rows.length === 0 ? <p className="rounded-xl border border-dashed border-border p-8">No feedback to display.</p> : null}
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <ul className="min-w-0 space-y-3">{rows.map(item => <li key={item.id}><button onClick={() => setSelected(item.id)} aria-pressed={selected === item.id} className={`w-full rounded-xl border p-4 text-left ${selected === item.id ? "border-accent bg-accent/10" : "border-border bg-surface"}`}><span className="text-xs text-text-muted">{item.category.replaceAll("_", " ")} · {item.status.replaceAll("_", " ")}</span><p className="mt-2 line-clamp-3 whitespace-pre-wrap break-words">{item.description}</p><time className="mt-3 block text-xs text-text-muted">{new Date(item.created_at).toLocaleString()}</time></button></li>)}</ul>
      {selected ? <Details key={selected} admin={admin} id={selected} onDeleted={() => { page(0); query.refetch(); }} /> : <p className="p-6 text-text-muted">Select a submission to view its details and screenshots.</p>}
    </div>
    <nav aria-label="Feedback pages" className="flex items-center gap-4"><button disabled={offset === 0 || query.loading} onClick={() => page(Math.max(0, offset - 20))} className="rounded-lg border border-border px-4 py-2 disabled:opacity-40">Previous</button><span>Page {offset / 20 + 1}</span><button disabled={rows.length < 20 || query.loading || !!query.error} onClick={() => page(offset + 20)} className="rounded-lg border border-border px-4 py-2 disabled:opacity-40">Next</button></nav>
  </section>;
}
