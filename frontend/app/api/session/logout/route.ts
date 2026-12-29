import { NextRequest, NextResponse } from "next/server";
import {
  clearTokenCookie,
  validateStateChangingRequest,
} from "@/lib/server/request-security";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const csrfError = validateStateChangingRequest(request);
  if (csrfError) {
    return csrfError;
  }

  const result = NextResponse.json({ ok: true });
  clearTokenCookie(result);
  return result;
}
