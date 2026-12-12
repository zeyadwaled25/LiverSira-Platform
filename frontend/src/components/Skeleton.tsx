import type { CSSProperties, ReactNode } from "react";
import { useI18n } from "../i18n";

/** Grey placeholder shapes shown while something loads, in the shape of what is coming. They are
 * hidden from screen readers; the surrounding region says "Loading" once instead. */
export function Skeleton({ width, height, className = "" }: { width?: string; height?: string; className?: string }) {
  const style: CSSProperties = { width, height };
  return <span className={`skeleton ${className}`.trim()} style={style} aria-hidden="true" />;
}

/** A region that is loading: announced once, with placeholder content inside. */
export function Loading({ children, label }: { children: ReactNode; label?: string }) {
  const { t } = useI18n();
  return (
    <div role="status" aria-busy="true" className="skeleton-region">
      <span className="sr-only">{label ?? t("common.loading")}</span>
      {children}
    </div>
  );
}

/** Rows shaped like the case and patient lists. */
export function SkeletonRows({ rows = 4, compact = false }: { rows?: number; compact?: boolean }) {
  return (
    <Loading>
      <ul className={`history${compact ? " compact" : ""}`}>
        {Array.from({ length: rows }, (_, i) => (
          <li key={i}>
            <div className="card history-item skeleton-item">
              <span className="history-main">
                <Skeleton width="55%" height="1rem" />
                <Skeleton width="35%" height="0.8rem" />
              </span>
              <span className="history-result">
                <Skeleton width="80%" height="0.9rem" />
                <Skeleton width="60%" height="0.8rem" />
              </span>
              <Skeleton width="4.5rem" height="1.4rem" className="pill" />
            </div>
          </li>
        ))}
      </ul>
    </Loading>
  );
}

/** A card with a heading and a few lines of text. */
export function SkeletonCard({ lines = 3, media = false }: { lines?: number; media?: boolean }) {
  return (
    <section className="card skeleton-card" aria-hidden="true">
      <Skeleton width="40%" height="1.2rem" />
      {media && <Skeleton width="100%" height="240px" className="block" />}
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} width={i === lines - 1 ? "60%" : "100%"} height="0.85rem" />
      ))}
    </section>
  );
}

/** A whole page while it, or its code, loads: a title and two cards. */
export function SkeletonPage({ media = false }: { media?: boolean }) {
  return (
    <div className="page">
      <Loading>
        <div className="skeleton-head">
          <Skeleton width="14rem" height="1.8rem" />
          <Skeleton width="22rem" height="0.95rem" />
        </div>
        <div className="skeleton-grid">
          <SkeletonCard lines={4} media={media} />
          <SkeletonCard lines={5} />
        </div>
      </Loading>
    </div>
  );
}
