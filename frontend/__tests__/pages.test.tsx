import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import VerifyPage from "@/app/(app)/verify/page";
import ResultsPage from "@/app/(app)/results/[id]/page";
import * as api from "@/services/api";
import type {
  AcademicReferenceOut,
  ClaimEvidenceOut,
  ClaimOut,
  EvidenceSourceOut,
  ReferencesOut,
  SessionDetailOut,
} from "@/types/verification";

const navigation = vi.hoisted(() => ({
  id: "session-1",
  search: "",
  push: vi.fn(),
  replace: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: navigation.id }),
  useRouter: () => navigation,
  useSearchParams: () => new URLSearchParams(navigation.search),
}));

vi.mock("@/services/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/api")>();
  return {
    ...actual,
    getClaims: vi.fn(),
    getEvidence: vi.fn(),
    getReferences: vi.fn(),
    getSession: vi.fn(),
    submitVerification: vi.fn(),
  };
});

const scriptText = "<script>alert(1)</script>";
const session: SessionDetailOut = {
  id: "session-1",
  title: "Test submission",
  subject: "Computer Science",
  status: "completed",
  created_at: "2026-01-01T12:00:00Z",
  original_text: scriptText,
};

function makeReference(
  overrides: Partial<AcademicReferenceOut> = {},
): AcademicReferenceOut {
  return {
    id: "reference-1",
    session_id: "session-1",
    position: 0,
    raw_text: "Smith, J. (2020). A study. Example Journal.",
    parsed_authors: ["smith"],
    parsed_title: "A study",
    parsed_venue: "Example Journal",
    parsed_year: 2020,
    parsed_doi: null,
    parse_quality: "full",
    match_status: null,
    matched_record: null,
    field_checks: [],
    flags: [],
    in_text_markers: ["(Smith, 2020)"],
    notes: null,
    created_at: "2026-01-01T12:00:00Z",
    ...overrides,
  };
}

function makeReferences(
  status: ReferencesOut["references_status"],
  references: AcademicReferenceOut[] = [],
): ReferencesOut {
  return {
    references_status: status,
    counts: {
      matched: references.filter((reference) => reference.match_status === "matched")
        .length,
      partial: references.filter((reference) => reference.match_status === "partial")
        .length,
      not_located: references.filter(
        (reference) => reference.match_status === "not_located",
      ).length,
      not_checked: references.filter((reference) => reference.match_status === null)
        .length,
    },
    references,
  };
}

function makeClaim(overrides: Partial<ClaimOut> = {}): ClaimOut {
  return {
    id: "claim-1",
    session_id: "session-1",
    claim_text: "Alan Turing organised the conference.",
    source_sentence: "Alan Turing organised the conference and introduced AI.",
    context_sentence: "The Dartmouth Conference began in 1956.",
    position: 0,
    is_checkworthy: true,
    skip_reason: null,
    status: "extracted",
    created_at: "2026-01-01T12:00:00Z",
    claim_citations: [],
    ...overrides,
  };
}

function makeEvidence(
  overrides: Partial<EvidenceSourceOut> = {},
): EvidenceSourceOut {
  return {
    id: "evidence-1",
    claim_id: "claim-1",
    source_api: "crossref",
    external_id: "work-1",
    title: "Synthetic evidence title",
    authors: ["Ada Example"],
    institution: null,
    venue: "Synthetic Journal",
    year: 2020,
    doi: "10.1000/example",
    url: null,
    passage_text: "Synthetic evidence passage.",
    passage_origin: "abstract",
    passage_section_name: null,
    relevance_score: 0.6,
    credibility_score: 0.8,
    credibility_reason:
      "journal article base score 0.70; DOI adds 0.05; venue adds 0.05; citation count adds 0.08 (log-scaled).",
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
    ...overrides,
  };
}

describe("submission and results pages", () => {
  beforeEach(() => {
    navigation.id = "session-1";
    navigation.search = "";
    navigation.push.mockReset();
    navigation.replace.mockReset();
    vi.mocked(api.getClaims).mockReset();
    vi.mocked(api.getClaims).mockResolvedValue([]);
    vi.mocked(api.getEvidence).mockReset();
    vi.mocked(api.getEvidence).mockResolvedValue([]);
    vi.mocked(api.getReferences).mockReset();
    vi.mocked(api.getReferences).mockResolvedValue({
      references_status: "not_requested",
      counts: { matched: 0, partial: 0, not_located: 0, not_checked: 0 },
      references: [],
    });
    vi.mocked(api.getSession).mockReset();
    vi.mocked(api.submitVerification).mockReset();
  });

  it("shows the privacy notice and submits with external search off by default", async () => {
    const user = userEvent.setup();
    vi.mocked(api.submitVerification).mockResolvedValue(session);
    render(<VerifyPage />);

    const searchCheckbox = screen.getByRole("checkbox", {
      name: "Search academic sources for evidence (optional)",
    });
    expect(searchCheckbox).not.toBeChecked();
    expect(
      screen.getByText(/short search phrases derived from each claim/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/OpenAlex may also receive the full claim sentence/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/validated DOI identifiers may also be sent to OpenAlex/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("checkbox", {
        name: "Check the references in my text (optional)",
      }),
    ).not.toBeChecked();

    fireEvent.change(screen.getByLabelText("Text to verify"), {
      target: { value: "A factual claim with enough characters." },
    });
    await user.click(screen.getByRole("button", { name: "Verify Information" }));

    expect(api.submitVerification).toHaveBeenCalledWith({
      text: "A factual claim with enough characters.",
      title: null,
      subject: null,
      search_external_sources: false,
      check_references: false,
    });
    expect(navigation.push).toHaveBeenCalledWith("/results/session-1");
  });

  it("checks references independently and combines the results hints", async () => {
    const user = userEvent.setup();
    vi.mocked(api.submitVerification).mockResolvedValue(session);
    render(<VerifyPage />);

    expect(
      screen.getByText(/for each one \(up to 30 per submission\)/),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Text to verify"), {
      target: { value: "A factual claim with enough characters." },
    });
    const referenceCheckbox = screen.getByRole("checkbox", {
      name: "Check the references in my text (optional)",
    });
    expect(referenceCheckbox).not.toBeChecked();
    await user.click(referenceCheckbox);
    expect(
      screen.getByRole("checkbox", {
        name: "Search academic sources for evidence (optional)",
      }),
    ).not.toBeChecked();
    await user.click(
      screen.getByRole("button", { name: "Verify Information" }),
    );

    expect(api.submitVerification).toHaveBeenCalledWith({
      text: "A factual claim with enough characters.",
      title: null,
      subject: null,
      search_external_sources: false,
      check_references: true,
    });
    expect(navigation.push).toHaveBeenCalledWith("/results/session-1?refs=1");
  });

  it("submits opted-in searches and adds a non-secret results hint", async () => {
    const user = userEvent.setup();
    vi.mocked(api.submitVerification).mockResolvedValue(session);
    render(<VerifyPage />);

    fireEvent.change(screen.getByLabelText("Text to verify"), {
      target: { value: "A factual claim with enough characters." },
    });
    await user.click(
      screen.getByRole("checkbox", {
        name: "Search academic sources for evidence (optional)",
      }),
    );
    await user.click(
      screen.getByRole("checkbox", {
        name: "Check the references in my text (optional)",
      }),
    );
    await user.click(screen.getByRole("button", { name: "Verify Information" }));

    expect(api.submitVerification).toHaveBeenCalledWith(
      expect.objectContaining({
        search_external_sources: true,
        check_references: true,
      }),
    );
    expect(navigation.push).toHaveBeenCalledWith(
      "/results/session-1?search=1&refs=1",
    );
  });

  it("shows the friendly daily-search limit message for a quota response", async () => {
    const user = userEvent.setup();
    vi.mocked(api.submitVerification).mockRejectedValue(
      new api.ApiError(
        429,
        "rate_limit",
        "You have reached the daily limit for academic source searches. You can still submit text without searching.",
      ),
    );
    render(<VerifyPage />);

    fireEvent.change(screen.getByLabelText("Text to verify"), {
      target: { value: "A factual claim with enough characters." },
    });
    await user.click(
      screen.getByRole("checkbox", {
        name: "Search academic sources for evidence (optional)",
      }),
    );
    await user.click(screen.getByRole("button", { name: "Verify Information" }));

    expect(
      await screen.findByText(
        "You have reached the daily limit for academic source searches. You can still submit text without searching.",
      ),
    ).toBeInTheDocument();
  });

  it("shows the friendly reference-check quota message", async () => {
    const user = userEvent.setup();
    vi.mocked(api.submitVerification).mockRejectedValue(
      new api.ApiError(
        429,
        "rate_limit",
        "You have reached the daily limit for reference checks. You can still submit your text without checking references.",
      ),
    );
    render(<VerifyPage />);

    fireEvent.change(screen.getByLabelText("Text to verify"), {
      target: { value: "A factual claim with enough characters." },
    });
    await user.click(
      screen.getByRole("checkbox", {
        name: "Check the references in my text (optional)",
      }),
    );
    await user.click(
      screen.getByRole("button", { name: "Verify Information" }),
    );

    expect(
      await screen.findByText(
        "You have reached the daily limit for reference checks. You can still submit your text without checking references.",
      ),
    ).toBeInTheDocument();
  });

  it("disables submission below 20 characters and reports the live count", async () => {
    const user = userEvent.setup();
    render(<VerifyPage />);

    const textArea = screen.getByLabelText("Text to verify");
    await user.type(textArea, "only fourteen");

    expect(
      screen.getByText("13 / 20,000 characters (minimum 20)"),
    ).toBeInTheDocument();
    expect(screen.getByText("Enter at least 20 characters.")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Verify Information" }),
    ).toBeDisabled();
    expect(api.submitVerification).not.toHaveBeenCalled();
  });

  it("counts valid input and flags text over 20,000 characters", async () => {
    const user = userEvent.setup();
    render(<VerifyPage />);

    const textArea = screen.getByLabelText("Text to verify");
    await user.type(textArea, "a".repeat(25));

    expect(
      screen.getByText("25 / 20,000 characters (minimum 20)"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Verify Information" }),
    ).toBeEnabled();

    fireEvent.change(textArea, { target: { value: "x".repeat(20_001) } });

    expect(
      screen.getByText("20,001 / 20,000 characters (minimum 20)"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Text must be 20,000 characters or fewer."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Verify Information" }),
    ).toBeDisabled();
  });

  it("renders submitted script markup as plain text", async () => {
    vi.useFakeTimers();
    vi.mocked(api.getSession).mockResolvedValue(session);
    const { container } = render(<ResultsPage />);

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(screen.getByLabelText("Submitted original text")).toHaveTextContent(
      scriptText,
    );
    expect(container.querySelector("script")).toBeNull();
    expect(api.getClaims).toHaveBeenCalledWith("session-1");
    expect(
      screen.getByText("Skipped: external search was not requested"),
    ).toBeInTheDocument();
    expect(screen.getByText("3. Verifying claims")).toBeInTheDocument();
    expect(screen.getByText("4. Checking references")).toBeInTheDocument();
    expect(screen.getByText("No checkable factual claims were found")).toBeInTheDocument();
  });

  it("groups extracted claims and shows plain-language skipped reasons", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({ position: 0, claim_text: "First factual claim." }),
      makeClaim({
        id: "claim-2",
        position: 1,
        claim_text: "What year did the conference happen?",
        source_sentence: "What year did the conference happen?",
        context_sentence: null,
        is_checkworthy: false,
        skip_reason: "question",
      }),
      makeClaim({
        id: "claim-3",
        position: 2,
        claim_text: "Please explain it.",
        source_sentence: "Please explain it.",
        context_sentence: null,
        is_checkworthy: false,
        skip_reason: "instruction",
      }),
      makeClaim({
        id: "claim-4",
        position: 3,
        claim_text: "Second factual claim.",
      }),
    ]);

    render(<ResultsPage />);

    expect(
      await screen.findByText("2 claims found to check, 2 sentences not checked."),
    ).toBeInTheDocument();
    const cards = screen.getAllByRole("article");
    expect(cards).toHaveLength(2);
    expect(cards[0]).toHaveTextContent("First factual claim.");
    expect(cards[1]).toHaveTextContent("Second factual claim.");
    expect(cards[0]).toHaveTextContent("Not searched");
    expect(screen.queryByText("Supported")).not.toBeInTheDocument();
    expect(screen.queryByText("Contradicted")).not.toBeInTheDocument();
    expect(screen.queryByText("Insufficient")).not.toBeInTheDocument();

    await userEvent.setup().click(screen.getByRole("button", { name: /Not checked/ }));
    expect(
      screen.getByText("A question, not a statement of fact"),
    ).toBeInTheDocument();
    expect(screen.getByText("An instruction")).toBeInTheDocument();
    expect(
      screen.getByText("External search was not requested; no evidence was collected."),
    ).toBeInTheDocument();
  });

  it("shows live retrieval progress from claim statuses", async () => {
    vi.mocked(api.getSession).mockResolvedValue({
      ...session,
      status: "processing",
    });
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({ status: "retrieved" }),
      makeClaim({ id: "claim-2", position: 1, status: "extracted" }),
    ]);

    navigation.search = "?search=1";
    render(<ResultsPage />);

    expect(await screen.findByText("Searched 1 of 2 claims")).toBeInTheDocument();
    expect(screen.getByText("2. Retrieving evidence")).toBeInTheDocument();
  });

  it("shows finished-claim evidence while other claims are retrieving", async () => {
    vi.useFakeTimers();
    navigation.search = "?search=1";
    vi.mocked(api.getSession).mockResolvedValue({
      ...session,
      status: "processing",
    });
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({ status: "retrieved" }),
      makeClaim({
        id: "claim-2",
        position: 1,
        claim_text: "A second factual claim.",
        status: "retrieving",
      }),
      makeClaim({
        id: "claim-3",
        position: 2,
        claim_text: "A third factual claim.",
        status: "extracted",
      }),
    ]);
    vi.mocked(api.getEvidence).mockResolvedValue([
      {
        claim_id: "claim-1",
        claim_status: "retrieved",
        evidence: [makeEvidence()],
      },
    ] satisfies ClaimEvidenceOut[]);

    const { container } = render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(
      screen.queryByRole("heading", { name: "Synthetic evidence title" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Searching...")).toBeInTheDocument();
    expect(screen.getByText("Waiting to be searched")).toBeInTheDocument();
    const expandEvidence = screen.getByRole("button", {
      name: "Show evidence (1)",
    });
    expect(expandEvidence).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(expandEvidence);
    expect(expandEvidence).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Synthetic evidence title")).toBeInTheDocument();
    const owningCard = container.querySelector("#claim-1");
    expect(owningCard).toContainElement(
      screen.getByRole("heading", { name: "Evidence for claim 1" }),
    );
    expect(container.textContent).not.toMatch(
      /\b(supported|contradicted|insufficient|verified)\b/i,
    );
    expect(api.getEvidence).toHaveBeenCalledWith("session-1");
  });

  it("keeps the current page and expanded claim card during retrieval polling updates", async () => {
    vi.useFakeTimers();
    navigation.search = "?search=1";
    vi.mocked(api.getSession).mockResolvedValue({
      ...session,
      status: "processing",
    });
    const initialClaims = Array.from({ length: 22 }, (_, index) =>
      makeClaim({
        id: `claim-${index + 1}`,
        position: index,
        status: index < 10 ? "retrieving" : "extracted",
        claim_text: `Claim text ${index + 1}`,
      }),
    );
    const updatedClaims = initialClaims.map((claim, index) =>
      index === 0 ? { ...claim, status: "retrieved" as const } : { ...claim },
    );
    vi.mocked(api.getClaims)
      .mockResolvedValueOnce(initialClaims)
      .mockResolvedValue(updatedClaims);
    vi.mocked(api.getEvidence).mockResolvedValue([]);

    const { container } = render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(screen.getByText("Page 1 of 3 · Claims 1 to 10 of 22")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 3 of 3 · Claims 21 to 22 of 22")).toBeInTheDocument();
    const lastClaim = container.querySelector("#claim-22");
    expect(lastClaim).not.toBeNull();
    const expandButtons = screen.getAllByRole("button", { name: "Show evidence (0)" });
    fireEvent.click(expandButtons[expandButtons.length - 1]);
    expect(screen.getByRole("heading", { name: "Evidence for claim 22" })).toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000);
    });
    expect(screen.getByText("Page 3 of 3 · Claims 21 to 22 of 22")).toBeInTheDocument();
    expect(container.querySelector("#claim-22")).toContainElement(
      screen.getByRole("heading", { name: "Evidence for claim 22" }),
    );
    expect(
      within(container.querySelector("#claim-22") as HTMLElement).getByRole(
        "button",
        { name: "Hide evidence" },
      ),
    ).toHaveAttribute("aria-expanded", "true");
  });

  it("polls claim statuses during processing and stops after completion", async () => {
    vi.useFakeTimers();
    navigation.search = "?search=1";
    vi.mocked(api.getSession)
      .mockResolvedValueOnce({ ...session, status: "processing" })
      .mockResolvedValueOnce(session);
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({ status: "retrieving" }),
    ]);

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(api.getClaims).toHaveBeenCalledOnce();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000);
    });
    const callsAfterCompletion = vi.mocked(api.getClaims).mock.calls.length;
    const evidenceCallsAfterCompletion = vi.mocked(api.getEvidence).mock.calls.length;
    expect(callsAfterCompletion).toBeGreaterThanOrEqual(2);
    expect(evidenceCallsAfterCompletion).toBeGreaterThan(0);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(6_000);
    });
    expect(api.getClaims).toHaveBeenCalledTimes(callsAfterCompletion);
    expect(api.getEvidence).toHaveBeenCalledTimes(evidenceCallsAfterCompletion);
  });

  it("shows claim retrieval statuses and plain-text evidence without verdict wording", async () => {
    navigation.search = "?search=1";
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({ status: "retrieved" }),
      makeClaim({
        id: "claim-2",
        position: 1,
        claim_text: "Second factual claim.",
        status: "no_evidence",
      }),
      makeClaim({
        id: "claim-3",
        position: 2,
        claim_text: "Third factual claim.",
        status: "failed",
      }),
      makeClaim({
        id: "claim-4",
        position: 3,
        claim_text: "Fourth factual claim.",
        status: "extracted",
      }),
    ]);
    vi.mocked(api.getEvidence).mockResolvedValue([
      {
        claim_id: "claim-1",
        claim_status: "retrieved",
        evidence: [makeEvidence()],
      },
      { claim_id: "claim-2", claim_status: "no_evidence", evidence: [] },
      { claim_id: "claim-3", claim_status: "failed", evidence: [] },
      { claim_id: "claim-4", claim_status: "extracted", evidence: [] },
    ] satisfies ClaimEvidenceOut[]);

    const { container } = render(<ResultsPage />);

    expect(await screen.findByText("1 source found")).toBeInTheDocument();
    const expandButtons = screen.getAllByRole("button", {
      name: /^Show evidence/,
    });
    for (const button of expandButtons) {
      await userEvent.setup().click(button);
    }
    expect(screen.getByText("1 source found")).toBeInTheDocument();
    expect(
      screen.getByText(
        "No relevant sources were found. This does not mean the claim is wrong.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText("The search could not be completed for this claim."),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Not searched", { selector: "span" })).toHaveLength(1);
    expect(api.getEvidence).toHaveBeenCalledWith("session-1");

    expect(await screen.findByText("Synthetic evidence title")).toBeInTheDocument();
    expect(screen.getByText("Synthetic evidence passage.")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Topic match shows how closely a passage's wording relates to the claim. It does not mean the passage supports or contradicts it.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "journal article; DOI metadata available; publication venue available; citation data available",
      ),
    ).toBeInTheDocument();
    expect(container.textContent).not.toContain("0.70");
    expect(container.textContent).not.toMatch(/relevance/i);
    expect(container.querySelector("script")).toBeNull();
    expect(container.textContent).not.toMatch(
      /\b(supported|contradicted|insufficient|verified)\b/i,
    );
    expect(
      screen.getByRole("heading", { name: "Evidence for claim 1" }),
    ).toBeInTheDocument();
  });

  it("shows a retryable error when the evidence request fails", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockResolvedValue([makeClaim()]);
    vi.mocked(api.getEvidence)
      .mockRejectedValueOnce(new Error("private evidence failure"))
      .mockResolvedValueOnce([]);

    render(<ResultsPage />);

    expect(
      await screen.findByText(
        "We couldn’t load evidence for this submission. Please try again.",
      ),
    ).toBeInTheDocument();
    await userEvent.setup().click(
      screen.getByRole("button", { name: "Retry evidence" }),
    );
    expect(
      await screen.findByText(
        "External search was not requested; no evidence was collected.",
      ),
    ).toBeInTheDocument();
  });

  it("shows a friendly empty state when there are no checkworthy claims", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({
        claim_text: "What year did it happen?",
        source_sentence: "What year did it happen?",
        context_sentence: null,
        is_checkworthy: false,
        skip_reason: "question",
      }),
    ]);

    render(<ResultsPage />);

    expect(
      await screen.findByText("No checkable factual claims were found"),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Paste a factual passage" })).toHaveAttribute(
      "href",
      "/verify",
    );
    expect(screen.getByText("0 claims found to check, 1 sentences not checked.")).toBeInTheDocument();
  });

  it("shows plain-language reasons for first-person and document-meta sentences", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({
        claim_text: "I will review the findings.",
        source_sentence: "I will review the findings.",
        context_sentence: null,
        is_checkworthy: false,
        skip_reason: "first_person",
      }),
      makeClaim({
        id: "claim-2",
        claim_text: "In this section, the study reviews prior work.",
        source_sentence: "In this section, the study reviews prior work.",
        context_sentence: null,
        is_checkworthy: false,
        skip_reason: "meta",
      }),
    ]);

    render(<ResultsPage />);

    await userEvent.setup().click(
      await screen.findByRole("button", { name: /Not checked/ }),
    );
    expect(
      screen.getByText("A statement about the writer, not a checkable fact"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Text about the document itself, not a fact"),
    ).toBeInTheDocument();
  });

  it("shows a generic failed message and keeps delete available", async () => {
    vi.mocked(api.getSession).mockResolvedValue({
      ...session,
      status: "failed",
    });

    render(<ResultsPage />);

    expect(
      await screen.findByText("We could not process this submission. Please try again."),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to verification" })).toHaveAttribute(
      "href",
      "/verify",
    );
    expect(screen.getByRole("button", { name: "Delete verification" })).toBeInTheDocument();
    expect(screen.queryByText(/Traceback|INTERNAL_SECRET|stack trace/i)).not.toBeInTheDocument();
    expect(api.getClaims).not.toHaveBeenCalled();
  });

  it("retries a failed claims request through ErrorBanner", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims)
      .mockRejectedValueOnce(new Error("private backend details"))
      .mockResolvedValueOnce([makeClaim()]);
    const user = userEvent.setup();

    render(<ResultsPage />);

    expect(
      await screen.findByText("We couldn’t load the extracted claims. Please try again."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry claims" }));
    expect(await screen.findByText("Alan Turing organised the conference.")).toBeInTheDocument();
    expect(api.getClaims).toHaveBeenCalledTimes(2);
  });

  it("stops polling when the session completes", async () => {
    vi.useFakeTimers();
    const pending = { ...session, status: "pending" };
    vi.mocked(api.getSession)
      .mockResolvedValueOnce(pending)
      .mockResolvedValueOnce(session);
    vi.mocked(api.getClaims).mockResolvedValue([]);

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000);
    });

    expect(api.getSession).toHaveBeenCalledTimes(2);
    expect(api.getClaims).toHaveBeenCalledOnce();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(6_000);
    });
    expect(api.getSession).toHaveBeenCalledTimes(2);
  });

  it("stops polling when the session fails", async () => {
    vi.useFakeTimers();
    const pending = { ...session, status: "pending" };
    const failed = { ...session, status: "failed" };
    vi.mocked(api.getSession)
      .mockResolvedValueOnce(pending)
      .mockResolvedValueOnce(failed);

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000);
    });

    expect(
      screen.getByText("We could not process this submission. Please try again."),
    ).toBeInTheDocument();
    expect(api.getSession).toHaveBeenCalledTimes(2);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(6_000);
    });
    expect(api.getSession).toHaveBeenCalledTimes(2);
    expect(api.getClaims).not.toHaveBeenCalled();
  });

  it("stops polling after two minutes and shows the timeout message", async () => {
    vi.useFakeTimers();
    let sessionCallCount = 0;
    vi.mocked(api.getSession).mockImplementation(async () => {
      sessionCallCount += 1;
      return { ...session, status: "pending" };
    });

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(120_000);
    });

    expect(
      screen.getByText(
        "This is taking longer than expected. You can leave this page and check History later.",
      ),
    ).toBeInTheDocument();
    const callCount = sessionCallCount;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(4_000);
    });
    expect(sessionCallCount).toBe(callCount);
  });

  it("allows four minutes for an opted-in search before timing out", async () => {
    vi.useFakeTimers();
    navigation.search = "?search=1";
    vi.mocked(api.getSession).mockImplementation(async () => ({
      ...session,
      status: "processing",
    }));

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(239_999);
    });
    expect(
      screen.queryByText(
        "This is taking longer than expected. You can leave this page and check History later.",
      ),
    ).not.toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(
      screen.getByText(
        "This is taking longer than expected. You can leave this page and check History later.",
      ),
    ).toBeInTheDocument();
  });

  it.each([
    ["pending", "Checking references..."],
    ["processing", "Checking references..."],
    ["done", "Done"],
    ["failed", "The reference check could not be completed"],
  ] as const)(
    "shows the reference processing step for %s",
    async (referencesStatus, label) => {
      vi.mocked(api.getSession).mockResolvedValue(session);
      vi.mocked(api.getReferences).mockResolvedValue(
        makeReferences(referencesStatus),
      );

      render(<ResultsPage />);

      expect(await screen.findByText(label)).toBeInTheDocument();
    },
  );

  it("shows found references that were not requested and preserves returned order", async () => {
    const references = [
      makeReference({ id: "first", position: 0, raw_text: "First reference." }),
      makeReference({ id: "second", position: 1, raw_text: "Second reference." }),
    ];
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getReferences).mockResolvedValue(
      makeReferences("not_requested", references),
    );

    render(<ResultsPage />);

    expect(
      await screen.findByText(
        "2 references were found in your text. They were not checked because you did not ask for reference checking.",
      ),
    ).toBeInTheDocument();
    const cards = screen.getAllByRole("article");
    expect(cards).toHaveLength(2);
    expect(cards[0]).toHaveTextContent("First reference.");
    expect(cards[1]).toHaveTextContent("Second reference.");
    expect(screen.getAllByText("Not checked")).toHaveLength(2);
  });

  it("shows the empty references message after completion", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getReferences).mockResolvedValue(makeReferences("done"));

    render(<ResultsPage />);

    expect(
      await screen.findByText("No reference list was found in your text."),
    ).toBeInTheDocument();
  });

  it("counts claim-level in-text citations when the reference list is empty", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({
        claim_citations: [
          {
            id: "citation-1",
            claim_id: "claim-1",
            raw_marker: "(Smith, 2020)",
            authors: ["Smith"],
            year: 2020,
          },
          {
            id: "citation-2",
            claim_id: "claim-1",
            raw_marker: "(Jones, 2021)",
            authors: ["Jones"],
            year: 2021,
          },
        ],
      }),
    ]);
    vi.mocked(api.getReferences).mockResolvedValue(makeReferences("done"));

    render(<ResultsPage />);

    expect(
      await screen.findByText(
        "2 in-text citations were found, but no reference list was found, so they could not be checked.",
      ),
    ).toBeInTheDocument();
  });

  it("retries a failed references request", async () => {
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getReferences)
      .mockRejectedValueOnce(new Error("private reference failure"))
      .mockResolvedValueOnce(makeReferences("not_requested"));

    render(<ResultsPage />);

    expect(
      await screen.findByText(
        "We couldn’t load references for this submission. Please try again.",
      ),
    ).toBeInTheDocument();
    await userEvent.setup().click(
      screen.getByRole("button", { name: "Retry references" }),
    );
    expect(
      await screen.findByText("No reference list was found in your text."),
    ).toBeInTheDocument();
    expect(api.getReferences).toHaveBeenCalledTimes(2);
  });

  it("keeps claims visible while references are processing", async () => {
    vi.useFakeTimers();
    navigation.search = "?search=1&refs=1";
    vi.mocked(api.getSession).mockResolvedValue({
      ...session,
      status: "processing",
    });
    vi.mocked(api.getClaims).mockResolvedValue([
      makeClaim({ status: "retrieving" }),
    ]);
    vi.mocked(api.getEvidence).mockResolvedValue([]);
    vi.mocked(api.getReferences).mockResolvedValue(
      makeReferences("processing", [makeReference()]),
    );

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(
      screen.getByText("Alan Turing organised the conference."),
    ).toBeInTheDocument();
    expect(screen.getByText("Checking references...")).toBeInTheDocument();
    expect(api.getClaims).toHaveBeenCalledWith("session-1");
    expect(api.getReferences).toHaveBeenCalledWith("session-1");
  });

  it("shows completed references while the claims request is still pending", async () => {
    vi.useFakeTimers();
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getClaims).mockReturnValue(new Promise(() => {}));
    vi.mocked(api.getReferences).mockResolvedValue(
      makeReferences("done", [
        makeReference({
          match_status: "matched",
          matched_record: { title: "Found publication", year: 2020 },
        }),
      ]),
    );

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(screen.getByText("Loading extracted claims…")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getByText("Found publication")).toBeInTheDocument();
  });

  it.each(["done", "failed"] as const)(
    "stops reference polling when the response is %s",
    async (referencesStatus) => {
      vi.useFakeTimers();
      vi.mocked(api.getSession).mockResolvedValue(session);
      vi.mocked(api.getReferences).mockResolvedValue(
        makeReferences(referencesStatus),
      );

      render(<ResultsPage />);
      await act(async () => {
        await Promise.resolve();
        await Promise.resolve();
        await Promise.resolve();
      });
      expect(api.getReferences).toHaveBeenCalledOnce();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(6_000);
      });
      expect(api.getReferences).toHaveBeenCalledOnce();
    },
  );

  it("stops reference polling at the four-minute cap", async () => {
    vi.useFakeTimers();
    navigation.search = "?refs=1";
    vi.mocked(api.getSession).mockResolvedValue(session);
    vi.mocked(api.getReferences).mockResolvedValue(
      makeReferences("processing", [makeReference()]),
    );

    render(<ResultsPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(239_999);
    });
    expect(
      screen.queryByText(
        "This is taking longer than expected. You can leave this page and check History later.",
      ),
    ).not.toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(
      screen.getByText(
        "This is taking longer than expected. You can leave this page and check History later.",
      ),
    ).toBeInTheDocument();
    const callsAtCap = vi.mocked(api.getReferences).mock.calls.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(4_000);
    });
    expect(api.getReferences).toHaveBeenCalledTimes(callsAtCap);
  });

  afterEach(() => {
    vi.useRealTimers();
  });
});
