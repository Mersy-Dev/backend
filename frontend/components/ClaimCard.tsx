"use client";

import EvidenceCard from "@/components/EvidenceCard";
import { EvidenceSkeleton } from "@/components/Skeletons";
import type { ClaimOut, ClaimStatus, EvidenceSourceOut } from "@/types/verification";

interface ClaimCardProps {
  claim: ClaimOut;
  claimNumber: number;
  claimStatus: ClaimStatus;
  evidence: EvidenceSourceOut[];
  evidenceLoaded: boolean;
  evidenceLoading: boolean;
  isEligible: boolean;
  isProcessing: boolean;
  searchRequested: boolean;
}

export function Spinner() {
  return (
    <span
      aria-hidden="true"
      className="size-3 shrink-0 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-700 motion-reduce:animate-none"
    />
  );
}

export function statusText({
  claimStatus,
  evidence,
  evidenceLoaded,
  isEligible,
  isProcessing,
  searchRequested,
}: ClaimCardProps): string {
  if (!searchRequested || !isEligible) return "Not searched";
  switch (claimStatus) {
    case "retrieving":
      return "Searching...";
    case "retrieved":
      if (!evidenceLoaded) return "Sources found";
      return `${evidence.length} source${evidence.length === 1 ? "" : "s"} found`;
    case "no_evidence":
      return "No sources found";
    case "failed":
      return "Search could not be completed";
    case "extracted":
      return isProcessing ? "Waiting to be searched" : "Not searched";
  }
}

export default function ClaimCard(props: ClaimCardProps) {
  const { claim, claimNumber, claimStatus, evidence, evidenceLoading, isEligible, searchRequested } = props;
  const isBusy =
    evidence.length === 0 &&
    searchRequested &&
    isEligible &&
    (evidenceLoading || claimStatus === "retrieving");

  return (
    <article
      className="min-w-0 overflow-hidden rounded-xl border border-indigo-200 bg-white"
      id={`claim-${claimNumber}`}
    >
      <header className="space-y-3 border-b border-indigo-200 bg-indigo-50 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold text-indigo-900">Claim {claimNumber}</h3>
          <p className="flex items-center gap-2 text-sm text-slate-700">
            {claimStatus === "retrieving" && <Spinner />}
            {statusText(props)}
          </p>
        </div>
        <p className="max-w-prose break-words text-lg leading-8 text-slate-950">
          {claim.claim_text}
        </p>
        <details className="text-sm text-slate-700">
          <summary className="cursor-pointer font-semibold text-indigo-800">
            Where this came from in your text
          </summary>
          <p className="mt-2 break-words leading-6">{claim.source_sentence}</p>
          {claim.context_sentence && (
            <p className="mt-2 break-words leading-6">Context: {claim.context_sentence}</p>
          )}
        </details>
        {claim.is_checkworthy && (
          <a
            className="inline-block text-sm font-semibold text-indigo-800 underline underline-offset-2"
            href={googleScholarHref(claim.claim_text)}
            rel="noopener noreferrer"
            target="_blank"
            title="Opens Google Scholar in your browser. VerifAI does not send anything to Google."
          >
            Search this claim on Google Scholar
          </a>
        )}
      </header>

      <section aria-busy={isBusy} className="space-y-3 p-5">
        <h4 className="font-semibold text-slate-950">Evidence for claim {claimNumber}</h4>
        {isBusy ? (
          <EvidenceSkeleton />
        ) : (
          <div className="divide-y divide-slate-200">
            {evidence.map((item) => (
              <EvidenceCard evidence={item} key={item.id} />
            ))}
          </div>
        )}
        {claimStatus === "no_evidence" && (
          <p className="text-sm text-slate-700">
            No relevant sources were found. This does not mean the claim is wrong.
          </p>
        )}
        {claimStatus === "failed" && (
          <p className="text-sm text-slate-700">The search could not be completed for this claim.</p>
        )}
        {(!searchRequested || !isEligible) && (
          <p className="text-sm text-slate-700">This claim was not searched.</p>
        )}
        {evidence.length > 0 && (
          <p className="text-xs leading-5 text-slate-600">
            Topic match shows how closely a passage&apos;s wording relates to the claim. It does not
            mean the passage supports or contradicts it.
          </p>
        )}
      </section>
    </article>
  );
}

const NAME = String.raw`[\p{L}][\p{L}\p{M}'’\-]*`;
const AUTHOR_GROUP = String.raw`${NAME}(?:\s+(?:&|and)\s+${NAME})*(?:\s+et\s+al\.?)?`;
const YEAR = String.raw`(?:18|19|20|21)\d{2}[a-z]?`;
const CITATION_MARKERS = [
  new RegExp(String.raw`\(${AUTHOR_GROUP}\s*,\s*${YEAR}\)`, "giu"),
  new RegExp(String.raw`${NAME}\s+et\s+al\.?\s*\(${YEAR}\)`, "giu"),
  /\[\s*\d+(?:\s*,\s*\d+)*\s*\]/gu,
];

function googleScholarHref(claimText: string): string {
  const searchText = CITATION_MARKERS.reduce((text, marker) => text.replace(marker, " "), claimText)
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 200);
  return `https://scholar.google.com/scholar?q=${encodeURIComponent(searchText)}`;
}