"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import StatusBadge from "@/components/StatusBadge";
import { useAuth } from "@/components/AuthProvider";
import EmptyState from "@/components/EmptyState";
import ErrorBanner from "@/components/ErrorBanner";
import { formatLocalDate } from "@/lib/dates";
import {
  getFriendlyApiErrorMessage,
  isUnauthorizedApiError,
} from "@/lib/apiErrors";
import { getHistoryOverview, type SessionListItem } from "@/services/history";

const steps = [
  "Paste the academic information you want to check.",
  "Submit it securely to your VerifAI account.",
  "Claims and evidence will be processed as those features are built.",
  "Review the verification report when it becomes available.",
];

export default function DashboardPage() {
  const router = useRouter();
  const { user } = useAuth();
  const [totalCount, setTotalCount] = useState(0);
  const [recentItems, setRecentItems] = useState<SessionListItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const overview = await getHistoryOverview(5);
        if (active) {
          setTotalCount(overview.totalCount);
          setRecentItems(overview.items);
        }
      } catch (error: unknown) {
        if (!active) {
          return;
        }
        if (isUnauthorizedApiError(error)) {
          router.replace("/login");
        } else {
          setErrorMessage(
            getFriendlyApiErrorMessage(
              error,
              "We couldn’t load your dashboard. Please try again.",
            ),
          );
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    });

    return () => {
      active = false;
    };
  }, [retryKey, router]);

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
            Your workspace
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">
            Welcome, {user?.full_name ?? "student"}
          </h1>
          <p className="mt-2 text-slate-600">
            Keep your academic information organized as you check it.
          </p>
        </div>
        <Link className="btn-primary" href="/verify">
          New verification
        </Link>
      </div>

      {errorMessage && (
        <ErrorBanner
          message={errorMessage}
          onRetry={() => setRetryKey((current) => current + 1)}
        />
      )}

      <section aria-label="Verification statistics">
        {isLoading ? (
          <div
            aria-label="Loading dashboard statistics"
            className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
            role="status"
          >
            {[0, 1, 2, 3].map((item) => (
              <div className="card h-28 animate-pulse p-5" key={item}>
                <div className="h-4 w-28 rounded bg-slate-200" />
                <div className="mt-5 h-7 w-12 rounded bg-slate-200" />
              </div>
            ))}
          </div>
        ) : errorMessage ? (
          <p className="card p-5 text-sm text-slate-600">
            Statistics are unavailable until your history can be loaded.
          </p>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Total verifications" value={totalCount} />
              <StatCard label="Supported claims" value={0} />
              <StatCard label="Contradicted claims" value={0} />
              <StatCard label="Unverified claims" value={0} />
            </div>
            <p className="mt-3 text-sm text-slate-600">
              Claim counts are available after verification is built.
            </p>
          </>
        )}
      </section>

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(18rem,0.8fr)]">
        <div className="card p-5 sm:p-6">
          <div className="mb-5 flex items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-slate-950">Recent activity</h2>
              <p className="mt-1 text-sm text-slate-600">Your latest saved verifications</p>
            </div>
            <Link
              className="rounded font-semibold text-indigo-700 hover:text-indigo-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700"
              href="/history"
            >
              View history
            </Link>
          </div>

          {isLoading ? (
            <div aria-label="Loading recent activity" className="space-y-3" role="status">
              {[0, 1, 2].map((item) => (
                <div className="h-16 animate-pulse rounded-lg bg-slate-100" key={item} />
              ))}
            </div>
          ) : errorMessage ? (
            <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
              Recent activity is unavailable until your history can be loaded.
            </p>
          ) : recentItems.length === 0 ? (
            <EmptyState
              className="bg-slate-50 px-5 py-6 text-left shadow-none"
              description="Start by saving a passage you would like to check."
              title="No verifications yet"
              action={
                <Link className="inline-flex font-semibold text-indigo-700" href="/verify">
                  Create your first verification
                </Link>
              }
            />
          ) : (
            <ul className="divide-y divide-slate-200">
              {recentItems.map((item) => (
                <li className="py-4 first:pt-0 last:pb-0" key={item.id}>
                  <Link
                    className="flex flex-col gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700 sm:flex-row sm:items-center sm:justify-between"
                    href={`/results/${encodeURIComponent(item.id)}`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-semibold text-slate-900">
                        {item.displayTitle}
                      </span>
                      <span className="mt-1 block text-sm text-slate-600">
                        {item.subject || "No subject"} · {formatLocalDate(item.created_at)}
                      </span>
                    </span>
                    <StatusBadge status={item.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card p-5 sm:p-6">
          <h2 className="text-lg font-bold text-slate-950">How it works</h2>
          <ol className="mt-5 space-y-4">
            {steps.map((step, index) => (
              <li className="flex gap-3 text-sm text-slate-700" key={step}>
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-bold text-indigo-800">
                  {index + 1}
                </span>
                <span className="pt-1">{step}</span>
              </li>
            ))}
          </ol>
        </div>
      </section>
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: number }) {
  return (
    <div className="card p-5">
      <p className="text-sm font-medium text-slate-600">{label}</p>
      <p className="mt-3 text-3xl font-bold tracking-tight text-slate-950">{value}</p>
    </div>
  );
}
