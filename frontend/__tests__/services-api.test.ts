import { afterEach, describe, expect, it, vi } from "vitest";
import {
  API_UNAVAILABLE_MESSAGE,
  ApiError,
  deleteAccount,
  deleteSession,
  getClaims,
  getHistory,
  getMe,
  getReferences,
  getSession,
  login,
  logout,
  register,
  SEARCH_QUOTA_MESSAGE,
  REFERENCE_QUOTA_MESSAGE,
  submitVerification,
  getEvidence,
} from "@/services/api";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const requestCases: Array<{
  name: string;
  path: string;
  method: string;
  invoke: () => Promise<unknown>;
  body?: object;
  noContent?: boolean;
}> = [
  {
    name: "register",
    path: "/api/proxy/auth/register",
    method: "POST",
    body: { email: "student@example.test", full_name: "Test Student", password: "example-password" },
    invoke: () =>
      register({
        email: "student@example.test",
        full_name: "Test Student",
        password: "example-password",
      }),
  },
  {
    name: "login",
    path: "/api/session/login",
    method: "POST",
    body: { email: "student@example.test", password: "example-password" },
    invoke: () =>
      login({
        email: "student@example.test",
        password: "example-password",
      }),
  },
  {
    name: "logout",
    path: "/api/session/logout",
    method: "POST",
    noContent: true,
    invoke: logout,
  },
  {
    name: "getMe",
    path: "/api/proxy/auth/me",
    method: "GET",
    invoke: getMe,
  },
  {
    name: "deleteAccount",
    path: "/api/proxy/auth/me",
    method: "DELETE",
    noContent: true,
    invoke: deleteAccount,
  },
  {
    name: "submitVerification",
    path: "/api/proxy/verification/submit",
    method: "POST",
    body: {
      text: "A submission with enough characters.",
      title: null,
      subject: null,
      search_external_sources: false,
      check_references: false,
    },
    invoke: () =>
      submitVerification({
        text: "A submission with enough characters.",
        title: null,
        subject: null,
      }),
  },
  {
    name: "getHistory",
    path: "/api/proxy/verification/history",
    method: "GET",
    invoke: getHistory,
  },
  {
    name: "getSession",
    path: "/api/proxy/verification/session%2Fone",
    method: "GET",
    invoke: () => getSession("session/one"),
  },
  {
    name: "getClaims",
    path: "/api/proxy/verification/session%2Fone/claims",
    method: "GET",
    invoke: () => getClaims("session/one"),
  },
  {
    name: "getEvidence",
    path: "/api/proxy/verification/session%2Fone/evidence",
    method: "GET",
    invoke: () => getEvidence("session/one"),
  },
  {
    name: "getReferences",
    path: "/api/proxy/verification/session%2Fone/references",
    method: "GET",
    invoke: () => getReferences("session/one"),
  },
  {
    name: "deleteSession",
    path: "/api/proxy/verification/session%2Fone",
    method: "DELETE",
    noContent: true,
    invoke: () => deleteSession("session/one"),
  },
];

describe("services/api", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each(requestCases)(
    "$name uses the expected same-origin path and method without a token",
    async ({ invoke, path, method, body, noContent }) => {
      const fetchMock = vi.fn<typeof fetch>();
      fetchMock.mockResolvedValue(
        noContent ? new Response(null, { status: 204 }) : jsonResponse({ ok: true }),
      );
      vi.stubGlobal("fetch", fetchMock);

      await invoke();

      expect(fetchMock).toHaveBeenCalledOnce();
      const call = fetchMock.mock.calls[0];
      expect(call).toBeDefined();
      if (!call) {
        throw new Error("Expected the API client to call fetch.");
      }

      const [input, init] = call;
      expect(String(input)).toBe(path);
      expect(init?.method).toBe(method);
      expect(init?.credentials).toBe("same-origin");
      expect(new Headers(init?.headers).get("Authorization")).toBeNull();
      expect(init?.body).toBe(body === undefined ? undefined : JSON.stringify(body));
      expect(String(init?.body ?? "")).not.toContain("access_token");
    },
  );

  it("does not expose a token returned in a login response", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(
      jsonResponse({ ok: true, access_token: "server-only-token" }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      login({ email: "student@example.test", password: "example-password" }),
    ).resolves.toBeUndefined();
  });

  it("maps 401 to the unauthorized error kind", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(jsonResponse({ detail: "Unauthorized" }, 401));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getMe()).rejects.toMatchObject({
      kind: "unauthorized",
      status: 401,
    });
  });

  it("maps backend 422 details to field errors", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          detail: [
            { loc: ["body", "text"], msg: "Text is too short." },
            { loc: ["body", "title"], msg: "Title is too long." },
          ],
        },
        422,
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      submitVerification({ text: "too short" }),
    ).rejects.toMatchObject({
      kind: "validation",
      status: 422,
      fieldErrors: {
        text: ["Text is too short."],
        title: ["Title is too long."],
      },
    });
  });

  it("maps 429 to the rate-limit error kind", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(
      jsonResponse({ detail: "Rate limit exceeded." }, 429),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(getHistory()).rejects.toMatchObject({
      kind: "rate_limit",
      status: 429,
    });
  });

  it("uses the friendly daily-search message for the external-search quota", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(
      jsonResponse(
        { detail: "External-search limit reached (10 submissions per 24 hours)." },
        429,
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      submitVerification({ text: "A submission with enough characters.", search_external_sources: true }),
    ).rejects.toMatchObject({
      kind: "rate_limit",
      status: 429,
      message: SEARCH_QUOTA_MESSAGE,
    });
  });

  it("uses the friendly daily message for the reference-check quota", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(
      jsonResponse(
        { detail: "Reference-check limit reached (10 submissions per 24 hours)." },
        429,
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      submitVerification({ text: "A submission with enough characters.", check_references: true }),
    ).rejects.toMatchObject({
      kind: "rate_limit",
      status: 429,
      message: REFERENCE_QUOTA_MESSAGE,
    });
  });

  it("sends an explicit true value for opted-in source search", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await submitVerification({
      text: "A submission with enough characters.",
      search_external_sources: true,
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/proxy/verification/submit",
      expect.objectContaining({
        body: JSON.stringify({
          text: "A submission with enough characters.",
          search_external_sources: true,
          check_references: false,
        }),
      }),
    );
  });

  it("sends the reference opt-in independently of source search", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await submitVerification({
      text: "A submission with enough characters.",
      check_references: true,
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/proxy/verification/submit",
      expect.objectContaining({
        body: JSON.stringify({
          text: "A submission with enough characters.",
          check_references: true,
          search_external_sources: false,
        }),
      }),
    );
  });

  it("maps network failures and backend-unavailable responses to a friendly error", async () => {
    const networkFailure = vi.fn<typeof fetch>();
    networkFailure.mockRejectedValue(new Error("ECONNREFUSED internal detail"));
    vi.stubGlobal("fetch", networkFailure);

    await expect(getHistory()).rejects.toMatchObject({
      kind: "network",
      status: 0,
      message: API_UNAVAILABLE_MESSAGE,
    });

    const unavailableResponse = vi.fn<typeof fetch>();
    unavailableResponse.mockResolvedValue(
      jsonResponse({ detail: "private upstream stack trace" }, 503),
    );
    vi.stubGlobal("fetch", unavailableResponse);

    let caughtError: unknown;
    try {
      await getHistory();
    } catch (error: unknown) {
      caughtError = error;
    }

    expect(caughtError).toBeInstanceOf(ApiError);
    if (!(caughtError instanceof ApiError)) {
      throw new Error("Expected an ApiError for an unavailable backend.");
    }
    expect(caughtError).toMatchObject({
      kind: "network",
      status: 503,
      message: API_UNAVAILABLE_MESSAGE,
    });
    expect(caughtError.message).not.toContain("private upstream");
  });
});
