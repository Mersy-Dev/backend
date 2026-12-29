"use client";

import { useId, useState } from "react";
import type { ClaimOut } from "@/types/verification";

const skipReasonLabels: Record<string, string> = {
  question: "A question, not a statement of fact",
  instruction: "An instruction",
  opinion: "An opinion or subjective statement",
  first_person: "A statement about the writer, not a checkable fact",
  meta: "Text about the document itself, not a fact",
  too_short: "Too short to check",
  no_verb: "Not a complete statement",
  other: "Not a checkable claim",
};

export default function NotCheckedSection({ claims }: { claims: ClaimOut[] }) {
  const [expanded, setExpanded] = useState(false);
  const listId = useId();

  if (claims.length === 0) {
    return null;
  }

  return (
    <section className="card p-5 sm:p-6">
      <button
        aria-controls={listId}
        aria-expanded={expanded}
        className="flex min-h-11 w-full items-center justify-between gap-3 text-left font-bold text-slate-950 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700"
        onClick={() => setExpanded((current) => !current)}
        type="button"
      >
        <span>Not checked</span>
        <span className="shrink-0 text-sm font-medium text-slate-600">
          {claims.length}
        </span>
      </button>
      <ul className={expanded ? "mt-4 space-y-3" : "hidden"} id={listId}>
        {claims.map((claim) => (
          <li className="min-w-0 rounded-lg bg-slate-50 p-4" key={claim.id}>
            <p className="break-words text-sm leading-6 text-slate-900">
              {claim.claim_text}
            </p>
            <p className="mt-2 text-sm text-slate-600">
              {skipReasonLabels[claim.skip_reason ?? ""] ?? "Not a checkable claim"}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
