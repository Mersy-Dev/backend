export default function AppLoading() {
  return (
    <div
      aria-label="Loading page"
      className="mx-auto max-w-6xl animate-pulse space-y-6"
      role="status"
    >
      <div className="h-9 w-2/3 rounded-lg bg-slate-200" />
      <div className="h-5 w-1/2 rounded bg-slate-100" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="card h-32 bg-slate-100" />
        <div className="card h-32 bg-slate-100" />
        <div className="card h-32 bg-slate-100" />
      </div>
      <div className="card h-56 bg-slate-100" />
    </div>
  );
}
