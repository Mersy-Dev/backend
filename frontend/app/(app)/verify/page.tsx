"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ApiError, submitVerification } from "@/services/api";
import {
  getFriendlyApiErrorMessage,
  isUnauthorizedApiError,
} from "@/lib/apiErrors";
import { THIRD_PARTY_SEARCH_NOTICE } from "@/lib/thirdPartySearchNotice";
import { THIRD_PARTY_REFERENCE_NOTICE } from "@/lib/thirdPartyReferenceNotice";

const subjects = [
  "Computer Science",
  "Medicine",
  "Law",
  "Engineering",
  "Social Sciences",
  "Education",
  "Other",
] as const;

function characterCount(value: string): number {
  return Array.from(value).length;
}

export default function VerifyPage() {
  const router = useRouter();
  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("");
  const [searchExternalSources, setSearchExternalSources] = useState(false);
  const [checkReferences, setCheckReferences] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<
    Readonly<Record<string, readonly string[]>>
  >({});
  const [formError, setFormError] = useState<string | null>(null);
  const [clipboardMessage, setClipboardMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const textLength = characterCount(text);
  const titleLength = characterCount(title);
  const textError =
    textLength > 0 && textLength < 20
      ? "Enter at least 20 characters."
      : textLength > 20_000
        ? "Text must be 20,000 characters or fewer."
        : null;
  const titleError =
    titleLength > 200 ? "Title must be 200 characters or fewer." : null;
  const canSubmit =
    textLength >= 20 &&
    textLength <= 20_000 &&
    titleLength <= 200 &&
    !isSubmitting;

  function clearFieldError(field: string) {
    setFieldErrors((current) => {
      if (!(field in current)) {
        return current;
      }
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  async function handlePaste() {
    setClipboardMessage(null);
    if (!navigator.clipboard?.readText) {
      setClipboardMessage(
        "Clipboard access is unavailable. Paste your text into the box manually.",
      );
      return;
    }

    try {
      const clipboardText = await navigator.clipboard.readText();
      setText(clipboardText);
      clearFieldError("text");
    } catch {
      setClipboardMessage(
        "Clipboard access was denied. Paste your text into the box manually.",
      );
    }
  }

  function handleClear() {
    setText("");
    setClipboardMessage(null);
    setFormError(null);
    clearFieldError("text");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setFieldErrors({});
    if (!canSubmit) {
      return;
    }

    setIsSubmitting(true);
    try {
      const session = await submitVerification({
        text,
        title: title.trim() || null,
        subject: subject || null,
        search_external_sources: searchExternalSources,
        check_references: checkReferences,
      });
      const hints = [
        searchExternalSources ? "search=1" : null,
        checkReferences ? "refs=1" : null,
      ].filter((hint): hint is string => hint !== null);
      const query = hints.length > 0 ? `?${hints.join("&")}` : "";
      router.push(`/results/${encodeURIComponent(session.id)}${query}`);
    } catch (error: unknown) {
      if (isUnauthorizedApiError(error)) {
        router.replace("/login");
        return;
      }
      if (error instanceof ApiError && error.kind === "validation") {
        setFieldErrors(error.fieldErrors);
        if (Object.keys(error.fieldErrors).length === 0) {
          setFormError(error.message);
        }
      } else if (error instanceof ApiError && error.kind === "rate_limit") {
        setFormError(error.message);
      } else {
        setFormError(
          getFriendlyApiErrorMessage(
            error,
            "Unable to submit your text. Please try again.",
          ),
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  const textFieldError = fieldErrors.text?.[0] ?? textError;
  const titleFieldError = fieldErrors.title?.[0] ?? titleError;
  const subjectFieldError = fieldErrors.subject?.[0];

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6">
        <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
          New verification
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">
          Verify information
        </h1>
        <p className="mt-2 text-slate-600">
          Paste academic information below to save it for verification.
        </p>
      </div>

      {formError && (
        <div
          aria-live="assertive"
          className="mb-5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          role="alert"
        >
          {formError}
        </div>
      )}
      {clipboardMessage && (
        <p
          aria-live="polite"
          className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900"
          role="status"
        >
          {clipboardMessage}
        </p>
      )}

      <form className="card space-y-6 p-5 sm:p-7" noValidate onSubmit={handleSubmit}>
        <div>
          <label className="block text-sm font-semibold text-slate-800" htmlFor="title">
            Title <span className="font-normal text-slate-500">(optional)</span>
          </label>
          <input
            aria-describedby="title-error"
            aria-invalid={Boolean(titleFieldError || fieldErrors.title)}
            autoComplete="off"
            className="form-input"
            id="title"
            maxLength={200}
            onChange={(event) => {
              setTitle(event.target.value);
              clearFieldError("title");
            }}
            value={title}
          />
          <div className="mt-1 flex justify-between gap-3 text-xs text-slate-500">
            <span className="text-rose-700" id="title-error">
              {titleFieldError}
            </span>
            <span>{titleLength}/200</span>
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-800" htmlFor="subject">
            Subject <span className="font-normal text-slate-500">(optional)</span>
          </label>
          <select
            aria-describedby={subjectFieldError ? "subject-error" : undefined}
            aria-invalid={Boolean(subjectFieldError)}
            className="form-input"
            id="subject"
            onChange={(event) => {
              setSubject(event.target.value);
              clearFieldError("subject");
            }}
            value={subject}
          >
            <option value="">Select a subject</option>
            {subjects.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
          {subjectFieldError && (
            <p className="mt-1 text-sm text-rose-700" id="subject-error">
              {subjectFieldError}
            </p>
          )}
        </div>

        <div>
          <div className="mb-2 flex items-center justify-between gap-3">
            <label className="block text-sm font-semibold text-slate-800" htmlFor="text">
              Text to verify
            </label>
            <div className="flex shrink-0 gap-2">
              <button
                className="btn-secondary min-h-9 px-3 py-1.5 text-sm"
                disabled={isSubmitting}
                onClick={handlePaste}
                type="button"
              >
                Paste
              </button>
              <button
                className="btn-secondary min-h-9 px-3 py-1.5 text-sm"
                disabled={isSubmitting || text.length === 0}
                onClick={handleClear}
                type="button"
              >
                Clear
              </button>
            </div>
          </div>
          <textarea
            aria-describedby="text-guidance text-error"
            aria-invalid={Boolean(textFieldError || fieldErrors.text)}
            className="form-input min-h-64 resize-y leading-6"
            id="text"
            onChange={(event) => {
              setText(event.target.value);
              clearFieldError("text");
            }}
            value={text}
          />
          <div className="mt-2 flex flex-wrap justify-between gap-2 text-sm">
            <p className="text-rose-700" id="text-error">
              {textFieldError}
            </p>
            <p
              className={
                textLength > 20_000
                  ? "font-medium text-rose-700"
                  : "text-slate-600"
              }
              id="text-guidance"
              aria-live="polite"
            >
              {textLength.toLocaleString()} / 20,000 characters (minimum 20)
            </p>
          </div>
          <p className="mt-3 text-sm text-slate-600">
            Pasted text is stored in your account and can be deleted at any time.
          </p>
        </div>

        <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <label className="flex min-h-11 items-start gap-3 text-sm font-semibold text-slate-800">
            <input
              checked={searchExternalSources}
              className="mt-1 size-4 shrink-0 accent-indigo-700"
              disabled={isSubmitting}
              onChange={(event) => setSearchExternalSources(event.target.checked)}
              type="checkbox"
            />
            <span>Search academic sources for evidence (optional)</span>
          </label>
          <p className="break-words text-sm leading-6 text-slate-700">
            {THIRD_PARTY_SEARCH_NOTICE}
          </p>
        </div>

        <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <label className="flex min-h-11 items-start gap-3 text-sm font-semibold text-slate-800">
            <input
              checked={checkReferences}
              className="mt-1 size-4 shrink-0 accent-indigo-700"
              disabled={isSubmitting}
              onChange={(event) => setCheckReferences(event.target.checked)}
              type="checkbox"
            />
            <span>Check the references in my text (optional)</span>
          </label>
          <p className="break-words text-sm leading-6 text-slate-700">
            {THIRD_PARTY_REFERENCE_NOTICE}
          </p>
        </div>

        <button className="btn-primary w-full sm:w-auto" disabled={!canSubmit} type="submit">
          {isSubmitting ? "Submitting…" : "Verify Information"}
        </button>
      </form>
    </div>
  );
}
