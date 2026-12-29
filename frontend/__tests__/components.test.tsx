import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import ClaimCard from "@/components/ClaimCard";
import EvidenceCard from "@/components/EvidenceCard";
import ErrorBanner from "@/components/ErrorBanner";
import StatusBadge from "@/components/StatusBadge";
import ProfilePage from "@/app/(app)/profile/page";
import * as api from "@/services/api";
import type { ClaimOut, EvidenceSourceOut } from "@/types/verification";

const navigation = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
}));

const authState = vi.hoisted(() => ({
  user: {
    id: "user-1",
    email: "student@example.test",
    full_name: "Test Student",
    role: "student",
  },
  loading: false,
  error: null,
  refreshUser: vi.fn(),
  clearUser: vi.fn(),
}));

const scriptClaim: ClaimOut = {
  id: "claim-script",
  session_id: "session-1",
  claim_text: "<script>alert(1)</script>",
  source_sentence: "<script>alert(1)</script>",
  context_sentence: null,
  position: 0,
  is_checkworthy: true,
  skip_reason: null,
  status: "extracted",
  created_at: "2026-01-01T12:00:00Z",
  claim_citations: [],
};

function claimCardProps(
  claim: ClaimOut = scriptClaim,
  overrides: Partial<ComponentProps<typeof ClaimCard>> = {},
): ComponentProps<typeof ClaimCard> {
  return {
    claim,
    claimNumber: 1,
    totalClaims: 1,
    expanded: false,
    onExpandedChange: vi.fn(),
    claimStatus: "extracted",
    evidence: [],
    evidenceLoaded: true,
    evidenceLoading: false,
    isEligible: true,
    isProcessing: false,
    searchRequested: true,
    ...overrides,
  };
}

function renderClaimCard(
  claim: ClaimOut = scriptClaim,
  overrides: Partial<ComponentProps<typeof ClaimCard>> = {},
) {
  return render(<ClaimCard {...claimCardProps(claim, overrides)} />);
}

function makeEvidence(
  overrides: Partial<EvidenceSourceOut> = {},
): EvidenceSourceOut {
  return {
    id: "evidence-1",
    claim_id: "claim-1",
    source_api: "crossref",
    external_id: "work-1",
    title: "Evidence title",
    authors: ["Ada One", "Ben Two", "Cy Three", "Dee Four"],
    institution: null,
    venue: "Journal of Examples",
    year: 2020,
    doi: null,
    url: null,
    passage_text: "Relevant evidence passage.",
    passage_origin: "abstract",
    passage_section_name: null,
    relevance_score: 0.6,
    credibility_score: 0.8,
    credibility_reason: "Peer-reviewed journal article.",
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

vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
}));

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => authState,
}));

vi.mock("@/services/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/api")>();
  return {
    ...actual,
    deleteAccount: vi.fn(),
  };
});

describe("shared components and profile deletion", () => {
  beforeEach(() => {
    navigation.push.mockReset();
    navigation.replace.mockReset();
    authState.clearUser.mockReset();
    authState.refreshUser.mockReset();
    vi.mocked(api.deleteAccount).mockReset();
    vi.mocked(api.deleteAccount).mockResolvedValue(undefined);
  });

  it.each([
    ["pending", "Pending"],
    ["processing", "Processing"],
    ["completed", "Completed"],
    ["failed", "Failed"],
  ])("shows the text label for %s status", (status, label) => {
    render(<StatusBadge status={status} />);

    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("keeps a claim collapsed by default and renders submitted text as plain text", () => {
    const { container } = renderClaimCard();

    expect(screen.getByRole("heading", { name: "Claim 1 of 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show evidence (0)" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(container.textContent).toContain("<script>alert(1)</script>");
    expect(container.querySelector("script")).toBeNull();
  });

  it("builds a safe Google Scholar link from claim text without citation markers", () => {
    const claimText = 'A "study" & effects in Café by José (Bamgbose, 2011) [3].';
    const { container } = renderClaimCard(
      { ...scriptClaim, claim_text: claimText },
      { expanded: true },
    );
    const link = screen.getByRole("link", {
      name: "Search this claim on Google Scholar",
    });

    expect(link).toHaveAttribute(
      "href",
      `https://scholar.google.com/scholar?q=${encodeURIComponent(
        'A "study" & effects in Café by José .',
      )}`,
    );
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(
      screen.getByText(
        "Opens Google Scholar in your browser. VerifAI does not send anything to Google.",
      ),
    ).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
  });

  it("removes citations before truncating Scholar searches and omits the link for skipped claims", () => {
    const longClaim = `${"A".repeat(190)} (Smith, 2011) ${"B".repeat(30)}`;
    const { rerender } = render(
      <ClaimCard
        {...claimCardProps(
          { ...scriptClaim, claim_text: longClaim },
          { expanded: true },
        )}
      />,
    );
    const link = screen.getByRole("link", {
      name: "Search this claim on Google Scholar",
    });
    expect(new URL(link.getAttribute("href") ?? "").searchParams.get("q")).toBe(
      `${"A".repeat(190)} ${"B".repeat(9)}`,
    );

    rerender(
      <ClaimCard
        {...claimCardProps(
          { ...scriptClaim, is_checkworthy: false, skip_reason: "opinion" },
          { expanded: true },
        )}
      />,
    );
    expect(
      screen.queryByRole("link", { name: "Search this claim on Google Scholar" }),
    ).not.toBeInTheDocument();
  });

  it("renders evidence text as plain text and ignores unsafe URLs", () => {
    const unsafeEvidence = makeEvidence({
      title: "<script>alert(1)</script>",
      passage_text: "<script>alert(1)</script>",
      url: "javascript:alert(1)",
    });

    const { container } = render(<EvidenceCard evidence={unsafeEvidence} />);

    expect(container.querySelector("script")).toBeNull();
    expect(screen.getAllByText("<script>alert(1)</script>")).toHaveLength(2);
    expect(
      screen.getByRole("heading", { name: "Relevant passage" }).parentElement,
    ).toHaveTextContent("<script>alert(1)</script>");
    expect(screen.queryByRole("link", { name: "View source" })).not.toBeInTheDocument();
  });

  it("labels evidence with its owning claim when displayed in isolation", () => {
    render(<EvidenceCard evidence={makeEvidence()} claimNumber={3} />);
    expect(screen.getByText("Claim 3")).toBeInTheDocument();
  });

  it.each([
    [
      makeEvidence({
        passage_origin: "full_text",
        passage_section_name: "Methods",
      }),
      "Excerpt from the paper's full text (section: Methods)",
    ],
    [
      makeEvidence({ passage_origin: "abstract" }),
      "From the abstract",
    ],
    [
      makeEvidence({ passage_origin: "title", title_only: true }),
      "Only the title was available",
    ],
  ])("renders the evidence origin label", (evidence, label) => {
    render(<EvidenceCard evidence={evidence} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("omits a missing full-text section name from the origin label", () => {
    render(
      <EvidenceCard
        evidence={makeEvidence({
          passage_origin: "full_text",
          passage_section_name: null,
        })}
      />,
    );
    expect(
      screen.getByText("Excerpt from the paper's full text"),
    ).toBeInTheDocument();
  });

  it("renders only safe source links and truncates long author lists", () => {
    const { rerender } = render(
      <EvidenceCard evidence={makeEvidence({ url: "https://example.org/paper" })} />,
    );
    expect(screen.getByRole("link", { name: "View source" })).toHaveAttribute(
      "href",
      "https://example.org/paper",
    );
    expect(screen.getByRole("link", { name: "View source" })).toHaveAttribute(
      "rel",
      "noopener noreferrer",
    );
    expect(screen.getByText("Ada One, Ben Two, Cy Three, et al.")).toBeInTheDocument();

    rerender(
      <EvidenceCard
        evidence={makeEvidence({
          doi: "10.1000/example",
          url: "javascript:alert(1)",
        })}
      />,
    );
    expect(screen.getByRole("link", { name: "View source" })).toHaveAttribute(
      "href",
      "https://doi.org/10.1000/example",
    );
  });

  it.each([
    [0.6, "Topic match: High"],
    [0.4, "Topic match: Medium"],
    [0.3999, "Topic match: Low"],
  ])("labels topic match %.4f without rendering numeric scores", (score, label) => {
    const { container } = render(
      <EvidenceCard evidence={makeEvidence({ relevance_score: score })} />,
    );

    expect(screen.getByText(label)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/\b0\.(?:6|4|3999)\b/);
  });

  it("shows evidence warnings and the duplicate-source note as text", () => {
    render(
      <EvidenceCard
        evidence={makeEvidence({
          is_retracted: true,
          title_only: true,
          flags: ["preprint"],
          matches_cited_hint: true,
          credibility_reason:
            "journal article base score 0.70; DOI adds 0.05; venue adds 0.05; citation count adds 0.08 (log-scaled).",
          also_found_in: ["openalex", "europe_pmc"],
        })}
      />,
    );

    expect(screen.getByText("Reported retracted")).toBeInTheDocument();
    expect(
      screen.getByText("Only the title was available, so this is weak evidence"),
    ).toBeInTheDocument();
    expect(screen.getByText("Preprint (not peer reviewed)")).toBeInTheDocument();
    expect(
      screen.getByText("Matches the author and year cited in your text"),
    ).toBeInTheDocument();
    expect(screen.getByText("Also found in: OpenAlex, Europe PMC")).toBeInTheDocument();
    expect(
      screen.getByText(
        "journal article; DOI metadata available; publication venue available; citation data available",
      ),
    ).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/0\.70|0\.05|0\.08/);
  });

  it("hides internal source metadata flags and missing citation-count details", () => {
    const { container } = render(
      <EvidenceCard
        evidence={makeEvidence({
          flags: ["unknown_type", "no_citation_count"],
          credibility_reason:
            "unknown work type base score 0.30; missing citation count.",
        })}
      />,
    );

    expect(container.textContent).not.toMatch(
      /unknown_type|unknown work type|no_citation_count|no citation count/i,
    );
    expect(screen.getByText("Topic match: High")).toBeInTheDocument();
  });

  it("shows an ErrorBanner message and invokes its retry action", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    render(
      <ErrorBanner
        message="Please try again."
        onRetry={onRetry}
        retryLabel="Try again"
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Please try again.");
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("requires the exact DELETE text before sending the account deletion request", async () => {
    const user = userEvent.setup();
    render(<ProfilePage />);

    expect(screen.getByText("Test Student")).toBeInTheDocument();
    const confirmation = screen.getByLabelText("Type DELETE to confirm");
    const deleteButton = screen.getByRole("button", { name: "Delete account" });

    await user.type(confirmation, "delete");
    expect(deleteButton).toBeDisabled();
    await user.click(deleteButton);
    expect(api.deleteAccount).not.toHaveBeenCalled();

    await user.clear(confirmation);
    await user.type(confirmation, "DELETE");
    expect(deleteButton).toBeEnabled();
    await user.click(deleteButton);

    await waitFor(() => {
      expect(api.deleteAccount).toHaveBeenCalledOnce();
      expect(authState.clearUser).toHaveBeenCalledOnce();
      expect(navigation.replace).toHaveBeenCalledWith("/?accountDeleted=1");
    });
  });

  it("explains external-search privacy and third-party logs on the profile", () => {
    render(<ProfilePage />);

    expect(
      screen.getByText(/short search phrases derived from each claim/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/OpenAlex may also receive the full claim sentence/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/not any copies held in third-party services’ own logs/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/for each one \(up to 30 per submission\)/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Reference checks are limited to 10 submissions per day/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/removes stored evidence and reference results from VerifAI/),
    ).toBeInTheDocument();
  });
});
