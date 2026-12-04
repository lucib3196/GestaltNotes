import { useState } from "react";
import { useAuth } from "../Auth";
import FeedbackForm from "./FeedbackForm";
import FeedbackList from "./FeedbackList";

export default function FeedbackPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<"submit" | "history">("submit");
  const [submitted, setSubmitted] = useState(false);
  return <main className="mx-auto max-w-6xl px-4 py-8" key={user?.uid}>
    <h1 className="text-3xl font-bold">Feedback</h1>
    <p className="mt-3 text-text-muted">Help us improve. Share an idea or show us what went wrong.</p>
    <div role="tablist" aria-label="Feedback" className="my-6 flex gap-3">{([ ["submit", "Submit feedback"], ["history", "My feedback"] ] as const).map(([value, label]) => <button key={value} id={`feedback-tab-${value}`} role="tab" aria-selected={tab === value} aria-controls="feedback-panel" onClick={() => setTab(value)} className={`rounded-xl px-4 py-2 ${tab === value ? "bg-accent text-bg" : "border border-border"}`}>{label}</button>)}</div>
    {submitted ? <p role="status" className="mb-5 text-accent">Thanks! Your feedback was submitted.</p> : null}
    <div id="feedback-panel" role="tabpanel" aria-labelledby={`feedback-tab-${tab}`}>{tab === "submit" ? <FeedbackForm key={user?.uid} onSubmitted={() => { setSubmitted(true); setTab("history"); }} /> : <FeedbackList key={user?.uid} />}</div>
  </main>;
}
