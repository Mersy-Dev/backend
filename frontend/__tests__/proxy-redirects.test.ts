import { describe, expect, it } from "vitest";
import { NextRequest } from "next/server";
import { proxy } from "@/proxy";

function makeRequest(path: string, withToken = false): NextRequest {
  return new NextRequest(`http://localhost:3000${path}`, {
    headers: withToken ? { cookie: "verifai_token=server-token" } : undefined,
  });
}

describe("route protection proxy", () => {
  it.each([
    "/dashboard",
    "/verify",
    "/results/session-1",
    "/history",
    "/profile",
  ])("redirects logged-out requests for %s to login", (path) => {
    const response = proxy(makeRequest(path));

    expect(response.status).toBe(307);
    expect(response.headers.get("location")).toBe(
      "http://localhost:3000/login",
    );
  });

  it.each(["/login", "/register"])(
    "redirects a request with a token from %s to the dashboard",
    (path) => {
      const response = proxy(makeRequest(path, true));

      expect(response.status).toBe(307);
      expect(response.headers.get("location")).toBe(
        "http://localhost:3000/dashboard",
      );
    },
  );

  it("passes public pages through", () => {
    const response = proxy(makeRequest("/"));

    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-next")).toBe("1");
  });
});
