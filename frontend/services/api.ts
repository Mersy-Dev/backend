import type {
  LoginIn,
  ClaimOut,
  ClaimEvidenceOut,
  ReferencesOut,
  RegisterIn,
  SessionDetailOut,
  SessionOut,
  SubmissionIn,
  UserOut,
} from "@/types/verification";

export type ApiErrorKind =
  | "unauthorized"
  | "rate_limit"
  | "validation"
  | "http"
  | "network"
  | "configuration";

export const API_UNAVAILABLE_MESSAGE =
  "VerifAI is temporarily unavailable. Please try again shortly.";
export const SEARCH_QUOTA_MESSAGE =
  "You have reached the daily limit for academic source searches. You can still submit text without searching.";
export const REFERENCE_QUOTA_MESSAGE =
  "You have reached the daily limit for reference checks. You can still submit your text without checking references.";

export class ApiError extends Error {
  readonly status: number;
  readonly kind: ApiErrorKind;
  readonly fieldErrors: Readonly<Record<string, readonly string[]>>;

  constructor(
    status: number,
    kind: ApiErrorKind,
    message: string,
    fieldErrors: Readonly<Record<string, readonly string[]>> = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.kind = kind;
    this.fieldErrors = fieldErrors;
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "DELETE";
  body?: object;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function getDetail(body: unknown): string | undefined {
  if (!isRecord(body)) {
    return undefined;
  }

  const detail = body.detail;
  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail.flatMap((entry) =>
      isRecord(entry) && typeof entry.msg === "string" ? [entry.msg] : [],
    );
    return messages.length > 0 ? messages.join("; ") : undefined;
  }

  return undefined;
}

function getFieldErrors(body: unknown): Readonly<Record<string, readonly string[]>> {
  if (!isRecord(body) || !Array.isArray(body.detail)) {
    return {};
  }

  const fieldErrors: Record<string, string[]> = {};
  for (const entry of body.detail) {
    if (
      !isRecord(entry) ||
      !Array.isArray(entry.loc) ||
      typeof entry.msg !== "string"
    ) {
      continue;
    }

    const location = entry.loc.filter(
      (part): part is string | number => typeof part === "string" || typeof part === "number",
    );
    const fieldPath = location
      .filter((part) => part !== "body" && part !== "query" && part !== "path")
      .join(".");
    if (!fieldPath) {
      continue;
    }

    fieldErrors[fieldPath] = [...(fieldErrors[fieldPath] ?? []), entry.msg];
  }

  return fieldErrors;
}

function notifyUnauthorized(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("verifai:unauthorized"));
  }
}

function createApiError(status: number, body: unknown): ApiError {
  const backendUnavailable = status === 502 || status === 503 || status === 504;
  const kind: ApiErrorKind =
    status === 401
      ? "unauthorized"
      : status === 429
        ? "rate_limit"
        : status === 422
          ? "validation"
          : backendUnavailable
            ? "network"
            : "http";
  const fallbackMessage =
    status === 429
      ? "Too many requests. Please slow down and try again."
      : "The request could not be completed.";
  const detail = getDetail(body);
  const isSearchQuota =
    status === 429 && detail?.toLowerCase().includes("external-search limit");
  const isReferenceQuota =
    status === 429 && detail?.toLowerCase().includes("reference-check limit");

  return new ApiError(
    status,
    kind,
    backendUnavailable
      ? API_UNAVAILABLE_MESSAGE
      : isSearchQuota
        ? SEARCH_QUOTA_MESSAGE
        : isReferenceQuota
          ? REFERENCE_QUOTA_MESSAGE
          : detail ?? fallbackMessage,
    status === 422 ? getFieldErrors(body) : {},
  );
}

async function request(path: string, options: RequestOptions = {}): Promise<Response> {
  const headers = new Headers();
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(path, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      credentials: "same-origin",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      0,
      "network",
      API_UNAVAILABLE_MESSAGE,
    );
  }

  if (!response.ok) {
    let responseBody: unknown;
    try {
      responseBody = await response.json();
    } catch {
      responseBody = undefined;
    }

    if (response.status === 401) {
      notifyUnauthorized();
    }
    throw createApiError(response.status, responseBody);
  }

  return response;
}

async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await request(path, options);
  try {
    const data: unknown = await response.json();
    return data as T;
  } catch {
    throw new ApiError(
      response.status,
      "http",
      "The server returned an invalid response.",
    );
  }
}

export function register(input: RegisterIn): Promise<UserOut> {
  return requestJson<UserOut>("/api/proxy/auth/register", {
    method: "POST",
    body: input,
  });
}

export async function login(input: LoginIn): Promise<void> {
  await requestJson<{ ok: true }>("/api/session/login", {
    method: "POST",
    body: input,
  });
}

export async function logout(): Promise<void> {
  await request("/api/session/logout", { method: "POST" });
}

export function getMe(): Promise<UserOut> {
  return requestJson<UserOut>("/api/proxy/auth/me");
}

export async function deleteAccount(): Promise<void> {
  await request("/api/proxy/auth/me", { method: "DELETE" });
}

export function submitVerification(input: SubmissionIn): Promise<SessionOut> {
  return requestJson<SessionOut>("/api/proxy/verification/submit", {
    method: "POST",
    body: {
      ...input,
      search_external_sources: input.search_external_sources ?? false,
      check_references: input.check_references ?? false,
    },
  });
}

export function getHistory(): Promise<SessionOut[]> {
  return requestJson<SessionOut[]>("/api/proxy/verification/history");
}

export function getSession(sessionId: string): Promise<SessionDetailOut> {
  return requestJson<SessionDetailOut>(
    `/api/proxy/verification/${encodeURIComponent(sessionId)}`,
  );
}

export function getClaims(sessionId: string): Promise<ClaimOut[]> {
  return requestJson<ClaimOut[]>(
    `/api/proxy/verification/${encodeURIComponent(sessionId)}/claims`,
  );
}

export function getEvidence(sessionId: string): Promise<ClaimEvidenceOut[]> {
  return requestJson<ClaimEvidenceOut[]>(
    `/api/proxy/verification/${encodeURIComponent(sessionId)}/evidence`,
  );
}

export function getReferences(sessionId: string): Promise<ReferencesOut> {
  return requestJson<ReferencesOut>(
    `/api/proxy/verification/${encodeURIComponent(sessionId)}/references`,
  );
}

export async function deleteSession(sessionId: string): Promise<void> {
  await request(
    `/api/proxy/verification/${encodeURIComponent(sessionId)}`,
    { method: "DELETE" },
  );
}
