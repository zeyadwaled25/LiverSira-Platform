import type { ReactNode } from "react";

export interface Highlight {
  start: number;
  end: number;
  title?: string;
}

// Section headings at the start of a line, such as "FINDINGS:" or "IMPRESSION:".
const HEADING = /^[ \t]*([A-Z][A-Z /&-]{2,40}:)/gm;

interface Piece {
  start: number;
  end: number;
  kind: "mark" | "heading";
  title?: string;
}

/** The original report text, with section headings in bold and evidence highlighted.
 *  Highlights outside the text or overlapping an earlier one are skipped. */
export default function ReportText({ text, highlights }: { text: string; highlights: Highlight[] }) {
  const pieces: Piece[] = [];
  let cursor = 0;
  for (const h of [...highlights].sort((a, b) => a.start - b.start)) {
    if (h.end <= h.start || h.end > text.length || h.start < cursor) continue;
    pieces.push({ ...h, kind: "mark" });
    cursor = h.end;
  }
  for (const match of text.matchAll(HEADING)) {
    const start = match.index! + match[0].length - match[1].length;
    const end = start + match[1].length;
    if (!pieces.some((p) => p.kind === "mark" && start < p.end && end > p.start)) {
      pieces.push({ start, end, kind: "heading" });
    }
  }
  pieces.sort((a, b) => a.start - b.start);

  const parts: ReactNode[] = [];
  cursor = 0;
  pieces.forEach((p, i) => {
    parts.push(text.slice(cursor, p.start));
    const inner = text.slice(p.start, p.end);
    parts.push(
      p.kind === "mark" ? (
        <mark key={i} title={p.title}>
          {inner}
        </mark>
      ) : (
        <strong key={i}>{inner}</strong>
      ),
    );
    cursor = p.end;
  });
  parts.push(text.slice(cursor));
  return (
    <p className="report-text" dir="ltr" lang="en">
      {parts}
    </p>
  );
}
