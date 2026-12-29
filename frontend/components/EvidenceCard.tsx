import type {
  EvidenceSourceApi,
  EvidenceSourceOut,
} from "@/types/verification";

interface EvidenceCardProps {
  evidence: EvidenceSourceOut;
  claimNumber?: number;
}

const sourceNames: Record<EvidenceSourceOut["source_api"], string> = {
  crossref: "Crossref",
  openalex: "OpenAlex",
  semantic_scholar: "Semantic Scholar",
  europe_pmc: "Europe PMC",
};

function getSafeHref(evidence: EvidenceSourceOut): string | null {
  const rawHref = evidence.doi
    ? `https://doi.org/${evidence.doi}`
    : evidence.url;
  if (!rawHref) {
    return null;
  }

  try {
    const url = new URL(rawHref);
    return url.protocol === "http:" || url.protocol === "https:"
      ? url.href
      : null;
  } catch {
    return null;
  }
}

function topicMatchLabel(score: number | null): string {
  if (score === null || !Number.isFinite(score)) {
    return "Topic match unavailable";
  }
  if (score >= 0.6) {
    return "Topic match: High";
  }
  if (score >= 0.4) {
    return "Topic match: Medium";
  }
  return "Topic match: Low";
}

function formatAuthors(authors: string[]): string {
  const firstAuthors = authors.slice(0, 3).join(", ");
  return authors.length > 3 ? `${firstAuthors}, et al.` : firstAuthors;
}

function formatSourceNote(reason: string): string {
  const lowerReason = reason.toLowerCase();
  const noteParts: string[] = [];
  const sourceType = [
    "journal article",
    "book chapter",
    "conference publication",
    "report",
    "preprint",
    "posted content",
  ].find((candidate) =>
    lowerReason.startsWith(`${candidate} base score`),
  );

  if (sourceType) {
    noteParts.push(sourceType);
  }
  if (lowerReason.includes("doi adds")) {
    noteParts.push("DOI metadata available");
  }
  if (lowerReason.includes("venue adds")) {
    noteParts.push("publication venue available");
  } else if (lowerReason.includes("missing venue")) {
    noteParts.push("publication venue not reported");
  }
  if (lowerReason.includes("citation count adds")) {
    noteParts.push("citation data available");
  }
  if (lowerReason.includes("preprints receive a lower base score")) {
    noteParts.push("preprints receive a lower credibility adjustment");
  }

  return noteParts.length > 0
    ? noteParts.join("; ")
    : "Source metadata is available.";
}

function sourceName(source: EvidenceSourceApi): string {
  return sourceNames[source];
}

function passageOriginLabel(evidence: EvidenceSourceOut): string {
  if (evidence.passage_origin === "title" || evidence.title_only) {
    return "Only the title was available";
  }
  if (evidence.passage_origin === "full_text") {
    const section = evidence.passage_section_name?.trim();
    return section
      ? `Excerpt from the paper's full text (section: ${section})`
      : "Excerpt from the paper's full text";
  }
  return "From the abstract";
}

export default function EvidenceCard({ evidence, claimNumber }: EvidenceCardProps) {
  const href = getSafeHref(evidence);
  const isPreprint = evidence.flags.some(
    (flag) => flag.toLowerCase() === "preprint",
  );
  const foundIn = evidence.also_found_in.map(sourceName);
  const venueAndYear = [evidence.venue, evidence.year]
    .filter((value) => value !== null && value !== undefined)
    .join(", ");

 // In EvidenceCard.tsx, replace the whole `return (...)` with this.
  // Keep everything above it. claimNumber is no longer shown, so you can
  // also change the signature to: EvidenceCard({ evidence }: EvidenceCardProps)
  return (
    <article className="min-w-0 space-y-2 py-4 first:pt-0 last:pb-0">
      <h5 className="break-words font-semibold leading-6 text-slate-950">{evidence.title}</h5>
      <p className="break-words text-sm text-slate-600">
        {[formatAuthors(evidence.authors), venueAndYear, sourceName(evidence.source_api)]
          .filter(Boolean)
          .join(", ")}
      </p>

      <div className="flex flex-wrap gap-2 text-xs font-medium">
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-800">
          {topicMatchLabel(evidence.relevance_score)}
        </span>
        {evidence.is_retracted && (
          <span className="rounded-full bg-rose-100 px-2.5 py-1 text-rose-900">Reported retracted</span>
        )}
        {evidence.title_only && (
          <span className="rounded-full bg-amber-100 px-2.5 py-1 text-amber-950">
            Only the title was available, so this is weak evidence
          </span>
        )}
        {isPreprint && (
          <span className="rounded-full bg-amber-100 px-2.5 py-1 text-amber-950">
            Preprint (not peer reviewed)
          </span>
        )}
        {evidence.matches_cited_hint && (
          <span className="rounded-full bg-indigo-100 px-2.5 py-1 text-indigo-900">
            Matches the author and year cited in your text
          </span>
        )}
      </div>

      <p className="text-xs text-slate-500">{passageOriginLabel(evidence)}</p>
      <blockquote className="max-w-prose break-words rounded-lg bg-slate-50 p-3 text-sm leading-7 text-slate-800">
        {evidence.passage_text || "No passage was available."}
      </blockquote>

      {href && (
        <a
          className="inline-block text-sm font-semibold text-indigo-800 underline underline-offset-2"
          href={href}
          rel="noopener noreferrer"
          target="_blank"
        >
          View source
        </a>
      )}

      <details className="text-sm text-slate-600">
        <summary className="cursor-pointer">About this source</summary>
        {evidence.credibility_reason && (
          <p className="mt-1">{formatSourceNote(evidence.credibility_reason)}</p>
        )}
        {foundIn.length > 0 && <p className="mt-1">Also found in: {foundIn.join(", ")}</p>}
        <p className="mt-1">Topic match uses draft thresholds.</p>
      </details>
    </article>
  );
}
