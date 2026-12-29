import ErrorBanner from "@/components/ErrorBanner";
import ReferenceCard from "@/components/ReferenceCard";
import type {
  ClaimOut,
  ReferencesOut,
} from "@/types/verification";

interface ReferencesResultsProps {
  referencesResponse: ReferencesOut | null;
  referencesError: string | null;
  referencesFinished: boolean;
  claims: ClaimOut[];
  claimsLoaded: boolean;
  onRetry: () => void;
}

export default function ReferencesResults({
  referencesResponse,
  referencesError,
  referencesFinished,
  claims,
  claimsLoaded,
  onRetry,
}: ReferencesResultsProps) {
  const inTextCitationCount = claims.reduce(
    (total, claim) => total + claim.claim_citations.length,
    0,
  );

  return (
    <section
      aria-labelledby="references-heading"
      className="card min-w-0 space-y-4 p-5 sm:p-6"
    >
      <div>
        <h2
          className="text-xl font-bold text-slate-950"
          id="references-heading"
        >
          References found in your text
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-700">
          VerifAI compares each reference with public records. A mismatch is a
          prompt to check the source yourself, not a finding of misconduct.
        </p>
      </div>

      {referencesError && (
        <ErrorBanner
          message={referencesError}
          onRetry={onRetry}
          retryLabel="Retry references"
        />
      )}
      {!referencesResponse && !referencesError && (
        <p aria-live="polite" className="text-sm text-slate-700" role="status">
          Loading references…
        </p>
      )}
      {referencesResponse && (
        <>
          {referencesResponse.references.length === 0 ? (
            referencesFinished && claimsLoaded ? (
              <p className="text-sm text-slate-700">
                {inTextCitationCount > 0
                  ? `${inTextCitationCount} in-text citations were found, but no reference list was found, so they could not be checked.`
                  : "No reference list was found in your text."}
              </p>
            ) : referencesFinished && !claimsLoaded ? (
              <p aria-live="polite" className="text-sm text-slate-700" role="status">
                Loading claims to check for in-text citations…
              </p>
            ) : (
              <p aria-live="polite" className="text-sm text-slate-700" role="status">
                {referencesResponse.references_status === "not_requested"
                  ? "Looking for references in your text…"
                  : "Checking references…"}
              </p>
            )
          ) : (
            <>
              <p className="break-words text-sm font-medium text-slate-800">
                Matched: {referencesResponse.counts.matched} · Partly matched:{" "}
                {referencesResponse.counts.partial} · Not located:{" "}
                {referencesResponse.counts.not_located} · Not checked:{" "}
                {referencesResponse.counts.not_checked}
              </p>
              {referencesResponse.references_status === "not_requested" && (
                <p className="text-sm leading-6 text-slate-700">
                  {referencesResponse.references.length} references were found
                  in your text. They were not checked because you did not ask
                  for reference checking.
                </p>
              )}
              <div className="min-w-0 space-y-3">
                {referencesResponse.references.map((reference) => (
                  <ReferenceCard key={reference.id} reference={reference} />
                ))}
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}
