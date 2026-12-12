import type { ReactNode } from "react";
import { colors } from "../lib/theme";
import { Txt } from "./ui";

export interface Highlight {
  start: number;
  end: number;
}

// Section headings at the start of a line, such as "FINDINGS:" or "IMPRESSION:".
const HEADING = /^[ \t]*([A-Z][A-Z /&-]{2,40}:)/gm;

interface Piece {
  start: number;
  end: number;
  kind: "mark" | "heading";
}

/** Splits the report into plain text, headings and highlighted evidence. Highlights outside the text or
 * overlapping an earlier one are skipped. The same rules as the web app's ReportText. */
export function reportPieces(text: string, highlights: Highlight[]): { text: string; kind: "plain" | Piece["kind"] }[] {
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
  const out: { text: string; kind: "plain" | Piece["kind"] }[] = [];
  cursor = 0;
  for (const p of pieces) {
    if (p.start > cursor) out.push({ text: text.slice(cursor, p.start), kind: "plain" });
    out.push({ text: text.slice(p.start, p.end), kind: p.kind });
    cursor = p.end;
  }
  if (cursor < text.length) out.push({ text: text.slice(cursor), kind: "plain" });
  return out;
}

/** The original report text, left-to-right, with section headings in bold and evidence highlighted. */
export function ReportText({ text, highlights }: { text: string; highlights: Highlight[] }) {
  const parts: ReactNode[] = reportPieces(text, highlights).map((p, i) =>
    p.kind === "plain" ? (
      p.text
    ) : (
      <Txt
        key={i}
        ltr
        size={14}
        weight={p.kind === "heading" ? "bold" : "medium"}
        style={p.kind === "mark" ? { backgroundColor: colors.evidence } : undefined}
        testID={p.kind === "mark" ? "evidence" : undefined}
      >
        {p.text}
      </Txt>
    ),
  );
  return (
    <Txt
      ltr
      size={14}
      selectable
      style={{ backgroundColor: colors.bg, padding: 12, borderRadius: 8, borderWidth: 1, borderColor: colors.border }}
    >
      {parts}
    </Txt>
  );
}
