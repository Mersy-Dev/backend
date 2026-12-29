"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";

const steps = [
  "Paste AI-generated text you want to check.",
  "VerifAI will extract individual claims.",
  "Evidence will be checked against academic sources.",
  "You will get a transparent report with the evidence.",
];

const features = [
  {
    title: "Claim-level checks",
    description:
      "Planned: review individual factual claims instead of treating a whole passage as one answer.",
    planned: true,
  },
  {
    title: "Reference validation",
    description:
      "Planned: check citation details such as author, title, year and DOI.",
    planned: true,
  },
  {
    title: "Transparent evidence",
    description:
      "Planned: see the sources and reasoning behind each assessment.",
    planned: true,
  },
  {
    title: "Your data stays in your account",
    description:
      "Submitted text is saved to your account. Delete individual submissions from History or delete your account.",
    planned: false,
  },
];

export default function Home() {
  return (
    <Suspense fallback={<LandingSkeleton />}>
      <LandingContent />
    </Suspense>
  );
}

function LandingContent() {
  const { user, loading } = useAuth();
  const searchParams = useSearchParams();
  const accountDeleted = searchParams.get("accountDeleted") === "1";

  return (
    <>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-16">
        {accountDeleted && (
          <p
            aria-live="polite"
            className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-900"
            role="status"
          >
            Your account and saved submissions have been deleted.
          </p>
        )}

        <section
          aria-labelledby="landing-heading"
          className="grid items-center gap-10 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10 lg:grid-cols-[minmax(0,1.3fr)_minmax(18rem,0.7fr)] lg:p-14"
        >
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
              Support for careful academic work
            </p>
            <h1
              className="mt-4 max-w-2xl text-4xl font-bold tracking-tight text-slate-950 sm:text-5xl"
              id="landing-heading"
            >
              Tools for reviewing AI-generated academic information.
            </h1>
            <p className="mt-5 max-w-2xl text-lg leading-8 text-slate-700">
              Verify before you rely. Check the accuracy of AI-generated academic
              information using evidence from credible sources.
            </p>
            <p className="mt-4 max-w-2xl leading-7 text-slate-600">
              VerifAI helps students keep AI-generated academic information organized
              while the evidence-checking tools are being built. You can already save,
              view and manage submitted text in your account.
            </p>

            <div aria-label="Account actions" className="mt-8 flex flex-wrap gap-3">
              {loading ? (
                <div
                  aria-label="Checking sign-in status"
                  className="flex flex-wrap gap-3"
                  role="status"
                >
                  <span className="h-11 w-36 animate-pulse rounded-lg bg-slate-200" />
                  <span className="h-11 w-28 animate-pulse rounded-lg bg-slate-100" />
                </div>
              ) : user ? (
                <>
                  <Link className="btn-primary" href="/dashboard">
                    Go to dashboard
                  </Link>
                  <Link className="btn-secondary" href="/verify">
                    Start verifying
                  </Link>
                </>
              ) : (
                <>
                  <Link className="btn-primary" href="/register">
                    Start verifying
                  </Link>
                  <Link className="btn-secondary" href="/register">
                    Sign up
                  </Link>
                  <Link className="btn-secondary" href="/login">
                    Log in
                  </Link>
                </>
              )}
            </div>
          </div>

          <aside className="rounded-2xl bg-indigo-50 p-6 sm:p-7">
            <h2 className="text-lg font-bold text-slate-950">
              How verification is designed to work
            </h2>
            <ol className="mt-5 space-y-4">
              {steps.map((step, index) => (
                <li className="flex gap-3 text-sm leading-6 text-slate-700" key={step}>
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-white text-xs font-bold text-indigo-800">
                    {index + 1}
                  </span>
                  <span className="pt-0.5">{step}</span>
                </li>
              ))}
            </ol>
            <p className="mt-5 border-t border-indigo-200 pt-4 text-sm leading-6 text-slate-700">
              Automated claim extraction and evidence checks are not available yet;
              they are planned for later phases.
            </p>
          </aside>
        </section>

        <section aria-labelledby="features-heading" className="mt-14">
          <div className="max-w-2xl">
            <h2
              className="text-2xl font-bold tracking-tight text-slate-950"
              id="features-heading"
            >
              Designed for careful academic work
            </h2>
            <p className="mt-2 leading-7 text-slate-600">
              Planned verification capabilities are described honestly below; they
              will become available as development progresses.
            </p>
          </div>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {features.map(({ title, description, planned }) => (
              <article className="card p-5" key={title}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-bold text-slate-950">{title}</h3>
                  {planned && (
                    <span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-medium text-slate-600">
                      Planned
                    </span>
                  )}
                </div>
                <p className="mt-3 text-sm leading-6 text-slate-600">{description}</p>
              </article>
            ))}
          </div>
        </section>

        <aside
          aria-label="Important note"
          className="mt-8 rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm leading-6 text-amber-950"
        >
          VerifAI provides evidence-based assistance, not absolute truth. Always use
          your academic judgment and review the sources behind an assessment.
        </aside>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-6 text-sm leading-6 text-slate-600 sm:px-6">
          <p className="font-semibold text-slate-800">VerifAI</p>
          <p>
            Design and Development of an AI-Powered System for Verifying
            AI-Generated Academic Information among University Students
          </p>
        </div>
      </footer>
    </>
  );
}

function LandingSkeleton() {
  return (
    <main
      aria-label="Loading landing page"
      className="mx-auto w-full max-w-6xl flex-1 animate-pulse px-4 py-10 sm:px-6 sm:py-16"
      role="status"
    >
      <div className="h-[30rem] rounded-3xl bg-slate-100" />
      <div className="mt-12 h-48 rounded-2xl bg-slate-100" />
    </main>
  );
}
