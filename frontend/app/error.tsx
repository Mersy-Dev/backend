"use client";

export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="mx-auto flex min-h-[70vh] max-w-3xl flex-col items-center justify-center px-4 py-12 text-center sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-slate-950">
        Something went wrong
      </h1>
      <p className="mt-2 text-slate-600">
        We couldn’t complete that request. Please try again.
      </p>
      <button className="btn-primary mt-6" onClick={reset} type="button">
        Try again
      </button>
    </main>
  );
}
