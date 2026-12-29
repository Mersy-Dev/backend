"use client";

import "./globals.css";

export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900">
        <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center px-4 py-12 text-center sm:px-6">
          <h1 className="text-3xl font-bold tracking-tight text-slate-950">
            Something went wrong
          </h1>
          <p className="mt-2 text-slate-600">
            VerifAI couldn’t load this page. Please try again.
          </p>
          <button className="btn-primary mt-6" onClick={reset} type="button">
            Try again
          </button>
        </main>
      </body>
    </html>
  );
}
