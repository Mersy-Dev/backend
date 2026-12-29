import { beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { DELETE, GET, POST } from "@/app/api/proxy/[...path]/route";

interface RouteContext {
  params: Promise<{ path: string[] }>;
}

function makeContext(...path: string[]): RouteContext {
  return { params: Promise.resolve({ path }) };
}

function makeRequest(
  path: string,
  method: string,
  headers: HeadersInit = {},
  body?: string,
): NextRequest {
  return new NextRequest(`http://localhost:3000/api/proxy/${path}`, {
    method,
    headers,
    body,
  });
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("proxy route", () => {
  let backendFetch: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    vi.stubEnv("BACKEND_URL", "http://backend.test");
    backendFetch = vi.fn<typeof fetch>();
    backendFetch.mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal("fetch", backendFetch);
  });

  it.each([
    {
      path: ["auth", "me"],
      method: "GET",
      expectedUrl: "http://backend.test/api/auth/me",
    },
    {
      path: ["verification", "history"],
      method: "GET",
      expectedUrl: "http://backend.test/api/verification/history",
    },
    {
      path: ["verification", "submit"],
      method: "POST",
      expectedUrl: "http://backend.test/api/verification/submit",
    },
  ])("forwards allowed $method $path requests", async ({ path, method, expectedUrl }) => {
    const isPost = method === "POST";
    const request = makeRequest(
      path.join("/"),
      method,
      isPost
        ? {
            "content-type": "application/json",
            origin: "http://localhost:3000",
            "content-length": "2",
          }
        : {
            cookie: "verifai_token=server-token; theme=dark",
            "x-forwarded-for": "203.0.113.8",
          },
      isPost ? "{}" : undefined,
    );
    const handler = isPost ? POST : GET;

    const response = await handler(request, makeContext(...path));

    expect(response.status).toBe(200);
    const call = backendFetch.mock.calls[0];
    expect(call).toBeDefined();
    if (!call) {
      throw new Error("Expected the proxy to call the backend.");
    }
    expect(call[0].toString()).toBe(expectedUrl);
    const forwardedHeaders = new Headers(call[1]?.headers);
    if (!isPost) {
      expect(forwardedHeaders.get("Authorization")).toBe("Bearer server-token");
      expect(forwardedHeaders.get("X-Forwarded-For")).toBe("203.0.113.8");
      expect(forwardedHeaders.has("Cookie")).toBe(false);
    }
    if (isPost) {
      expect(call[1]?.method).toBe("POST");
      expect(call[1]?.body).toBeInstanceOf(ArrayBuffer);
    }
  });

  it.each([
    ["admin", "anything"],
    ["auth", "login"],
    ["auth", ".."],
    ["verification", "..", "admin"],
    ["verification", "%2e%2e", "admin"],
    ["https:", "example.com", "auth"],
    ["https://example.com", "auth", "me"],
    [],
  ])("returns 404 for disallowed path %s", async (...path) => {
    const response = await GET(
      makeRequest(path.join("/"), "GET"),
      makeContext(...path),
    );

    expect(response.status).toBe(404);
    expect(backendFetch).not.toHaveBeenCalled();
  });

  it("rejects POST and DELETE requests from a mismatched Origin", async () => {
    const postResponse = await POST(
      makeRequest(
        "verification/submit",
        "POST",
        {
          origin: "https://attacker.example",
          "content-type": "application/json",
          "content-length": "2",
        },
        "{}",
      ),
      makeContext("verification", "submit"),
    );
    const deleteResponse = await DELETE(
      makeRequest("verification/history", "DELETE", {
        origin: "https://attacker.example",
      }),
      makeContext("verification", "history"),
    );

    expect(postResponse.status).toBe(403);
    expect(deleteResponse.status).toBe(403);
    expect(backendFetch).not.toHaveBeenCalled();
  });

  it.each([
    ["missing", {}],
    ["incorrect", { "content-type": "text/plain" }],
  ])("rejects a request body with %s Content-Type", async (_label, headers) => {
    const response = await POST(
      makeRequest(
        "verification/submit",
        "POST",
        { ...headers, "content-length": "2" },
        "{}",
      ),
      makeContext("verification", "submit"),
    );

    expect(response.status).toBe(415);
    expect(backendFetch).not.toHaveBeenCalled();
  });

  it("allows a bodyless DELETE", async () => {
    const response = await DELETE(
      makeRequest("verification/session-1", "DELETE"),
      makeContext("verification", "session-1"),
    );

    expect(response.status).toBe(200);
    expect(backendFetch).toHaveBeenCalledOnce();
    expect(backendFetch.mock.calls[0]?.[1]?.method).toBe("DELETE");
  });

  it("clears the token cookie when the backend returns 401", async () => {
    backendFetch.mockResolvedValue(jsonResponse({ detail: "Unauthorized" }, 401));

    const response = await GET(
      makeRequest("auth/me", "GET", { cookie: "verifai_token=expired" }),
      makeContext("auth", "me"),
    );

    expect(response.status).toBe(401);
    expect(response.cookies.get("verifai_token")?.maxAge).toBe(0);
  });

  it("returns a sanitized unavailable response when the backend cannot be reached", async () => {
    backendFetch.mockRejectedValue(
      new Error("ECONNREFUSED private backend stack trace"),
    );

    const response = await GET(
      makeRequest("auth/me", "GET"),
      makeContext("auth", "me"),
    );
    const body: unknown = await response.json();

    expect(response.status).toBe(502);
    expect(body).toEqual({ detail: "The backend service is unavailable." });
    expect(JSON.stringify(body)).not.toContain("private backend");
  });
});
