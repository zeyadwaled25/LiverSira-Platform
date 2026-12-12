import { reportPieces } from "../components/ReportText";
import { ar, en } from "../shared/strings";
import { mobileAr, mobileEn } from "../lib/mobileStrings";
import { formatDateTime, hasKey, translate } from "../lib/i18n";
import { reviewStatus, strongEnough, writtenLtr } from "../lib/text";
import type { CaseSummary } from "../lib/api";

test("every word has an Arabic version", () => {
  for (const key of Object.keys(en)) expect((ar as Record<string, string>)[key]).toBeTruthy();
  for (const key of Object.keys(mobileEn)) expect((mobileAr as Record<string, string>)[key]).toBeTruthy();
});

test("mobile words never shadow the web's", () => {
  for (const key of Object.keys(mobileEn)) expect(key in en).toBe(false);
});

test("translate fills variables and falls back to the key", () => {
  expect(translate("en", "dash.hello", { name: "Dana" })).toBe("Welcome, Dana");
  expect(translate("ar", "history.range", { from: 1, to: 10, total: 12 })).toContain("12");
  expect(translate("ar", "no.such.key")).toBe("no.such.key");
  expect(hasKey("flag.count_abstained")).toBe(true);
  expect(hasKey("flag.unknown_code")).toBe(false);
});

test("a timestamp without a zone is read as UTC", () => {
  expect(formatDateTime("en", "2026-01-02T10:00:00")).toBe(formatDateTime("en", "2026-01-02T10:00:00Z"));
});

test("report text: headings in bold, evidence highlighted, overlaps skipped", () => {
  const text = "FINDINGS: Two lesions in segment 6.\nIMPRESSION: Likely HCC.";
  const start = text.indexOf("Two lesions");
  const pieces = reportPieces(text, [
    { start, end: start + 11 },
    { start: start + 2, end: start + 5 },
    { start: 0, end: 999 },
  ]);
  expect(pieces.filter((p) => p.kind === "mark").map((p) => p.text)).toEqual(["Two lesions"]);
  expect(pieces.filter((p) => p.kind === "heading").map((p) => p.text)).toEqual(["FINDINGS:", "IMPRESSION:"]);
  expect(pieces.map((p) => p.text).join("")).toBe(text);
});

test("review status follows the dashboard's rule", () => {
  const base = { image_status: "ok", review_state: "NOT_STARTED" } as CaseSummary;
  expect(reviewStatus(base)).toBe("pending");
  expect(reviewStatus({ ...base, review_state: "REVIEWED" })).toBe("done");
  expect(reviewStatus({ ...base, image_status: "rejected" })).toBe(null);
});

test("password rule matches the server's", () => {
  expect(strongEnough("secret123")).toBe(true);
  expect(strongEnough("secretsecret")).toBe(false);
  expect(strongEnough("1234567")).toBe(false);
});

test("a note keeps the direction it was written in", () => {
  expect(writtenLtr("Your ultrasound shows one small area.")).toBe(true);
  expect(writtenLtr("12 mm, see the CT")).toBe(true);
  expect(writtenLtr("الفحص يظهر منطقة صغيرة")).toBe(false);
  expect(writtenLtr("")).toBe(false);
});
