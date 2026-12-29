"use client";

import { Suspense, useEffect, useState, type ReactNode } from "react";
import Navbar from "@/components/Navbar";
import Sidebar from "@/components/Sidebar";

export default function AuthenticatedShell({ children }: { children: ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    if (!sidebarOpen) {
      return;
    }

    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSidebarOpen(false);
      }
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [sidebarOpen]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar
        sidebarOpen={sidebarOpen}
        onMenuToggle={() => setSidebarOpen((open) => !open)}
      />
      <div className="mx-auto flex max-w-7xl">
        <Suspense
          fallback={
            <aside
              aria-hidden="true"
              className="hidden w-60 shrink-0 border-r border-slate-200 bg-white md:block"
            />
          }
        >
          <Sidebar
            isOpen={sidebarOpen}
            onNavigate={() => setSidebarOpen(false)}
          />
        </Suspense>
        {sidebarOpen && (
          <button
            aria-label="Close navigation backdrop"
            className="fixed inset-x-0 bottom-0 top-16 z-30 cursor-default bg-slate-950/30 md:hidden"
            onClick={() => setSidebarOpen(false)}
            type="button"
          />
        )}
        <main
          className="min-w-0 flex-1 px-4 py-8 sm:px-6 lg:px-10"
          id="main-content"
        >
          {children}
        </main>
      </div>
    </div>
  );
}
