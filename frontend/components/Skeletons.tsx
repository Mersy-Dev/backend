function SkeletonLine({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded bg-slate-200 motion-reduce:animate-none ${className}`}
    />
  );
}

export function ClaimsSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading claims"
      className="space-y-3"
      role="status"
    >
      {[0, 1, 2].map((item) => (
        <div
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5"
          key={item}
        >
          <SkeletonLine className="h-4 w-1/4" />
          <SkeletonLine className="h-5 w-full" />
          <SkeletonLine className="h-5 w-2/3" />
        </div>
      ))}
      <span className="sr-only">Loading extracted claims…</span>
    </div>
  );
}

export function EvidenceSkeleton() {
  return (
    <div
      aria-label="Loading evidence"
      aria-live="polite"
      aria-busy="true"
      className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4"
      role="status"
    >
      <SkeletonLine className="h-4 w-1/3" />
      <SkeletonLine className="h-4 w-full" />
      <SkeletonLine className="h-4 w-5/6" />
    </div>
  );
}
