"use client";

import { useState } from "react";
import Link from "next/link";
import ClaimCard, { Spinner, statusText } from "@/components/ClaimCard";
import EmptyState from "@/components/EmptyState";
import ErrorBanner from "@/components/ErrorBanner";
import ResultsSummary, {
  type ClaimFilter,
  type ResultsSummaryCounts,
} from "@/components/ResultsSummary";
import { ClaimsSkeleton } from "@/components/Skeletons";
import type { ClaimEvidenceOut, ClaimOut, ClaimStatus } from "@/types/verification";

const PAGE_SIZE = 10;
const MAX_RETRIEVED_CLAIMS = 10;

// Dots show search progress only, never a verdict.
const dotColour: Record<ClaimStatus, string> = {
  extracted: "bg-slate-300",
  retrieving: "bg-indigo-400",
  retrieved: "bg-indigo-700",
  no_evidence: "bg-amber-500",
  failed: "bg-rose-600",
};

interface ClaimsResultsProps {
  claims: ClaimOut[];
  notCheckedCount: number;
  evidenceByClaimId: ReadonlyMap<string, ClaimEvidenceOut>;
  searchRequested: boolean;
  isProcessing: boolean;
  isLoading: boolean;
  claimsError: string | null;
  evidenceLoading: boolean;
  evidenceLoaded: boolean;
  onRetryClaims: () => void;
}

export default function ClaimsResults({
  claims,
  notCheckedCount,
  evidenceByClaimId,
  searchRequested,
  isProcessing,
  isLoading,
  claimsError,
  evidenceLoading,
  evidenceLoaded,
  onRetryClaims,
}: ClaimsResultsProps) {
  const [activeFilter, setActiveFilter] = useState<ClaimFilter>("all");
  const [page, setPage] = useState(1);
  // null: desktop shows the first claim, mobile shows the list
  const [selectedId, setSelectedId] = useState<string | null>(null);

  if (claimsError) {
    return (
      <ErrorBanner message={claimsError} onRetry={onRetryClaims} retryLabel="Retry claims" />
    );
  }
  if (isLoading || (claims.length === 0 && isProcessing)) {
    return <ClaimsSkeleton />;
  }

  const statusOf = (claim: ClaimOut): ClaimStatus =>
    evidenceByClaimId.get(claim.id)?.claim_status ?? claim.status;
  const hasSources = (claim: ClaimOut) =>
    statusOf(claim) === "retrieved" ||
    (evidenceByClaimId.get(claim.id)?.evidence.length ?? 0) > 0;
  const notSearched = (claim: ClaimOut) =>
    !searchRequested ||
    claims.indexOf(claim) >= MAX_RETRIEVED_CLAIMS ||
    statusOf(claim) === "extracted";

  const eligible = claims.slice(0, MAX_RETRIEVED_CLAIMS);

  const counts: ResultsSummaryCounts = {
    claimsFound: claims.length,
    searched: eligible.filter((claim) => statusOf(claim) !== "extracted").length,
    withSources: claims.filter(hasSources).length,
    noSources: claims.filter((claim) => statusOf(claim) === "no_evidence").length,
    notSearched: claims.filter(notSearched).length,
    notChecked: notCheckedCount,
  };

  const filtered = claims.filter((claim) => {
    if (activeFilter === "with-sources") return hasSources(claim);
    if (activeFilter === "no-sources") return statusOf(claim) === "no_evidence";
    if (activeFilter === "not-searched") return notSearched(claim);
    return true;
  });
  const pageCount = Math.ceil(filtered.length / PAGE_SIZE);
  const currentPage = Math.max(1, Math.min(page, pageCount));
  const visible = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);
  const active = visible.find((claim) => claim.id === selectedId) ?? visible[0];

  function goToPage(next: number) {
    setPage(next);
    setSelectedId(null);
  }

  function cardProps(claim: ClaimOut) {
    const claimNumber = claims.indexOf(claim) + 1;
    return {
      claim,
      claimNumber,
      claimStatus: statusOf(claim),
      evidence: evidenceByClaimId.get(claim.id)?.evidence ?? [],
      evidenceLoaded,
      evidenceLoading,
      isEligible: claimNumber <= MAX_RETRIEVED_CLAIMS,
      isProcessing,
      searchRequested,
    };
  }

  return (
    <section aria-labelledby="claims-heading" className="space-y-4">
      <ResultsSummary
        activeFilter={activeFilter}
        counts={counts}
        onFilterChange={(filter) => {
          setActiveFilter(filter);
          goToPage(1);
        }}
      />

      {searchRequested && claims.length > MAX_RETRIEVED_CLAIMS && (
        <p className="text-sm text-amber-900">
          Only the first {MAX_RETRIEVED_CLAIMS} claims are searched for evidence.
        </p>
      )}

      {claims.length === 0 ? (
        <EmptyState
          action={<Link className="btn-primary" href="/verify">Paste a factual passage</Link>}
          className="py-8"
          description="Try submitting a passage with factual statements that can be checked."
          title="No checkable factual claims were found"
        />
      ) : !active ? (
        <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-700">
          No claims match this filter.
        </p>
      ) : (
        <div className="lg:grid lg:grid-cols-[20rem_minmax(0,1fr)] lg:items-start lg:gap-6">
          <div className={selectedId ? "hidden lg:block" : ""}>
            <ul className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white">
              {visible.map((claim) => {
                const props = cardProps(claim);
                const selected = claim.id === active.id;
                return (
                  <li key={claim.id}>
                    <button
                      aria-current={selected}
                      className={`flex w-full gap-3 border-l-4 p-3 text-left focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-indigo-700 ${
                        selected ? "border-l-indigo-700 bg-indigo-50" : "border-l-transparent hover:bg-slate-50"
                      }`}
                      onClick={() => setSelectedId(claim.id)}
                      type="button"
                    >
                      <span className="w-6 shrink-0 text-sm font-bold text-slate-500">
                        {props.claimNumber}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="line-clamp-2 text-sm leading-6 text-slate-900">
                          {claim.claim_text}
                        </span>
                        <span className="mt-1 flex items-center gap-2 text-xs text-slate-600">
                          {props.claimStatus === "retrieving" ? (
                            <Spinner />
                          ) : (
                            <span aria-hidden="true" className={`size-2 rounded-full ${dotColour[props.claimStatus]}`} />
                          )}
                          {statusText(props)}
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>

            {pageCount > 1 && (
              <nav aria-label="Claims pagination" className="mt-3 flex items-center justify-between gap-2">
                <button className="btn-secondary min-h-11 px-3 text-sm" disabled={currentPage <= 1} onClick={() => goToPage(currentPage - 1)} type="button">
                  Previous
                </button>
                <p aria-live="polite" className="text-sm text-slate-700">
                  Page {currentPage} of {pageCount}
                </p>
                <button className="btn-secondary min-h-11 px-3 text-sm" disabled={currentPage >= pageCount} onClick={() => goToPage(currentPage + 1)} type="button">
                  Next
                </button>
              </nav>
            )}
          </div>

          <div className={selectedId ? "" : "hidden lg:block"}>
            <button
              className="mb-3 min-h-11 text-sm font-semibold text-indigo-800 lg:hidden"
              onClick={() => setSelectedId(null)}
              type="button"
            >
              Back to all claims
            </button>
            <ClaimCard key={active.id} {...cardProps(active)} />
          </div>
        </div>
      )}
    </section>
  );
}