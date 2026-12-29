import { NextRequest, NextResponse } from "next/server";
import {
  backendRequestHeaders,
  getBackendOrigin,
  hasJsonContentType,
  jsonError,
  setTokenCookie,
  validateStateChangingRequest,
} from "@/lib/server/request-security";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isLoginInput(
  value: unknown,
): value is { email: string; password: string } {
  return (
    isRecord(value) &&
    typeof value.email === "string" &&
    typeof value.password === "string"
  );
}

function genericLoginMessage(status: number): string {
  if (status === 401) {
    return "Invalid email or password.";
  }
  if (status === 422) {
    return "Login request is invalid.";
  }
  if (status === 429) {
    return "Too many login attempts. Please try again later.";
  }
  return "Unable to log in.";
}

export async function POST(request: NextRequest): Promise<NextResponse> {
  const csrfError = validateStateChangingRequest(request, true);
  if (csrfError) {
    return csrfError;
  }
  if (!hasJsonContentType(request)) {
    return jsonError(415, "Content-Type must be application/json.");
  }

  let input: unknown;
  try {
    input = await request.json();
  } catch {
    return jsonError(400, "Invalid JSON request.");
  }
  if (!isLoginInput(input)) {
    return jsonError(400, "Email and password are required.");
  }

  try {
    const response = await fetch(`${getBackendOrigin()}/api/auth/login`, {
      method: "POST",
      headers: backendRequestHeaders(request, true),
      body: JSON.stringify({ email: input.email, password: input.password }),
      cache: "no-store",
      redirect: "manual",
    });

    if (!response.ok) {
      return jsonError(response.status, genericLoginMessage(response.status));
    }

    const body: unknown = await response.json();
    if (!isRecord(body) || typeof body.access_token !== "string") {
      return jsonError(502, "The authentication service returned an invalid response.");
    }

    const result = NextResponse.json({ ok: true });
    setTokenCookie(result, body.access_token, 60 * 60);
    return result;
  } catch {
    return jsonError(502, "The authentication service is unavailable.");
  }
}
