interface ErrorBannerProps {
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  live?: "assertive" | "polite";
  className?: string;
}

export default function ErrorBanner({
  message,
  onRetry,
  retryLabel = "Retry",
  live = "assertive",
  className = "",
}: ErrorBannerProps) {
  return (
    <div
      aria-live={live}
      className={`flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-800 sm:flex-row sm:items-center sm:justify-between ${className}`}
      role={live === "polite" ? "status" : "alert"}
    >
      <p>{message}</p>
      {onRetry && (
        <button
          className="btn-secondary min-h-9 px-3 py-1.5 text-sm"
          onClick={onRetry}
          type="button"
        >
          {retryLabel}
        </button>
      )}
    </div>
  );
}
