"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import ClaimsResults from "@/components/ClaimsResults";
import EmptyState from "@/components/EmptyState";
import ErrorBanner from "@/components/ErrorBanner";
import NotCheckedSection from "@/components/NotCheckedSection";
import OriginalText from "@/components/OriginalText";
import ProcessingSteps from "@/components/ProcessingSteps";
import ReferencesResults from "@/components/ReferencesResults";
import ResultsTabs  from "@/components/ResultTabs";
import StatusBadge from "@/components/StatusBadge";
import { ClaimsSkeleton } from "@/components/Skeletons";
import { formatLocalDate } from "@/lib/dates";
import {
  getFriendlyApiErrorMessage,
  isUnauthorizedApiError,
} from "@/lib/apiErrors";
import { deleteSession } from "@/services/api";
import useResultsData from "@/hooks/useResultsData";

export default function ResultsPage() {
  return (
    <Suspense
      fallback={
        <div
          aria-label="Loading verification"
          className="mx-auto max-w-[880px]"
          role="status"
        >
          <ClaimsSkeleton />
        </div>
      }
    >
      <ResultsContent />
    </Suspense>
  );
}

function ResultsContent() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const searchHint = searchParams.get("search") === "1";
  const referencesHint = searchParams.get("refs") === "1";
  const data = useResultsData({ id, searchHint, referencesHint });
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  async function handleDelete() {
    if (!data.session) {
      return;
    }
    setDeleteError(null);
    setIsDeleting(true);
    try {
      await deleteSession(data.session.id);
      router.push("/history");
    } catch (error: unknown) {
      if (isUnauthorizedApiError(error)) {
        router.replace("/login");
      } else {
        setDeleteError(
          getFriendlyApiErrorMessage(
            error,
            "Unable to delete this verification. Please try again.",
          ),
        );
      }
    } finally {
      setIsDeleting(false);
    }
  }

  if (data.isLoading) {
    return (
      <div
        aria-label="Loading verification"
        className="mx-auto max-w-6xl"
        role="status"
      >
        <div className="card space-y-5 p-6">
          <div className="h-6 w-1/2 animate-pulse rounded bg-slate-200 motion-reduce:animate-none" />
          <div className="h-4 w-1/3 animate-pulse rounded bg-slate-200 motion-reduce:animate-none" />
          <ClaimsSkeleton />
        </div>
      </div>
    );
  }

  if (data.isNotFound) {
    return (
      <EmptyState
        className="mx-auto max-w-2xl py-12"
        description="This verification may have been deleted or is no longer available."
        headingLevel="h1"
        title="Verification not found"
        action={
          <Link className="btn-primary" href="/history">
            Back to history
          </Link>
        }
      />
    );
  }

  if (data.loadError && !data.session) {
    return (
      <div className="mx-auto max-w-6xl">
        <ErrorBanner message={data.loadError} onRetry={data.retrySession} />
      </div>
    );
  }

  if (!data.session) {
    return null;
  }

  const checkworthyClaims = data.claims.filter((claim) => claim.is_checkworthy);
  const notCheckedClaims = data.claims.filter((claim) => !claim.is_checkworthy);
  const retrievalClaims = checkworthyClaims.slice(0, 10);
  const searchedClaims = retrievalClaims.filter(
    (claim) => claim.status !== "extracted",
  ).length;
  const searchRequested =
    searchHint ||
    data.retrievalObserved ||
    data.claims.some((claim) => claim.status !== "extracted");
  const hasProgressClaims = data.haveProgressClaims || data.haveClaimsLoaded;
  const evidenceByClaimId = new Map(
    data.evidenceByClaim.map((item) => [item.claim_id, item]),
  );
  const referencesStatus =
    data.referencesResponse?.references_status ?? null;
  const referencesFinished =
    referencesStatus === "done" ||
    referencesStatus === "failed" ||
    (referencesStatus === "not_requested" &&
      (data.session.status === "completed" || data.session.status === "failed"));
  const showClaimsList =
    data.session.status === "completed" ||
    data.session.status === "processing" ||
    data.session.status === "pending";
  const showClaimsLoading =
    data.session.status === "completed" &&
    (data.areClaimsLoading ||
      (!data.haveClaimsLoaded && data.claimsError === null));
  const isClaimsLoading =
    showClaimsLoading ||
    ((data.session.status === "pending" ||
      data.session.status === "processing") &&
      !data.haveProgressClaims);
  const claimsDataAvailable =
    data.haveClaimsLoaded ||
    data.haveProgressClaims ||
    data.claimsError !== null ||
    data.session.status === "failed";

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <Link
          className="text-sm font-semibold text-indigo-700 hover:text-indigo-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700"
          href="/history"
        >
          ← History
        </Link>
        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
              Verification
            </p>
            <h1 className="mt-2 break-words text-3xl font-bold tracking-tight text-slate-950">
              {data.session.title || "Untitled verification"}
            </h1>
            <p className="mt-2 break-words text-sm text-slate-600">
              {data.session.subject || "No subject"} ·{" "}
              {formatLocalDate(data.session.created_at)}
            </p>
          </div>
          <StatusBadge status={data.session.status} />
        </div>
      </div>

      {data.loadError && (
        <ErrorBanner
          className="border-amber-200 bg-amber-50 text-amber-900"
          live="polite"
          message={data.loadError}
        />
      )}

      <OriginalText text={data.session.original_text} />

      <ProcessingSteps
        eligibleClaims={retrievalClaims.length}
        hasClaims={hasProgressClaims}
        isSearching={retrievalClaims.some(
          (claim) => claim.status === "retrieving",
        )}
        searchedClaims={searchedClaims}
        searchRequested={searchRequested}
        referencesRequested={referencesHint}
        referencesStatus={referencesStatus}
        status={data.session.status}
      />

      {data.progressClaimsError && data.session.status === "processing" && (
        <ErrorBanner
          message={data.progressClaimsError}
          onRetry={data.retryProgress}
          retryLabel="Retry progress"
        />
      )}

      {data.pollTimedOut &&
        ((data.session.status === "pending" ||
          data.session.status === "processing") ||
          referencesStatus === "pending" ||
          referencesStatus === "processing") && (
          <p
            aria-live="polite"
            className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900"
            role="status"
          >
            This is taking longer than expected. You can leave this page and
            check History later.
          </p>
        )}

      {data.session.status === "failed" && (
        <section
          aria-live="polite"
          className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-rose-900 sm:p-6"
        >
          <h2 className="font-bold">Submission failed</h2>
          <p className="mt-2 text-sm leading-6">
            We could not process this submission. Please try again.
          </p>
          <Link className="btn-primary mt-4" href="/verify">
            Go to verification
          </Link>
        </section>
      )}
<ResultsTabs
  claims={
    showClaimsList && (
      <section aria-label="Extracted claims" className="space-y-5">
        {data.evidenceError && (
          <ErrorBanner
            message={data.evidenceError}
            onRetry={data.retryEvidence}
            retryLabel="Retry evidence"
          />
        )}

        <ClaimsResults
          claims={checkworthyClaims}
          claimsError={data.claimsError}
          evidenceByClaimId={evidenceByClaimId}
          evidenceLoaded={data.haveEvidenceLoaded}
          evidenceLoading={data.isEvidenceLoading}
          isLoading={isClaimsLoading}
          isProcessing={data.session.status === "processing"}
          notCheckedCount={notCheckedClaims.length}
          onRetryClaims={data.retryClaims}
          searchRequested={searchRequested}
        />

        {data.haveEvidenceLoaded &&
          !data.evidenceError &&
          !searchRequested && (
            <p
              aria-live="polite"
              className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-700"
              role="status"
            >
              External search was not requested; no evidence was collected.
            </p>
          )}

        {notCheckedClaims.length > 0 && (
          <NotCheckedSection claims={notCheckedClaims} />
        )}
      </section>
    )
  }
  references={
    <ReferencesResults
      claims={data.claims}
      claimsLoaded={claimsDataAvailable}
      onRetry={data.retryReferences}
      referencesError={data.referencesError}
      referencesFinished={referencesFinished}
      referencesResponse={data.referencesResponse}
    />
  }
/>

      {deleteError && <ErrorBanner message={deleteError} />}
      {confirmDelete ? (
        <div
          aria-labelledby="delete-session-confirmation"
          className="rounded-xl border border-amber-200 bg-amber-50 p-4"
          role="group"
        >
          <p
            className="font-semibold text-slate-900"
            id="delete-session-confirmation"
          >
            Delete this verification? This cannot be undone.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              className="btn-primary min-h-9 bg-rose-700 px-3 py-1.5 text-sm hover:bg-rose-800 focus-visible:outline-rose-700"
              disabled={isDeleting}
              onClick={() => void handleDelete()}
              type="button"
            >
              {isDeleting ? "Deleting…" : "Confirm delete"}
            </button>
            <button
              className="btn-secondary min-h-9 px-3 py-1.5 text-sm"
              disabled={isDeleting}
              onClick={() => setConfirmDelete(false)}
              type="button"
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <button
          className="btn-secondary text-rose-800"
          onClick={() => setConfirmDelete(true)}
          type="button"
        >
          Delete verification
        </button>
      )}
    </div>
  );
}
