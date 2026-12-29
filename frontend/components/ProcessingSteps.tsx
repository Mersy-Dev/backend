import type {
  ReferenceCheckStatus,
  SessionOut,
} from "@/types/verification";

interface ProcessingStepsProps {
  status: SessionOut["status"];
  searchRequested?: boolean;
  searchedClaims?: number;
  eligibleClaims?: number;
  hasClaims?: boolean;
  isSearching?: boolean;
  referencesStatus?: ReferenceCheckStatus | null;
  referencesRequested?: boolean;
}

// const futureSteps = ["Verifying claims"] as const;

function extractionStatus(
  status: SessionOut["status"],
  hasClaims: boolean,
): string {
  if (status === "completed") {
    return "Completed";
  }
  if (status === "failed") {
    return "Not completed";
  }
  if (status === "pending") {
    return "Waiting to start";
  }
  return hasClaims ? "Completed" : "In progress";
}

function retrievalStatus(
  status: SessionOut["status"],
  searchRequested: boolean,
  searchedClaims: number,
  eligibleClaims: number,
  hasClaims: boolean,
): string {
  if (!searchRequested) {
    return "Skipped: external search was not requested";
  }
  if (status === "failed") {
    return "Not reached";
  }
  if (status === "pending" || !hasClaims) {
    return "Waiting for claim extraction";
  }
  if (eligibleClaims === 0) {
    return "No checkworthy claims to search";
  }
  if (status === "completed") {
    return "Done";
  }
  return `Searched ${Math.min(searchedClaims, eligibleClaims)} of ${eligibleClaims} claims`;
}

function referenceStatus(
  status: ReferenceCheckStatus | null,
  requested: boolean,
): string {
  if (status === "not_requested") {
    return "Skipped: reference checking was not requested";
  }
  if (status === "pending" || status === "processing" || (requested && status === null)) {
    return "Checking references...";
  }
  if (status === "done") {
    return "Done";
  }
  if (status === "failed") {
    return "The reference check could not be completed";
  }
  return "Waiting for reference status";
}

export default function ProcessingSteps({
  status,
  searchRequested = false,
  searchedClaims = 0,
  eligibleClaims = 0,
  hasClaims = false,
  isSearching = false,
  referencesStatus = null,
  referencesRequested = false,
}: ProcessingStepsProps) {
  const extractionIsActive =
    status === "pending" || (status === "processing" && !hasClaims);
  const isRetrievalActive =
    status === "processing" && searchRequested && hasClaims;
  const currentExtractionStatus = extractionStatus(status, hasClaims);
  const currentRetrievalStatus = retrievalStatus(
    status,
    searchRequested,
    searchedClaims,
    eligibleClaims,
    hasClaims,
  );
  const currentReferenceStatus = referenceStatus(
    referencesStatus,
    referencesRequested,
  );
  const isReferenceActive =
    referencesStatus === "pending" ||
    referencesStatus === "processing" ||
    (referencesRequested && referencesStatus === null);
  const hasRetrievalProgress =
    searchRequested && hasClaims && eligibleClaims > 0 && status !== "failed";
  const progressValue = Math.min(searchedClaims, eligibleClaims);

// In ProcessingSteps.tsx, replace `return (...)` with this. Keep the code above it.
  // You can delete the `futureSteps` constant.
  const steps = [
    { name: "Extracting claims", text: currentExtractionStatus, active: extractionIsActive, done: currentExtractionStatus === "Completed" },
    { name: "Retrieving evidence", text: currentRetrievalStatus, active: isRetrievalActive, done: currentRetrievalStatus === "Done" },
    { name: "Verifying claims", text: "Coming in a later phase", active: false, done: false },
    { name: "Checking references", text: currentReferenceStatus, active: isReferenceActive, done: currentReferenceStatus === "Done" },
  ];

  return (
    <section aria-labelledby="processing-steps-heading" className="card p-5">
      <h2 className="sr-only" id="processing-steps-heading">Processing steps</h2>
      <p aria-atomic="true" aria-live="polite" className="sr-only">
        Claim extraction {currentExtractionStatus.toLowerCase()}. {currentRetrievalStatus}.{" "}
        {currentReferenceStatus}.
      </p>
      <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map((step) => (
          <li
            aria-current={step.active ? "step" : undefined}
            className={`min-w-0 border-t-4 pt-3 ${
              step.done ? "border-indigo-700" : step.active ? "border-indigo-300" : "border-slate-200"
            }`}
            key={step.name}
          >
            <p className="text-sm font-semibold text-slate-950">{step.name}</p>
            <p className="mt-1 flex items-center gap-2 text-sm text-slate-600">
              {step.active && (
                <span aria-hidden="true" className="size-3 shrink-0 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-700 motion-reduce:animate-none" />
              )}
              {step.text}
            </p>
          </li>
        ))}
      </ol>
      {hasRetrievalProgress && status === "processing" && (
        <progress
          aria-label="Claims searched"
          className="mt-4 h-2 w-full accent-indigo-700"
          max={eligibleClaims}
          value={progressValue}
        />
      )}
    </section>
  );
}