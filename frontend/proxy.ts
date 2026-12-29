import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest): NextResponse {
  const pathname = request.nextUrl.pathname;
  const hasTokenCookie = Boolean(
    request.cookies.get("verifai_token")?.value,
  );
  const isProtectedRoute =
    /^\/(dashboard|verify|results|history|profile)(\/|$)/.test(pathname);
  const isAuthRoute = pathname === "/login" || pathname === "/register";

  // Cookie presence is only a fast check; the backend validates the token.
  if (isProtectedRoute && !hasTokenCookie) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (isAuthRoute && hasTokenCookie) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/verify/:path*",
    "/results/:path*",
    "/history/:path*",
    "/profile/:path*",
    "/login",
    "/register",
  ],
};
