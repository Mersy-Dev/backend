"use client";

import Link from "next/link";
import { useAuth } from "@/components/AuthProvider";

export default function PublicHeader() {
  const { user, loading } = useAuth();

  return (
    <nav aria-label="Public navigation" className="flex items-center gap-2">
      {loading ? (
        <div
          aria-label="Checking sign-in status"
          className="flex items-center gap-2"
          role="status"
        >
          <span className="h-10 w-20 animate-pulse rounded-lg bg-slate-100" />
          <span className="h-10 w-24 animate-pulse rounded-lg bg-slate-100" />
        </div>
      ) : user ? (
        <>
          <Link className="btn-secondary min-h-10 px-3 py-2 text-sm" href="/dashboard">
            Go to dashboard
          </Link>
          <Link className="btn-primary min-h-10 px-3 py-2 text-sm" href="/verify">
            Start verifying
          </Link>
        </>
      ) : (
        <>
          <Link className="btn-secondary min-h-10 px-3 py-2 text-sm" href="/login">
            Log in
          </Link>
          <Link className="btn-primary min-h-10 px-3 py-2 text-sm" href="/register">
            Sign up
          </Link>
        </>
      )}
    </nav>
  );
}
