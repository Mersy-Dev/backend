"use client";

import { useId, useState } from "react";

export default function OriginalText({ text }: { text: string }) {
  const [expanded, setExpanded] = useState(false);
  const textId = useId();

  return (
    <section className="card min-w-0 space-y-3 p-5 sm:p-6">
      <h2 className="text-lg font-bold text-slate-950">Original text</h2>
      <p
        aria-label="Submitted original text"
        className={`break-words whitespace-pre-wrap text-sm leading-6 text-slate-800 ${
          expanded ? "hidden" : "line-clamp-3"
        }`}
        id={`${textId}-preview`}
      >
        {text}
      </p>
      {expanded && (
        <div
          aria-label="Full submitted original text"
          className="max-h-96 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-800"
          id={`${textId}-full`}
          tabIndex={0}
        >
          <p className="break-words whitespace-pre-wrap">{text}</p>
        </div>
      )}
      <button
        aria-controls={expanded ? `${textId}-full` : `${textId}-preview`}
        aria-expanded={expanded}
        className="min-h-11 text-sm font-semibold text-indigo-800 underline decoration-indigo-300 underline-offset-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700"
        onClick={() => setExpanded((current) => !current)}
        type="button"
      >
        {expanded ? "Show less" : "Show full text"}
      </button>
    </section>
  );
}
