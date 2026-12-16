# Lighthouse, mobile (Phase 5)

Lighthouse 13.8.0, `--form-factor=mobile --throttling-method=simulate` (its mobile default: slow 4G,
150 ms RTT, 1.6 Mbps down, 4x CPU slowdown), performance category only, Chromium headless. Each page is
the median of 3 runs, signed in as a doctor with seeded synthetic data (the sign-in page signed out).

- **main**: `origin/main` (8a1c423), its backend and its web app build.
- **branch**: `perf/scalability-checklist` after Phase 5.

Both run in process on the same machine with fake models and SQLite, so the server answers in a few
milliseconds. On the Space every SQL statement also pays the Space-to-Neon round trip, which these runs
do not include (Phase 1 and item 11 matter more there than here).

| Page | Score | FCP | LCP | TBT | Speed Index | CLS |
|---|---|---|---|---|---|---|
| Sign-in | 100 → **100** | 1.1 → 0.8 s | 1.1 → 0.8 s | 35 → 46 ms | 1.1 → 0.8 s | 0.000 → 0.000 |
| Dashboard | 81 → **100** | 1.1 → 0.8 s | 1.1 → 0.8 s | 0 → 0 ms | 1.1 → 0.8 s | 0.399 → 0.000 |
| History | 100 → **100** | 1.1 → 0.8 s | 1.1 → 0.8 s | 0 → 0 ms | 1.1 → 0.8 s | 0.000 → 0.000 |
| Case review | 96 → **97** | 1.1 → 0.8 s | 2.8 → 2.7 s | 0 → 0 ms | 1.1 → 0.8 s | 0.036 → 0.036 |
| Patients | 100 → **100** | 1.1 → 0.8 s | 1.4 → 0.8 s | 0 → 0 ms | 1.1 → 0.8 s | 0.056 → 0.000 |
| Patient | 100 → **100** | 1.1 → 0.8 s | 1.5 → 1.0 s | 0 → 0 ms | 1.1 → 0.8 s | 0.000 → 0.046 |

- First paint 1.1 → 0.8 s everywhere: compressed JS and CSS (item 2) and 8.5 kB instead of 18 kB of
  render-blocking CSS (item 14).
- Dashboard 81 → 100: its layout shift (CLS 0.40, "poor") came from "Review first" appearing above
  "Recent cases" and pushing it down, plus number placeholders a few pixels taller than the numbers.
- Patient page: the 0.046 is the footer moving as the page fills; it appears on `main` too in some
  runs (timing-dependent). The details card no longer moves (it shifted by 0.17 in some runs on both).
- Case review LCP (2.7 s) is the case image, fetched with the token after the case; it stays
  `Cache-Control: private, no-store`.
