import { useId, useState } from "react";
import type {
  AcademicReferenceOut,
  ReferenceFieldCheck,
  ReferenceFieldName,
  ReferenceFieldValue,
} from "@/types/verification";

interface ReferenceCardProps {
  reference: AcademicReferenceOut;
}

const fields: Array<{ key: ReferenceFieldName; label: string }> = [
  { key: "title", label: "Title" },
  { key: "authors", label: "Authors" },
  { key: "year", label: "Year" },
  { key: "venue", label: "Venue" },
  { key: "doi", label: "DOI" },
];

function statusLabel(status: AcademicReferenceOut["match_status"]): string {
  switch (status) {
    case "matched":
      return "Matches a published record";
    case "partial":
      return "Similar publication found; some details differ";
    case "not_located":
      return "Not located in the databases searched";
    default:
      return "Not checked";
  }
}

function recordString(
  record: Record<string, unknown> | null,
  key: string,
): string | null {
  const value = record?.[key];
  return typeof value === "string" && value.length > 0 ? value : null;
}

function recordYear(record: Record<string, unknown> | null): number | null {
  const value = record?.year;
  return typeof value === "number" && Number.isInteger(value) ? value : null;
}

function formatValue(value: ReferenceFieldValue): string {
  if (Array.isArray(value)) {
    return value.length > 0 ? value.join(", ") : "Not available";
  }
  if (value === null || value === "") {
    return "Not available";
  }
  return String(value);
}

function getSafeHttpHref(value: string | null): string | null {
  if (!value) {
    return null;
  }
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:"
      ? url.href
      : null;
  } catch {
    return null;
  }
}

function getValidatedDoiHref(doi: string | null): string | null {
  if (!doi || !/^10\.\d{4,9}\/[-._;()/:A-Z0-9]+$/i.test(doi)) {
    return null;
  }
  return `https://doi.org/${doi}`;
}

function resultLabel(
  check: ReferenceFieldCheck | undefined,
  field: ReferenceFieldName,
): string {
  if (!check || check.result === "unknown") {
    return "Not available";
  }
  if (
    field === "year" &&
    check.result === "partial" &&
    typeof check.cited_value === "number" &&
    typeof check.found_value === "number" &&
    Math.abs(check.cited_value - check.found_value) === 1
  ) {
    return "Differs by one year (online and print years often differ)";
  }
  return check.result === "match" ? "Agrees" : "Differs";
}

function sourceValue(
  reference: AcademicReferenceOut,
  check: ReferenceFieldCheck | undefined,
  field: ReferenceFieldName,
): ReferenceFieldValue {
  if (check) {
    return check.cited_value;
  }
  switch (field) {
    case "title":
      return reference.parsed_title;
    case "authors":
      return reference.parsed_authors;
    case "year":
      return reference.parsed_year;
    case "venue":
      return reference.parsed_venue;
    case "doi":
      return reference.parsed_doi;
  }
}

function foundValue(
  check: ReferenceFieldCheck | undefined,
  field: ReferenceFieldName,
  record: Record<string, unknown> | null,
): ReferenceFieldValue {
  if (check) {
    return check.found_value;
  }
  switch (field) {
    case "title":
      return recordString(record, "title");
    case "authors": {
      const authors = record?.authors;
      return Array.isArray(authors) &&
        authors.every((author): author is string => typeof author === "string")
        ? authors
        : null;
    }
    case "year":
      return recordYear(record);
    case "venue":
      return recordString(record, "venue");
    case "doi":
      return recordString(record, "doi");
  }
}

export default function ReferenceCard({ reference }: ReferenceCardProps) {
  const [expanded, setExpanded] = useState(false);
  const detailsId = useId();
  const status = reference.match_status;
  const isLocated = status === "matched" || status === "partial";
  const hasDifferentDoiWork = reference.flags.includes(
    "doi_points_to_different_work",
  );
  const record = isLocated || hasDifferentDoiWork
    ? reference.matched_record
    : null;
  const doiHref = getValidatedDoiHref(reference.parsed_doi);
  const recordUrl = isLocated ? recordString(record, "url") : null;
  const safeRecordHref = getSafeHttpHref(recordUrl);
  const doiMismatchTitle = recordString(record, "title");
  const doiMismatchYear = recordYear(record);

  return (
    <article
      className={`min-w-0 space-y-3 rounded-xl border border-l-4 border-slate-200 bg-white p-5 ${
        status === "matched"
          ? "border-l-emerald-600"
          : status === "partial"
            ? "border-l-amber-500"
            : "border-l-slate-400"
      }`}
    >
      <h3 className="sr-only">Reference as written</h3>
      <span
        className={`inline-block max-w-full break-words rounded-full px-3 py-1 text-sm font-semibold ${
          status === "matched"
            ? "bg-emerald-100 text-emerald-900"
            : status === "partial"
              ? "bg-amber-100 text-amber-950"
              : "bg-slate-100 text-slate-800"
        }`}
      >
        {statusLabel(status)}
      </span>
      <blockquote className="max-w-prose whitespace-pre-wrap break-words leading-7 text-slate-900">
        {reference.raw_text}
      </blockquote>

      {status === "partial" && (
        <p className="text-sm leading-6 text-slate-700">
          A similar publication was found, but some details differ.
        </p>
      )}
      {status === "not_located" && (
        <p className="text-sm leading-6 text-slate-700">
          This does not prove the reference is fabricated: the databases searched
          do not cover every publication.
        </p>
      )}

      {reference.flags.includes("doi_points_to_different_work") && (
        <div className="space-y-1 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
          <p>The DOI resolves to a different publication than the one cited.</p>
          {status === "not_located" && (
            <>
              <p>The DOI you cited resolves to a different publication:</p>
              <p className="break-words font-medium">
                {doiMismatchTitle ?? "Publication title unavailable"}
                {doiMismatchYear !== null ? ` (${doiMismatchYear})` : ""}
              </p>
            </>
          )}
        </div>
      )}
      {reference.flags.includes("retracted") && (
        <p className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm font-medium text-rose-900">
          Reported retracted
        </p>
      )}
      {reference.flags.includes("too_little_detail") && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
          Too little detail in the citation to check
        </p>
      )}

      <button
        aria-controls={detailsId}
        aria-expanded={expanded}
        className="min-h-11 rounded-md text-sm font-semibold text-indigo-800 underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700"
        onClick={() => setExpanded((current) => !current)}
        type="button"
      >
        Details
      </button>

      <div
        className="min-w-0 space-y-4"
        hidden={!expanded}
        id={detailsId}
      >
          <div className="overflow-x-auto">
            <table className="w-full min-w-0 table-fixed border-collapse text-left text-sm">
              <thead>
                <tr>
                  <th className="w-[16%] border-b border-slate-300 p-2">Field</th>
                  <th className="w-[30%] border-b border-slate-300 p-2">As cited</th>
                  <th className="w-[30%] border-b border-slate-300 p-2">Found record</th>
                  <th className="w-[24%] border-b border-slate-300 p-2">Result</th>
                </tr>
              </thead>
              <tbody>
                {fields.map(({ key, label }) => {
                  const check = reference.field_checks.find(
                    (item) => item.field === key,
                  );
                  const shownRecord =
                    isLocated && reference.matched_record
                      ? reference.matched_record
                      : null;
                  return (
                    <tr key={key}>
                      <th className="break-words border-b border-slate-200 p-2 font-semibold">
                        {label}
                      </th>
                      <td className="break-all border-b border-slate-200 p-2">
                        {formatValue(sourceValue(reference, check, key))}
                      </td>
                      <td className="break-all border-b border-slate-200 p-2">
                        {formatValue(
                          isLocated ? foundValue(check, key, shownRecord) : null,
                        )}
                      </td>
                      <td className="break-words border-b border-slate-200 p-2">
                        {resultLabel(check, key)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {doiHref && (
            <p className="break-all text-sm">
              <a
                className="font-semibold text-indigo-800 underline underline-offset-2"
                href={doiHref}
                rel="noopener noreferrer"
                target="_blank"
              >
                Open cited DOI
              </a>
            </p>
          )}
          {safeRecordHref ? (
            <p className="break-all text-sm">
              <a
                className="font-semibold text-indigo-800 underline underline-offset-2"
                href={safeRecordHref}
                rel="noopener noreferrer"
                target="_blank"
              >
                Open publication record
              </a>
            </p>
          ) : (
            recordUrl && (
              <p className="break-all text-sm text-slate-700">
                Publication record: {recordUrl}
              </p>
            )
          )}
      </div>
    </article>
  );
}
