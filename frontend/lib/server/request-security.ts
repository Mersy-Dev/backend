import { NextRequest, NextResponse } from "next/server";

export const TOKEN_COOKIE_NAME = "verifai_token";

export function jsonError(status: number, detail: string): NextResponse {
  return NextResponse.json({ detail }, { status });
}

export function hasJsonContentType(request: NextRequest): boolean {
  return request.headers
    .get("content-type")
    ?.split(";")[0]
    .trim()
    .toLowerCase() === "application/json";
}

export function hasRequestBody(request: NextRequest): boolean {
  const contentLength = request.headers.get("content-length");
  if (contentLength !== null) {
    return Number(contentLength) > 0;
  }
  return request.headers.has("transfer-encoding");
}

export function validateStateChangingRequest(
  request: NextRequest,
  bodyRequired = false,
): NextResponse | null {
  const origin = request.headers.get("origin");
  if (origin !== null) {
    try {
      if (new URL(origin).origin !== request.nextUrl.origin) {
        return jsonError(403, "Cross-origin request rejected.");
      }
    } catch {
      return jsonError(403, "Cross-origin request rejected.");
    }
  }

  if ((bodyRequired || hasRequestBody(request)) && !hasJsonContentType(request)) {
    return jsonError(415, "Content-Type must be application/json.");
  }

  return null;
}

export function getBackendOrigin(): string {
  const configuredUrl = process.env.BACKEND_URL;
  if (!configuredUrl) {
    throw new Error("BACKEND_URL is not configured.");
  }

  const backendUrl = new URL(configuredUrl);
  if (
    (backendUrl.protocol !== "http:" && backendUrl.protocol !== "https:") ||
    backendUrl.username ||
    backendUrl.password
  ) {
    throw new Error("BACKEND_URL is invalid.");
  }

  return backendUrl.origin;
}

export function backendRequestHeaders(
  request: NextRequest,
  includeBody: boolean,
): Headers {
  const headers = new Headers({ Accept: "application/json" });
  if (includeBody) {
    headers.set("Content-Type", "application/json");
  }

  const token = request.cookies.get(TOKEN_COOKIE_NAME)?.value;
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const clientIp =
    request.headers.get("x-forwarded-for") ?? request.headers.get("x-real-ip");
  if (clientIp) {
    headers.set("X-Forwarded-For", clientIp);
  }

  return headers;
}

export function setTokenCookie(
  response: NextResponse,
  token: string,
  maxAge: number,
): void {
  response.cookies.set(TOKEN_COOKIE_NAME, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge,
  });
}

export function clearTokenCookie(response: NextResponse): void {
  response.cookies.set(TOKEN_COOKIE_NAME, "", {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: 0,
  });
}
