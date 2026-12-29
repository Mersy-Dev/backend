import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-[70vh] max-w-3xl flex-col items-center justify-center px-4 py-12 text-center sm:px-6">
      <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
        404
      </p>
      <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-950">
        Page not found
      </h1>
      <p className="mt-2 text-slate-600">
        We couldn’t find the page you’re looking for.
      </p>
      <Link className="btn-primary mt-6" href="/">
        Go to home
      </Link>
    </main>
  );
}
