export interface RegisterIn {
  email: string;
  full_name: string;
  password: string;
}

export interface LoginIn {
  email: string;
  password: string;
}

export interface TokenOut {
  access_token: string;
  token_type: string;
}

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface SubmissionIn {
  text: string;
  title?: string | null;
  subject?: string | null;
  search_external_sources?: boolean;
  check_references?: boolean;
}

export interface SessionOut {
  id: string;
  title: string | null;
  subject: string | null;
  status: string;
  created_at: string;
}

export interface SessionDetailOut extends SessionOut {
  original_text: string;
}

export interface ClaimOut {
  id: string;
  session_id: string;
  claim_text: string;
  source_sentence: string;
  context_sentence: string | null;
  position: number;
  is_checkworthy: boolean;
  skip_reason: string | null;
  status: ClaimStatus;
  created_at: string;
  claim_citations: ClaimCitationOut[];
}

export interface ClaimCitationOut {
  id: string;
  claim_id: string;
  raw_marker: string;
  authors: string[];
  year: number | null;
}

export type ClaimStatus =
  | "extracted"
  | "retrieving"
  | "retrieved"
  | "no_evidence"
  | "failed";

export type EvidenceSourceApi =
  | "crossref"
  | "openalex"
  | "semantic_scholar"
  | "europe_pmc";

export interface EvidenceSourceOut {
  id: string;
  claim_id: string;
  source_api: EvidenceSourceApi;
  external_id: string;
  title: string;
  authors: string[];
  institution: string | null;
  venue: string | null;
  year: number | null;
  doi: string | null;
  url: string | null;
  passage_text: string | null;
  passage_origin: "abstract" | "full_text" | "title";
  passage_section_name: string | null;
  relevance_score: number | null;
  credibility_score: number | null;
  credibility_reason: string | null;
  work_type: string | null;
  cited_by_count: number | null;
  is_retracted: boolean;
  also_found_in: EvidenceSourceApi[];
  embedding_score: number | null;
  lexical_score: number | null;
  flags: string[];
  title_only: boolean;
  matches_cited_hint: boolean;
  rank: number;
  retrieved_at: string;
}

export interface ClaimEvidenceOut {
  claim_id: string;
  claim_status: ClaimStatus;
  evidence: EvidenceSourceOut[];
}

export type ReferenceCheckStatus =
  | "not_requested"
  | "pending"
  | "processing"
  | "done"
  | "failed";

export type ReferenceMatchStatus = "matched" | "partial" | "not_located";

export type ReferenceFieldName = "title" | "authors" | "year" | "venue" | "doi";

export type ReferenceFieldResult = "match" | "partial" | "different" | "unknown";

export type ReferenceFieldValue = string | number | string[] | null;

export interface ReferenceFieldCheck {
  field: ReferenceFieldName;
  cited_value: ReferenceFieldValue;
  found_value: ReferenceFieldValue;
  result: ReferenceFieldResult;
  similarity: number | null;
  threshold: number | null;
}

export interface AcademicReferenceOut {
  id: string;
  session_id: string;
  position: number;
  raw_text: string;
  parsed_authors: string[];
  parsed_title: string | null;
  parsed_venue: string | null;
  parsed_year: number | null;
  parsed_doi: string | null;
  parse_quality: string;
  match_status: ReferenceMatchStatus | null;
  matched_record: Record<string, unknown> | null;
  field_checks: ReferenceFieldCheck[];
  flags: string[];
  in_text_markers: string[];
  notes: string | null;
  created_at: string;
}

export interface ReferenceCounts {
  matched: number;
  partial: number;
  not_located: number;
  not_checked: number;
}

export interface ReferencesOut {
  references_status: ReferenceCheckStatus;
  counts: ReferenceCounts;
  references: AcademicReferenceOut[];
}
