import { useState, type ChangeEvent, type FormEvent } from "react";
import {
  Dialog,
  DialogPanel,
  DialogTitle,
  Description,
} from "@headlessui/react";
import { FiImage, FiLink, FiX } from "react-icons/fi";
import type {
  Announcement,
  AnnouncementCreate,
  AnnouncementCategory,
} from "../../../services/announcements";
import { useAnnouncementActions } from "../hooks";
import AnnouncementPreview from "./AnnouncementPreview";
import { announcementCategories, announcementImageTypes } from "../utils";
interface Props {
  announcement: Announcement | null;
  onClose: () => void;
  onSaved: (announcement: Announcement) => void;
}
const inputClass =
  "mt-2 w-full rounded-xl border border-border bg-bg px-4 py-3 text-sm text-text outline-none focus:border-accent focus:ring-1 focus:ring-accent disabled:opacity-60";

const maxMessageLength = 5000;
const maxImageSize = 5 * 1024 * 1024;
const escapeMarkdownLabel = (label: string) => label.replace(/[\\[\]]/g, "\\$&").replace(/[\r\n]+/g, " ");

function appendMarkdown(message: string, markdown: string) {
  return [message.trimEnd(), markdown].filter(Boolean).join("\n\n");
}

export default function AnnouncementEditor({
  announcement,
  onClose,
  onSaved,
}: Props) {
  const [title, setTitle] = useState(announcement?.title ?? "");
  const [message, setMessage] = useState(announcement?.message ?? "");
  const [version, setVersion] = useState(announcement?.version ?? "");
  const [category, setCategory] = useState<AnnouncementCategory>(announcement?.category ?? "general");
  const [saving, setSaving] = useState(false);
  const [pendingImages, setPendingImages] = useState<Record<string, File>>({});
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkLabel, setLinkLabel] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const { create, update, uploadImage, pending, error } = useAnnouncementActions();
  const [validationError, setValidationError] = useState<string | null>(null);
  const dirty =
    title !== (announcement?.title ?? "") ||
    message !== (announcement?.message ?? "") ||
    version !== (announcement?.version ?? "") ||
    category !== (announcement?.category ?? "general");
  function insertLink() {
    if (!linkLabel.trim()) {
      setValidationError("Add a label for the link.");
      return;
    }
    let url: URL;
    try {
      url = new URL(linkUrl.trim());
      if (!["https:", "http:"].includes(url.protocol) || url.username || url.password) {
        throw new Error("Invalid link");
      }
    } catch {
      setValidationError("Enter a complete http:// or https:// address without credentials.");
      return;
    }
    const next = appendMarkdown(message, `[${escapeMarkdownLabel(linkLabel.trim())}](<${url.href}>)`);
    if (next.length > maxMessageLength) {
      setValidationError("This link would make the message longer than 5,000 characters.");
      return;
    }
    setMessage(next);
    setLinkLabel("");
    setLinkUrl("");
    setLinkOpen(false);
    setValidationError(null);
  }
  function insertImage(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !announcement || saving || pending) return;
    if (!announcementImageTypes.some((type) => type === file.type) || !file.size || file.size > maxImageSize) {
      setValidationError("Choose a PNG, JPEG, or WebP image no larger than 5 MB.");
      return;
    }
    const label = escapeMarkdownLabel(file.name.replace(/\.[^.]+$/, "").slice(0, 80)) || "Announcement image";
    const id = crypto.randomUUID();
    const next = appendMarkdown(message, `![${label}](announcement-image/${id})`);
    if (next.length > maxMessageLength) {
      setValidationError("This image would make the message longer than 5,000 characters.");
      return;
    }
    setValidationError(null);
    setPendingImages((previous) => ({ ...previous, [id]: file }));
    setMessage(next);
  }
  function close() {
    if (!saving && !pending && (!dirty || window.confirm("Discard your unsaved changes?")))
      onClose();
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    if (saving || pending) return;
    const data: AnnouncementCreate = {
      title: title.trim(),
      message: message.trim(),
      version: version.trim(),
      category,
    };
    if (!data.title || !data.message || !data.version) {
      setValidationError("Add a title, message, and version before saving.");
      return;
    }
    setValidationError(null);
    setSaving(true);
    try {
      if (announcement) {
        for (const [localId, file] of Object.entries(pendingImages)) {
          const reference = `announcement-image/${localId}`;
          if (!data.message.includes(reference)) continue;
          const attachment = await uploadImage(announcement.id, file);
          data.message = data.message.replaceAll(reference, `announcement-image/${attachment.file_id}`);
          // Keep successful uploads on the draft so a failed save can be retried
          // without uploading those bytes again.
          setMessage(data.message);
        }
      }
      const saved = announcement
        ? await update(announcement.id, data)
        : await create(data);
      onSaved(saved);
    } catch {
      /* The action hook exposes the error below. */
    } finally {
      setSaving(false);
    }
  }
  return (
    <Dialog open onClose={close} className="relative z-50">
      <div
        className="fixed inset-0 bg-black/65 backdrop-blur-sm"
        aria-hidden="true"
      />
      <div className="fixed inset-0 overflow-y-auto p-3 sm:p-8">
        <div className="flex min-h-full items-center justify-center">
          <DialogPanel className="w-full max-w-5xl rounded-2xl border border-border bg-surface-strong p-5 shadow-soft sm:p-8">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-widest text-accent">
                  Announcement studio
                </p>
                <DialogTitle className="mt-2 text-2xl font-semibold">
                  {announcement ? "Edit announcement" : "Create announcement"}
                </DialogTitle>
                <Description className="mt-2 text-sm text-text-muted">
                  {announcement?.published
                    ? "Changes will update the announcement users already see."
                    : "Save a draft, review your audience, then publish when you’re ready."}
                </Description>
              </div>
              <button
                type="button"
                onClick={close}
                disabled={saving || pending}
                aria-label="Close editor"
                className="rounded-lg p-2 text-text-muted hover:bg-surface-muted focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
              >
                <FiX size={22} />
              </button>
            </div>
            <form onSubmit={save} className="mt-7">
              <div className="grid gap-7 md:grid-cols-2">
                <fieldset disabled={saving || pending} className="min-w-0 space-y-5">
                  <label className="block text-sm font-medium">
                    Title
                    <input
                      autoFocus
                      required
                      maxLength={150}
                      value={title}
                      onChange={(event) => setTitle(event.target.value)}
                      placeholder="What’s new in Gestalt Notes?"
                      className={inputClass}
                    />
                    <span className="mt-1 block text-right text-xs text-text-soft">
                      {title.length}/150
                    </span>
                  </label>
                  <label className="block text-sm font-medium">
                    App version
                    <input
                      required
                      maxLength={50}
                      value={version}
                      onChange={(event) => setVersion(event.target.value)}
                      placeholder="e.g. 1.2.0"
                      className={inputClass}
                    />
                  </label>

                  <label className="block text-sm font-medium">
                    Category
                    <select
                      value={category}
                      onChange={(event) => setCategory(event.target.value as AnnouncementCategory)}
                      className={inputClass}
                    >
                      {Object.entries(announcementCategories).map(([id, label]) => (
                        <option key={id} value={id}>{label}</option>
                      ))}
                    </select>
                  </label>

                  <label className="block text-sm font-medium">
                    Message
                    <textarea
                      required
                      maxLength={maxMessageLength}
                      rows={8}
                      value={message}
                      onChange={(event) => setMessage(event.target.value)}
                      placeholder="Tell your users what changed and why it matters…"
                      className={`${inputClass} resize-y leading-6`}
                    />
                  </label>
                  <p className="text-xs text-text-soft">
                    Markdown supported: headings, **bold**, lists, links, and tables.
                    Inserted images and links appear in the preview.
                  </p>
                  <div className="flex flex-wrap items-center gap-2">
                    {announcement && (
                      <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-border px-3 py-2 text-xs font-semibold focus-within:ring-2 focus-within:ring-accent hover:bg-surface-muted">
                        <FiImage aria-hidden="true" /> Add image
                        <input
                          type="file"
                          aria-label="Add announcement image"
                          accept={announcementImageTypes.join(",")}
                          onChange={(event) => void insertImage(event)}
                          className="sr-only"
                        />
                      </label>
                    )}
                    <button
                      type="button"
                      aria-expanded={linkOpen}
                      onClick={() => setLinkOpen((previous) => !previous)}
                      className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-xs font-semibold hover:bg-surface-muted"
                    >
                      <FiLink aria-hidden="true" /> Add link
                    </button>
                  </div>
                  {!announcement && (
                    <p className="text-xs text-text-soft">Save a draft first, then reopen it to upload images.</p>
                  )}
                  {linkOpen && (
                    <div className="space-y-3 rounded-xl border border-border p-3">
                      <label className="block text-xs font-medium">
                        Link label
                        <input className={inputClass} value={linkLabel} onChange={(event) => setLinkLabel(event.target.value)} maxLength={120} placeholder="Watch the demo" />
                      </label>
                      <label className="block text-xs font-medium">
                        Website or video URL
                        <input className={inputClass} inputMode="url" value={linkUrl} onChange={(event) => setLinkUrl(event.target.value)} placeholder="https://…" />
                      </label>
                      <button
                        type="button"
                        onClick={insertLink}
                        className="rounded-lg bg-accent px-3 py-2 text-xs font-semibold text-bg"
                      >
                        Insert link
                      </button>
                    </div>
                  )}
                  <span className="mt-1 block text-right text-xs text-text-soft">
                    {message.length}/5,000
                  </span>
                </fieldset>
                <AnnouncementPreview
                  announcementId={announcement?.id}
                  pendingImages={pendingImages}
                  title={title}
                  message={message}
                  version={version}
                  category={category}
                />
              </div>
              {(error || validationError) && (
                <p
                  role="alert"
                  className="mt-5 rounded-xl border border-red-400/30 bg-red-400/10 px-4 py-3 text-sm text-red-300"
                >
                  {validationError || error?.message}
                </p>
              )}
              <div className="mt-7 flex flex-wrap justify-end gap-3 border-t border-border pt-5">
                <button
                  type="button"
                  onClick={close}
                  disabled={saving || pending}
                  className="rounded-xl border border-border px-5 py-2.5 text-sm font-medium disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving || pending || Boolean(announcement && !dirty)}
                  className="rounded-xl bg-accent px-5 py-2.5 text-sm font-semibold text-bg hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {saving || pending
                    ? "Saving…"
                    : announcement
                      ? "Save changes"
                      : "Save draft"}
                </button>
              </div>
            </form>
          </DialogPanel>
        </div>
      </div>
    </Dialog>
  );
}
