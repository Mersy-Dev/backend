"use client";

import { useState, type ReactNode } from "react";

const tabs = [
  { key: "claims", label: "Claims" },
  { key: "references", label: "References" },
] as const;

export default function ResultsTabs({
  claims,
  references,
}: {
  claims: ReactNode;
  references: ReactNode;
}) {
  const [tab, setTab] = useState<(typeof tabs)[number]["key"]>("claims");

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-1 rounded-xl bg-slate-200/70 p-1 sm:inline-grid sm:min-w-80">
        {tabs.map(({ key, label }) => (
          <button
            aria-pressed={tab === key}
            className={`min-h-11 rounded-lg px-5 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700 ${
              tab === key
                ? "bg-white text-indigo-800 shadow-sm"
                : "text-slate-600 hover:bg-white/60 hover:text-slate-900"
            }`}
            key={key}
            onClick={() => setTab(key)}
            type="button"
          >
            {label}
          </button>
        ))}
      </div>
      <div hidden={tab !== "claims"}>{claims}</div>
      <div hidden={tab !== "references"}>{references}</div>
    </div>
  );
}