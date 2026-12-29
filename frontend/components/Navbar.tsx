"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";

interface NavbarProps {
  sidebarOpen: boolean;
  onMenuToggle: () => void;
}

export default function Navbar({ sidebarOpen, onMenuToggle }: NavbarProps) {
  const router = useRouter();
  const { user, logout } = useAuth();
  const [logoutError, setLogoutError] = useState<string | null>(null);

  async function handleLogout() {
    setLogoutError(null);
    try {
      await logout();
      router.push("/login");
    } catch (error: unknown) {
      setLogoutError(
        error instanceof Error ? error.message : "Unable to log out. Please try again.",
      );
    }
  }

  return (
    <header className="sticky top-0 z-50 border-b border-slate-200 bg-white">
      <div className="mx-auto flex min-h-16 max-w-7xl items-center gap-3 px-4 sm:px-6">
        <Link
          className="shrink-0 rounded font-bold tracking-tight text-slate-950 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-700"
          href="/dashboard"
        >
          VerifAI
        </Link>
        <nav aria-label="Top navigation" className="hidden flex-1 items-center gap-5 lg:flex">
          <Link className="nav-link" href="/dashboard">
            Dashboard
          </Link>
          <Link className="nav-link" href="/verify">
            New verification
          </Link>
          <Link className="nav-link" href="/history">
            History
          </Link>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          {user && (
            <span
              className="max-w-16 truncate text-xs font-medium text-slate-700 sm:max-w-36 sm:text-sm"
              title={user.full_name}
            >
              {user.full_name}
            </span>
          )}
          <button
            className="btn-secondary min-h-9 px-2.5 py-1.5 text-sm sm:px-3"
            onClick={handleLogout}
            type="button"
          >
            Logout
          </button>
          <button
            aria-controls="primary-sidebar"
            aria-expanded={sidebarOpen}
            aria-label={sidebarOpen ? "Close navigation menu" : "Open navigation menu"}
            className="btn-secondary min-h-9 px-2.5 py-1.5 text-sm md:hidden"
            onClick={onMenuToggle}
            type="button"
          >
            Menu
          </button>
        </div>
      </div>
      {logoutError && (
        <p
          aria-live="polite"
          className="mx-auto max-w-7xl px-4 pb-3 text-sm text-rose-700 sm:px-6"
          role="alert"
        >
          {logoutError}
        </p>
      )}
    </header>
  );
}
