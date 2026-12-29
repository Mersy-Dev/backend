export type ClaimFilter = "all" | "with-sources" | "no-sources" | "not-searched";

export interface ResultsSummaryCounts {
  claimsFound: number;
  searched: number;
  withSources: number;
  noSources: number;
  notSearched: number;
  notChecked: number;
}

interface ResultsSummaryProps {
  activeFilter: ClaimFilter;
  counts: ResultsSummaryCounts;
  onFilterChange: (filter: ClaimFilter) => void;
}

export default function ResultsSummary({
  activeFilter,
  counts,
  onFilterChange,
}: ResultsSummaryProps) {
  const stats = [
    { label: "Claims found", value: counts.claimsFound },
    { label: "Searched", value: counts.searched },
    { label: "With sources", value: counts.withSources },
    { label: "No sources found", value: counts.noSources },
    { label: "Not searched", value: counts.notSearched },
    { label: "Sentences not checked", value: counts.notChecked },
  ];
  const filters: Array<{ key: ClaimFilter; label: string; count: number }> = [
    { key: "all", label: "All", count: counts.claimsFound },
    { key: "with-sources", label: "With sources", count: counts.withSources },
    { key: "no-sources", label: "No sources", count: counts.noSources },
    { key: "not-searched", label: "Not searched", count: counts.notSearched },
  ];

  return (
    <div className="card overflow-hidden">
      <h2 className="px-5 pt-5 text-lg font-bold text-slate-950" id="claims-heading">
        Claims to check
      </h2>

      <dl className="mt-4 grid grid-cols-2 gap-px border-y border-slate-200 bg-slate-200 sm:grid-cols-3 lg:grid-cols-6">
        {stats.map((stat) => (
          <div className="flex flex-col-reverse justify-end bg-white px-5 py-4" key={stat.label}>
            <dt className="text-xs leading-5 text-slate-600">{stat.label}</dt>
            <dd className="text-2xl font-bold tabular-nums text-slate-950">{stat.value}</dd>
          </div>
        ))}
      </dl>

      <div aria-label="Filter claims" className="flex flex-wrap gap-2 p-4" role="group">
        {filters.map((filter) => {
          const selected = activeFilter === filter.key;
          return (
            <button
              aria-pressed={selected}
              className={`min-h-11 rounded-full border px-4 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700 disabled:cursor-not-allowed disabled:opacity-40 ${
                selected
                  ? "border-indigo-700 bg-indigo-700 text-white"
                  : "border-slate-300 bg-white text-slate-800 hover:bg-slate-100"
              }`}
              disabled={filter.count === 0 && !selected}
              key={filter.key}
              onClick={() => onFilterChange(filter.key)}
              type="button"
            >
              {filter.label} ({filter.count})
            </button>
          );
        })}
      </div>
    </div>
  );
}