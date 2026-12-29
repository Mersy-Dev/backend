import type { ReactNode } from "react";
import Link from "next/link";
import PublicHeader from "@/components/PublicHeader";

export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-20 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link
            className="rounded font-bold tracking-tight text-slate-950 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-700"
            href="/"
          >
            VerifAI
          </Link>
          <PublicHeader />
        </div>
      </header>
      {children}
    </div>
  );
}
