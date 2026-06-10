export type KpiIconKind = "chart" | "bolt" | "check" | "bell";

interface Props {
  kind: KpiIconKind;
}

export function KpiIcon({ kind }: Props) {
  return (
    <span className="hmi-kpi-icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        {kind === "chart" && (
          <>
            <path d="M5 21V11" />
            <path d="M10 21V5" />
            <path d="M15 21V14" />
            <path d="M20 21V8" />
          </>
        )}
        {kind === "bolt" && (
          <path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z" fill="currentColor" stroke="none" />
        )}
        {kind === "check" && (
          <>
            <circle cx="12" cy="12" r="9" />
            <path d="M8.5 12.5l2.5 2.5 5-5" />
          </>
        )}
        {kind === "bell" && (
          <>
            <path d="M6 8a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8z" />
            <path d="M10 21a2 2 0 0 0 4 0" />
          </>
        )}
      </svg>
    </span>
  );
}
