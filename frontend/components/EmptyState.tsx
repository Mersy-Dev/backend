import type { ReactNode } from "react";

interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
  headingLevel?: "h1" | "h2";
  className?: string;
}

export default function EmptyState({
  title,
  description,
  action,
  headingLevel = "h2",
  className = "",
}: EmptyStateProps) {
  const Heading = headingLevel;

  return (
    <section className={`card px-6 py-10 text-center ${className}`}>
      <Heading className="text-xl font-bold text-slate-950">{title}</Heading>
      <p className="mt-2 text-slate-600">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </section>
  );
}
