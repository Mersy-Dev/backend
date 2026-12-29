import { NextRequest, NextResponse } from "next/server";
import {
  backendRequestHeaders,
  clearTokenCookie,
  getBackendOrigin,
  hasRequestBody,
  jsonError,
  validateStateChangingRequest,
} from "@/lib/server/request-security";

interface ProxyRouteContext {
  params: Promise<{ path: string[] }>;
}

function isAllowedPath(path: readonly string[]): boolean {
  if (
    path.length < 2 ||
    (path[0] !== "auth" && path[0] !== "verification") ||
    path.join("/") === "auth/login"
  ) {
    return false;
  }

  return path.every((segment) => /^[A-Za-z0-9_-]+$/.test(segment));
}

async function forward(
  request: NextRequest,
  context: ProxyRouteContext,
): Promise<NextResponse> {
  const { path } = await context.params;
  if (!isAllowedPath(path)) {
    return jsonError(404, "Not found.");
  }

  if (request.method === "POST" || request.method === "DELETE") {
    const csrfError = validateStateChangingRequest(request);
    if (csrfError) {
      return csrfError;
    }
  }

  try {
    const targetUrl = new URL(
      `/api/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`,
      getBackendOrigin(),
    );
    const hasBody = hasRequestBody(request);
    const headers = backendRequestHeaders(request, hasBody);
    const body = hasBody ? await request.arrayBuffer() : undefined;
    const upstream = await fetch(targetUrl, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "manual",
    });

    if (upstream.status >= 500) {
      return jsonError(upstream.status, "The backend request failed.");
    }

    const responseHeaders = new Headers({ "Cache-Control": "no-store" });
    const contentType = upstream.headers.get("content-type");
    if (contentType) {
      responseHeaders.set("Content-Type", contentType);
    }
    const response = new NextResponse(
      upstream.status === 204 || upstream.status === 304 ? null : upstream.body,
      { status: upstream.status, headers: responseHeaders },
    );
    if (
      upstream.status === 401 ||
      (request.method === "DELETE" &&
        path.join("/") === "auth/me" &&
        upstream.status === 204)
    ) {
      clearTokenCookie(response);
    }
    return response;
  } catch {
    return jsonError(502, "The backend service is unavailable.");
  }
}

export function GET(
  request: NextRequest,
  context: ProxyRouteContext,
): Promise<NextResponse> {
  return forward(request, context);
}

export function POST(
  request: NextRequest,
  context: ProxyRouteContext,
): Promise<NextResponse> {
  return forward(request, context);
}

export function DELETE(
  request: NextRequest,
  context: ProxyRouteContext,
): Promise<NextResponse> {
  return forward(request, context);
}
