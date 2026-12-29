import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import ClaimsResults from "@/components/ClaimsResults";
import OriginalText from "@/components/OriginalText";
import ProcessingSteps from "@/components/ProcessingSteps";
import type {
  ClaimEvidenceOut,
  ClaimOut,
  EvidenceSourceOut,
} from "@/types/verification";

function makeClaim(id: string, status: ClaimOut["status"] = "extracted"): ClaimOut {
  const number = Number(id.replace(/\D/g, "")) || 1;
  return {
    id,
    session_id: "session-1",
    claim_text: `Factual claim ${number} describes a sufficiently detailed statement.`,
    source_sentence: `Source sentence for claim ${number}.`,
    context_sentence: `Context for claim ${number}.`,
    position: number - 1,
    is_checkworthy: true,
    skip_reason: null,
    status,
    created_at: "2026-01-01T12:00:00Z",
    claim_citations: [],
  };
}

function makeEvidence(id = "evidence-1", claimId = "claim1"): EvidenceSourceOut {
  return {
    id,
    claim_id: claimId,
    source_api: "crossref",
    external_id: `work-${id}`,
    title: `Evidence title ${id}`,
    authors: ["Ada Example"],
    institution: null,
    venue: "Example Journal",
    year: 2020,
    doi: "10.1000/example",
    url: null,
    passage_text: "A plain-text passage.",
    passage_origin: "abstract",
    passage_section_name: null,
    relevance_score: 0.6,
    credibility_score: 0.8,
    credibility_reason: "journal article base score 0.70",
    work_type: "journal-article",
    cited_by_count: 12,
    is_retracted: false,
    also_found_in: [],
    embedding_score: 0.7,
    lexical_score: 0.5,
    flags: [],
    title_only: false,
    matches_cited_hint: false,
    rank: 1,
    retrieved_at: "2026-01-01T12:00:00Z",
  };
}

function renderClaims(
  claims: ClaimOut[],
  evidence: ClaimEvidenceOut[] = [],
  options: Partial<{
    isProcessing: boolean;
    evidenceLoading: boolean;
    evidenceLoaded: boolean;
    searchRequested: boolean;
    notCheckedCount: number;
  }> = {},
) {
  return render(
    <ClaimsResults
      claims={claims}
      claimsError={null}
      evidenceByClaimId={new Map(evidence.map((item) => [item.claim_id, item]))}
      evidenceLoaded={options.evidenceLoaded ?? true}
      evidenceLoading={options.evidenceLoading ?? false}
      isLoading={false}
      isProcessing={options.isProcessing ?? false}
      notCheckedCount={options.notCheckedCount ?? 3}
      onRetryClaims={() => undefined}
      searchRequested={options.searchRequested ?? true}
    />,
  );
}

describe("claim results summary and pagination", () => {
  it("shows real summary counts, filters claims, and disables empty filters", () => {
    const claims = [
      makeClaim("claim1", "retrieved"),
      makeClaim("claim2", "no_evidence"),
      makeClaim("claim3", "extracted"),
      makeClaim("claim4", "failed"),
    ];
    renderClaims(claims, [
      {
        claim_id: "claim1",
        claim_status: "retrieved",
        evidence: [makeEvidence()],
      },
    ], { isProcessing: true, notCheckedCount: 2 });

    expect(screen.getByText("4 claims found to check, 2 sentences not checked.")).toBeInTheDocument();
    expect(screen.getAllByText("No sources found", { selector: "span" })).toHaveLength(1);
    const filterGroup = screen.getByRole("group", { name: "Filter claims" });
    expect(filterGroup).toHaveTextContent("All (4)");
    expect(filterGroup).toHaveTextContent("With sources (1)");
    expect(filterGroup).toHaveTextContent("No sources (1)");
    expect(filterGroup).toHaveTextContent("Not searched (1)");
    expect(screen.getByRole("button", { name: "With sources (1)" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "No sources (1)" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Not searched (1)" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "All (4)" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    fireEvent.click(screen.getByRole("button", { name: "No sources (1)" }));
    expect(screen.getByRole("button", { name: "No sources (1)" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("heading", { name: "Claim 2 of 4" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Claim 1 of 4" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "With sources (1)" }));
    expect(screen.getByRole("heading", { name: "Claim 1 of 4" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Not searched (1)" }));
    expect(screen.getByRole("heading", { name: "Claim 3 of 4" })).toBeInTheDocument();
  });

  it("disables filter chips with zero matching claims", () => {
    renderClaims([makeClaim("claim1", "retrieved")], [
      {
        claim_id: "claim1",
        claim_status: "retrieved",
        evidence: [makeEvidence()],
      },
    ]);

    expect(screen.getByRole("button", { name: "No sources (0)" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Not searched (0)" })).toBeDisabled();
  });

  it("disables all chips when there are no claims", () => {
    renderClaims([]);
    expect(screen.getByRole("button", { name: "All (0)" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "With sources (0)" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "No sources (0)" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Not searched (0)" })).toBeDisabled();
  });

  it("paginates 22 claims as 10, 10, and 2, and resets to page one on filtering", () => {
    const claims = Array.from({ length: 22 }, (_, index) =>
      makeClaim(`claim${index + 1}`, index < 10 ? "no_evidence" : "extracted"),
    );
    renderClaims(claims);

    expect(screen.getByText("Page 1 of 3 · Claims 1 to 10 of 22")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeEnabled();
    expect(screen.getAllByRole("article")).toHaveLength(10);

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 2 of 3 · Claims 11 to 20 of 22")).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(10);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 3 of 3 · Claims 21 to 22 of 22")).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Not searched (12)" }));
    expect(screen.getByText("Page 1 of 2 · Claims 1 to 10 of 12")).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(10);
  });

  it("shows one limit notice and only a small not-searched chip on capped claims", () => {
    const claims = Array.from({ length: 12 }, (_, index) =>
      makeClaim(`claim${index + 1}`, index < 10 ? "retrieved" : "extracted"),
    );
    const evidence = claims.slice(0, 10).map((claim) => ({
      claim_id: claim.id,
      claim_status: "retrieved" as const,
      evidence: [makeEvidence(`evidence-${claim.id}`, claim.id)],
    }));
    const { container } = renderClaims(claims, evidence);

    expect(
      screen.getByText(
        "Evidence was searched for the first 10 claims (limit of 10 per submission). The other 2 claims were extracted but not searched.",
      ),
    ).toBeInTheDocument();
    expect(
      container.textContent?.match(/Evidence was searched for the first/g),
    ).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    const cappedCards = screen.getAllByRole("article");
    expect(cappedCards).toHaveLength(2);
    cappedCards.forEach((card) => expect(card).toHaveTextContent("Not searched"));
    expect(container.textContent).not.toContain(
      "Not searched (limit of 10 claims per submission)",
    );
  });

  it("keeps expanded state in the owning card and shows status-specific messages", () => {
    const claims = [
      makeClaim("claim1", "retrieved"),
      makeClaim("claim2", "no_evidence"),
      makeClaim("claim3", "failed"),
      makeClaim("claim4", "extracted"),
    ];
    const evidence: ClaimEvidenceOut[] = [
      {
        claim_id: "claim1",
        claim_status: "retrieved",
        evidence: [makeEvidence()],
      },
      { claim_id: "claim2", claim_status: "no_evidence", evidence: [] },
      { claim_id: "claim3", claim_status: "failed", evidence: [] },
      { claim_id: "claim4", claim_status: "extracted", evidence: [] },
    ];
    const { container } = renderClaims(claims, evidence, { isProcessing: true });
    expect(screen.getByText("1 source found")).toBeInTheDocument();
    expect(screen.getAllByText("No sources found", { selector: "span" })).toHaveLength(1);
    expect(screen.getByText("Search could not be completed")).toBeInTheDocument();
    expect(screen.getByText("Waiting to be searched")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Show evidence (1)" }));
    const claimCard = container.querySelector("#claim-1");
    expect(claimCard).toContainElement(
      screen.getByRole("heading", { name: "Evidence for claim 1" }),
    );
    expect(screen.getByText("Source sentence for claim 1.")).toBeInTheDocument();
    expect(screen.getByText("Context for claim 1.")).toBeInTheDocument();
    expect(screen.getByText("Claim 1", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hide evidence" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );

    const noEvidenceCard = container.querySelector("#claim-2");
    const failedCard = container.querySelector("#claim-3");
    if (!(noEvidenceCard instanceof HTMLElement) || !(failedCard instanceof HTMLElement)) {
      throw new Error("Expected claim cards to be rendered.");
    }
    fireEvent.click(
      within(noEvidenceCard).getByRole("button", { name: "Show evidence (0)" }),
    );
    expect(
      screen.getByText(
        "No relevant sources were found. This does not mean the claim is wrong.",
      ),
    ).toBeInTheDocument();
    fireEvent.click(
      within(failedCard).getByRole("button", { name: "Show evidence (0)" }),
    );
    expect(
      screen.getByText("The search could not be completed for this claim."),
    ).toBeInTheDocument();

    const text = container.textContent ?? "";
    expect(text).not.toMatch(/\b(Supported|Contradicted|Insufficient|verified)\b/i);
    expect(text).not.toMatch(/\b\d+(?:\.\d+)?%|\b0\.\d+\b/);
  });

  it("shows an evidence skeleton and busy state during the actual evidence request", () => {
    renderClaims(
      [makeClaim("claim1", "retrieving")],
      [],
      { evidenceLoading: true, evidenceLoaded: false, isProcessing: true },
    );
    fireEvent.click(screen.getByRole("button", { name: "Show evidence" }));

    expect(screen.getByRole("status", { name: "Loading evidence" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Evidence for claim 1" }).parentElement)
      .toHaveAttribute("aria-busy", "true");
  });
});

describe("results loading and processing components", () => {
  it("collapses original text, expands it as plain text, and collapses again", () => {
    const text = [
      "First line",
      "<script>alert(1)</script>",
      "Third line",
      "Fourth line",
    ].join("\n");
    const { container } = render(<OriginalText text={text} />);
    const toggle = screen.getByRole("button", { name: "Show full text" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(container.querySelector("script")).toBeNull();

    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Show less" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    expect(screen.getByLabelText("Full submitted original text").textContent).toBe(text);
    expect(container.querySelector("script")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Show less" }));
    expect(screen.getByRole("button", { name: "Show full text" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });

  it("shows real search progress, indeterminate reference checking, and live updates", () => {
    const props = {
      status: "processing" as const,
      searchRequested: true,
      searchedClaims: 4,
      eligibleClaims: 10,
      hasClaims: true,
      isSearching: true,
      referencesRequested: true,
      referencesStatus: "processing" as const,
    };
    const { container, rerender } = render(<ProcessingSteps {...props} />);
    const progress = screen.getByRole("progressbar", { name: "Claims searched" });
    expect(progress).toHaveAttribute("aria-valuemin", "0");
    expect(progress).toHaveAttribute("aria-valuemax", "10");
    expect(progress).toHaveAttribute("aria-valuenow", "4");
    expect(screen.getByText("Searched 4 of 10 claims")).toBeInTheDocument();
    expect(screen.getAllByText("Checking references...").length).toBeGreaterThan(0);
    expect(screen.getByText("Coming in a later phase")).toBeInTheDocument();
    const liveRegion = container.querySelector(".sr-only[aria-live='polite']");
    expect(liveRegion).toHaveTextContent("Searched 4 of 10 claims");

    rerender(
      <ProcessingSteps
        {...props}
        searchedClaims={5}
        referencesStatus="done"
      />,
    );
    expect(screen.getByText("Searched 5 of 10 claims")).toBeInTheDocument();
    expect(liveRegion).toHaveTextContent("Searched 5 of 10 claims");
    expect(liveRegion).toHaveTextContent("Done");
    expect(screen.queryByText("Checking references...")).not.toBeInTheDocument();
  });
});
