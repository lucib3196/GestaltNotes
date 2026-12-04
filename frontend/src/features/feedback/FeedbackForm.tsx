import { ImagePreview } from "./ImagePreview";
import { useRef, useState } from "react";
import type { ClipboardEvent, FormEvent } from "react";
import { useAuth } from "../Auth";
import { categories, submitFeedback } from "./api";
import type { Category } from "./api";
import { feedbackError } from "./useFeedbackQuery";

import FeedbackMarkdown from "./FeedbackMarkdown";
const categoryDescriptions: Record<Category, string> = {
  bug: "Something is broken or behaves incorrectly, such as rendering problems, errors, or incorrect actions.",
  feature_request: "Suggest something useful to add or improve, or share what you like and want expanded.",
  ai_response: "Report AI behavior or responses that do not meet expectations.",
  usability: "Report something confusing or difficult that prevents you from using the app effectively.",
  other: "Share feedback that does not fit the categories above.",
};
const imageTypes = new Set(["image/png", "image/jpeg", "image/webp"]);
export default function FeedbackForm({
  onSubmitted,
}: {
  onSubmitted: () => void;
}) {
  const { user } = useAuth();
  const [category, setCategory] = useState<Category>("other");
  const [description, setDescription] = useState("");
  const [preview, setPreview] = useState(false);
  const editor = useRef<HTMLTextAreaElement>(null);
  const [followUp, setFollowUp] = useState(false);
  const [images, setImages] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false);
  function addImages(incoming: File[]) {
    if (
      incoming.some(
        (file) =>
          !imageTypes.has(file.type) ||
          file.size === 0 ||
          file.size > 5 * 1024 * 1024,
      )
    ) {
      setError("Use PNG, JPEG, or WebP images up to 5 MB each.");
      return;
    }
    if (images.length + incoming.length > 5) {
      setError("Attach up to 5 images.");
      return;
    }
    setError(null);
    const named = incoming.map(file => new File([file], `${crypto.randomUUID()}.${file.type.split("/")[1]}`, { type: file.type }));
    const start = editor.current?.selectionStart ?? description.length;
    const end = editor.current?.selectionEnd ?? start;
    const markdown = named.map(file => `\n![Screenshot](feedback-image/${file.name})\n`).join("");
    setDescription(previous => previous.slice(0, start) + markdown + previous.slice(end));
    setImages(previous => [...previous, ...named]);
  }
  function paste(event: ClipboardEvent<HTMLTextAreaElement>) {
    const files = Array.from(event.clipboardData.items).flatMap((item) => {
      if (item.kind !== "file" || !item.type.startsWith("image/")) return [];
      const file = item.getAsFile();
      return file ? [file] : [];
    });
    if (!files.length) return;
    event.preventDefault();
    addImages(files);
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!user || inFlight.current) return;
    if (!description.trim()) {
      setError("Describe your feedback first.");
      return;
    }
    inFlight.current = true;
    setPending(true);
    setError(null);
    try {
      await submitFeedback(
        await user.getIdToken(),
        category,
        description,
        followUp,
        images,
      );
      onSubmitted();
    } catch (cause) {
      setError(feedbackError(cause));
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }
  return (
    <form
      onSubmit={submit}
      className="max-w-3xl space-y-5 rounded-2xl border border-border bg-surface p-6"
    >
      <h2 className="text-xl font-semibold">Submit feedback</h2>
      <fieldset disabled={pending} className="space-y-5 disabled:opacity-60">
        <label className="block">
          Category
          <select
            aria-describedby="feedback-category-description"
            value={category}
            onChange={(event) => setCategory(event.target.value as Category)}
            className="mt-2 block w-full rounded-lg border border-border bg-surface-strong p-3"
          >
            {categories.map((item) => (
              <option key={item} value={item}>
                {item.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <p id="feedback-category-description" className="text-sm text-text-muted">{categoryDescriptions[category]}</p>
        <div className="flex gap-3" role="group" aria-label="Editor mode">
          <button type="button" className="rounded-lg border border-border px-3 py-2 aria-pressed:bg-accent aria-pressed:text-bg" aria-pressed={!preview} onClick={() => setPreview(false)}>Write Markdown</button>
          <button type="button" className="rounded-lg border border-border px-3 py-2 aria-pressed:bg-accent aria-pressed:text-bg" aria-pressed={preview} onClick={() => setPreview(true)}>Preview</button>
        </div>
        <label className={preview ? "hidden" : "block"}>
          What would you like us to know?
          <textarea
            ref={editor}
            maxLength={10000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            onPaste={paste}
            rows={6}
            className="mt-2 block w-full rounded-lg border border-border bg-surface-strong p-3"
            placeholder="Describe what happened or what could be better. Paste screenshots here."
          />
        </label>
        {preview ? <section aria-label="Feedback preview" className="min-h-40 rounded-lg border border-border p-3">{description ? <FeedbackMarkdown text={description} images={images} /> : <p>Write feedback to preview it here.</p>}</section> : null}
        <label className="block">
          Screenshots
          <input
            type="file"
            multiple
            accept="image/png,image/jpeg,image/webp"
            onChange={(event) => {
              addImages(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
            className="mt-2 block w-full"
          />
        </label>
        <p className="text-sm text-text-muted">
          Paste or select up to 5 images, 5 MB each.
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          {images.map((file, index) => (
            <div key={index} className="rounded-xl border border-border p-3">
              <ImagePreview file={file} />
              <button
                type="button"
                onClick={() =>
                  { setImages(previous => previous.filter((_, i) => i !== index));
                    setDescription(previous => previous.replaceAll(`![Screenshot](feedback-image/${file.name})`, "")); }
                }
                className="mt-2 text-sm text-accent"
              >
                Remove image {index + 1}
              </button>
            </div>
          ))}
        </div>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={followUp}
            onChange={(event) => setFollowUp(event.target.checked)}
          />
          You may contact me about this feedback
        </label>
        {error ? (
          <p role="alert" className="text-red-400">
            {error}
          </p>
        ) : null}
        <button
          disabled={pending}
          className="rounded-xl bg-accent px-5 py-3 font-semibold text-bg disabled:opacity-50"
        >
          {pending ? "Uploading images and submitting…" : "Submit feedback"}
        </button>
      </fieldset>
    </form>
  );
}
