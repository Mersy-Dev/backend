import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ReferenceCard from "@/components/ReferenceCard";
import type {
  AcademicReferenceOut,
  ReferenceFieldCheck,
} from "@/types/verification";

const matchedChecks: ReferenceFieldCheck[] = [
  {
    field: "title",
    cited_value: "A Study",
    found_value: "A Study",
    result: "match",
    similarity: 1,
    threshold: 0.85,
  },
  {
    field: "authors",
    cited_value: ["smith"],
    found_value: ["Jane Smith"],
    result: "match",
    similarity: 1,
    threshold: 0.5,
  },
  {
    field: "year",
    cited_value: 2020,
    found_value: 2020,
    result: "match",
    similarity: 1,
    threshold: 1,
  },
  {
    field: "venue",
    cited_value: "Example Journal",
    found_value: "Example Journal",
    result: "match",
    similarity: 1,
    threshold: 0.8,
  },
  {
    field: "doi",
    cited_value: "10.1234/example",
    found_value: "10.1234/example",
    result: "match",
    similarity: 1,
    threshold: 1,
  },
];

function makeReference(
  overrides: Partial<AcademicReferenceOut> = {},
): AcademicReferenceOut {
  return {
    id: "reference-1",
    session_id: "session-1",
    position: 0,
    raw_text: "Smith, J. (2020). A Study. Example Journal.",
    parsed_authors: ["smith"],
    parsed_title: "A Study",
    parsed_venue: "Example Journal",
    parsed_year: 2020,
    parsed_doi: "10.1234/example",
    parse_quality: "full",
    match_status: "matched",
    matched_record: {
      title: "A Study",
      authors: ["Jane Smith"],
      venue: "Example Journal",
      year: 2020,
      doi: "10.1234/example",
      url: "https://example.org/record",
    },
    field_checks: matchedChecks,
    flags: [],
    in_text_markers: [],
    notes: null,
    created_at: "2026-01-01T12:00:00Z",
    ...overrides,
  };
}

describe("ReferenceCard", () => {
  it.each([
    ["matched", "Matches a published record"],
    ["partial", "Similar publication found; some details differ"],
    ["not_located", "Not located in the databases searched"],
    [null, "Not checked"],
  ] as const)("shows the text badge for %s", (status, label) => {
    render(<ReferenceCard reference={makeReference({ match_status: status })} />);

    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("renders a script-like citation as text", () => {
    const { container } = render(
      <ReferenceCard
        reference={makeReference({
          raw_text: "<script>alert(1)</script>",
        })}
      />,
    );

    expect(screen.getByText("<script>alert(1)</script>")).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
  });

  it("shows the partial field table without similarity scores", async () => {
    const user = userEvent.setup();
    const checks = matchedChecks.map((check) =>
      check.field === "title"
        ? {
            ...check,
            found_value: "A Related Study",
            result: "partial" as const,
            similarity: 0.87,
          }
        : check,
    );
    render(
      <ReferenceCard
        reference={makeReference({
          match_status: "partial",
          field_checks: checks,
          matched_record: {
            title: "A Related Study",
            authors: ["Jane Smith"],
            year: 2020,
          },
        })}
      />,
    );

    expect(
      screen.getByText("A similar publication was found, but some details differ."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("As cited")).toBeInTheDocument();
    expect(screen.getByText("Found record")).toBeInTheDocument();
    expect(screen.getAllByText("Agrees")).toHaveLength(4);
    expect(screen.getByText("Differs")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/0\.87|0\.85|0\.5/);
  });

  it("explains a one-year difference in the year row", async () => {
    const user = userEvent.setup();
    const checks = matchedChecks.map((check) =>
      check.field === "year"
        ? {
            ...check,
            found_value: 2019,
            result: "partial" as const,
          }
        : check,
    );
    render(
      <ReferenceCard
        reference={makeReference({
          match_status: "partial",
          field_checks: checks,
        })}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Details" }));
    expect(
      screen.getByText(
        "Differs by one year (online and print years often differ)",
      ),
    ).toBeInTheDocument();
  });

  it("always gives the no-proof explanation and hides a not-located record", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <ReferenceCard
        reference={makeReference({
          match_status: "not_located",
          matched_record: {
            title: "Record that should stay hidden",
            year: 2019,
            url: "https://example.org/hidden",
          },
          flags: [],
        })}
      />,
    );

    expect(
      screen.getByText(
        "This does not prove the reference is fabricated: the databases searched do not cover every publication.",
      ),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getAllByText("Not available")).toHaveLength(5);
    expect(
      screen.queryByText("Record that should stay hidden"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "Open publication record" }),
    ).not.toBeInTheDocument();
    expect(container.textContent).not.toContain("https://example.org/hidden");
  });

  it("shows a DOI that resolves elsewhere with only that record's title and year", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <ReferenceCard
        reference={makeReference({
          match_status: "not_located",
          matched_record: {
            title: "Different publication",
            year: 2018,
            url: "https://example.org/other",
          },
          flags: ["doi_points_to_different_work"],
        })}
      />,
    );

    expect(
      screen.getByText("The DOI resolves to a different publication than the one cited."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("The DOI you cited resolves to a different publication:"),
    ).toBeInTheDocument();
    expect(screen.getByText("Different publication (2018)")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Details" }));
    expect(
      screen.queryByRole("link", { name: "Open publication record" }),
    ).not.toBeInTheDocument();
    expect(container.textContent).not.toContain("https://example.org/other");
  });

  it("shows retraction and insufficient-detail flags as text", () => {
    render(
      <ReferenceCard
        reference={makeReference({
          match_status: null,
          flags: ["retracted", "too_little_detail"],
        })}
      />,
    );

    expect(screen.getByText("Reported retracted")).toBeInTheDocument();
    expect(
      screen.getByText("Too little detail in the citation to check"),
    ).toBeInTheDocument();
  });

  it("links only validated DOI and HTTP(S) record URLs", async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <ReferenceCard reference={makeReference()} />,
    );

    await user.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getByRole("link", { name: "Open cited DOI" })).toHaveAttribute(
      "href",
      "https://doi.org/10.1234/example",
    );
    expect(
      screen.getByRole("link", { name: "Open publication record" }),
    ).toHaveAttribute("rel", "noopener noreferrer");

    rerender(
      <ReferenceCard
        reference={makeReference({
          parsed_doi: "javascript:alert(1)",
          matched_record: {
            title: "A Study",
            url: "javascript:alert(1)",
          },
        })}
      />,
    );
    expect(screen.queryByRole("link", { name: "Open cited DOI" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "Open publication record" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(/Publication record: javascript:alert/)).toBeInTheDocument();
  });

  it("uses neutral wording without scores or forbidden terms", async () => {
    const user = userEvent.setup();
    render(
      <ReferenceCard
        reference={makeReference({ match_status: "not_located" })}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Details" }));

    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/\b(fake|hallucinated|verified)\b/i);
    expect((text.match(/\bfabricated\b/gi) ?? []).length).toBe(1);
    expect(text).not.toMatch(/\b0\.\d+\b/);
  });
});
