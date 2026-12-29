import { ApiError, API_UNAVAILABLE_MESSAGE } from "@/services/api";

export function isUnauthorizedApiError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

export function getFriendlyApiErrorMessage(
  error: unknown,
  fallback: string,
): string {
  if (error instanceof ApiError && error.kind === "network") {
    return API_UNAVAILABLE_MESSAGE;
  }
  if (error instanceof ApiError && error.kind === "rate_limit") {
    return "Too many attempts. Please try again shortly.";
  }
  return fallback;
}
