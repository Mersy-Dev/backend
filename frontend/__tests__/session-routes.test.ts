import { beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { POST as loginRoute } from "@/app/api/session/login/route";
import { POST as logoutRoute } from "@/app/api/session/logout/route";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function loginRequest(): NextRequest {
  return new NextRequest("http://localhost:3000/api/session/login", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      email: "student@example.test",
      password: "example-password",
    }),
  });
}

describe("session routes", () => {
  let backendFetch: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    vi.stubEnv("BACKEND_URL", "http://backend.test");
    vi.stubEnv("NODE_ENV", "test");
    backendFetch = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", backendFetch);
  });

  it("sets an httpOnly SameSite=Lax cookie and returns only { ok: true }", async () => {
    backendFetch.mockResolvedValue(
      jsonResponse({ access_token: "server-only-token", token_type: "bearer" }),
    );

    const response = await loginRoute(loginRequest());
    const body: unknown = await response.json();
    const cookie = response.cookies.get("verifai_token");

    expect(response.status).toBe(200);
    expect(body).toEqual({ ok: true });
    expect(cookie?.value).toBe("server-only-token");
    expect(cookie?.httpOnly).toBe(true);
    expect(cookie?.sameSite).toBe("lax");
    expect(cookie?.path).toBe("/");
    expect(cookie?.maxAge).toBe(3600);
    expect(response.headers.get("set-cookie")).toMatch(/HttpOnly/i);
    expect(response.headers.get("set-cookie")).toMatch(/SameSite=Lax/i);
    expect(JSON.stringify(body)).not.toContain("server-only-token");

    const call = backendFetch.mock.calls[0];
    expect(call).toBeDefined();
    if (!call) {
      throw new Error("Expected the login route to call the backend.");
    }
    expect(call[0].toString()).toBe("http://backend.test/api/auth/login");
    expect(new Headers(call[1]?.headers).has("Authorization")).toBe(false);
  });

  it("passes a failed login status through without setting a cookie", async () => {
    backendFetch.mockResolvedValue(
      jsonResponse({ detail: "Invalid credentials." }, 401),
    );

    const response = await loginRoute(loginRequest());

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({
      detail: "Invalid email or password.",
    });
    expect(response.headers.get("set-cookie")).toBeNull();
  });

  it("clears the cookie on logout without calling the backend", async () => {
    const request = new NextRequest("http://localhost:3000/api/session/logout", {
      method: "POST",
    });

    const response = await logoutRoute(request);
    const cookie = response.cookies.get("verifai_token");

    expect(await response.json()).toEqual({ ok: true });
    expect(cookie?.value).toBe("");
    expect(cookie?.httpOnly).toBe(true);
    expect(cookie?.sameSite).toBe("lax");
    expect(cookie?.maxAge).toBe(0);
    expect(backendFetch).not.toHaveBeenCalled();
  });
});
