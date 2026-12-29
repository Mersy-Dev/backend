import { describe, expect, it } from "vitest";
import { NextRequest, NextResponse } from "next/server";
import {
  backendRequestHeaders,
  clearTokenCookie,
  hasJsonContentType,
  hasRequestBody,
  validateStateChangingRequest,
} from "@/lib/server/request-security";

function makeRequest(
  method: string,
  headers: HeadersInit = {},
  body?: string,
): NextRequest {
  return new NextRequest("http://localhost:3000/api/proxy/auth/me", {
    method,
    headers,
    body,
  });
}

describe("server request security helpers", () => {
  it("recognizes JSON content types with parameters", () => {
    expect(
      hasJsonContentType(
        makeRequest("POST", { "content-type": "application/json; charset=utf-8" }),
      ),
    ).toBe(true);
    expect(
      hasJsonContentType(makeRequest("POST", { "content-type": "text/plain" })),
    ).toBe(false);
  });

  it("detects request bodies from their transport headers", () => {
    expect(hasRequestBody(makeRequest("DELETE"))).toBe(false);
    expect(
      hasRequestBody(
        makeRequest("POST", { "content-length": "2" }, "{}"),
      ),
    ).toBe(true);
  });

  it("rejects a mismatched Origin and requires JSON when the body is required", () => {
    const originError = validateStateChangingRequest(
      makeRequest(
        "POST",
        {
          origin: "https://attacker.example",
          "content-type": "application/json",
          "content-length": "2",
        },
        "{}",
      ),
    );
    expect(originError?.status).toBe(403);

    const contentTypeError = validateStateChangingRequest(
      makeRequest("POST", { "content-length": "2" }, "{}"),
      true,
    );
    expect(contentTypeError?.status).toBe(415);
  });

  it("forwards the cookie token and client IP without forwarding browser cookies", () => {
    const request = makeRequest("GET", {
      cookie: "verifai_token=server-token; theme=dark",
      "x-forwarded-for": "203.0.113.8",
    });

    const headers = backendRequestHeaders(request, false);

    expect(headers.get("Authorization")).toBe("Bearer server-token");
    expect(headers.get("X-Forwarded-For")).toBe("203.0.113.8");
    expect(headers.has("Cookie")).toBe(false);
  });

  it("clears the httpOnly token cookie", () => {
    const response = NextResponse.json({ ok: true });
    clearTokenCookie(response);

    const cookie = response.cookies.get("verifai_token");
    expect(cookie?.value).toBe("");
    expect(cookie?.httpOnly).toBe(true);
    expect(cookie?.sameSite).toBe("lax");
    expect(cookie?.maxAge).toBe(0);
  });
});
