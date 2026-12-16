import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, tokenStore, type CasePage, type CaseSummary } from "../api";
import { AuthProvider } from "../auth";
import { I18nProvider } from "../i18n";
import HistoryPage from "./HistoryPage";

// Item 9: the search keeps its debounce, and a newer query cancels the older one, whose late answer
// never replaces the newer results.
const row = (id: number, image_name: string): CaseSummary => ({
  id,
  created_at: "2026-12-16T10:00:00Z",
  image_name,
  image_status: "ok",
  image_label: "HCC",
  report_status: null,
  same_exam: false,
  flag_count: 0,
  flag_fields: [],
});
const pageOf = (...items: CaseSummary[]): CasePage => ({ items, total: items.length, limit: 10, offset: 0 });

interface Call {
  q: string | undefined;
  signal: AbortSignal | undefined;
  answer: (page: CasePage) => void;
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  tokenStore.clear();
});

test("a newer search cancels the older one, and the older answer never shows", async () => {
  vi.useFakeTimers();
  tokenStore.set("token");
  vi.spyOn(api, "me").mockResolvedValue({ id: 1, email: "a@example.com", full_name: "A", created_at: "" });
  const calls: Call[] = [];
  vi.spyOn(api, "cases").mockImplementation(
    (params, signal) => new Promise<CasePage>((resolve) => calls.push({ q: params.q, signal, answer: resolve })),
  );
  render(
    <I18nProvider>
      <MemoryRouter>
        <AuthProvider>
          <HistoryPage />
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  await act(() => vi.advanceTimersByTimeAsync(0));
  expect(calls.map((c) => c.q)).toEqual([""]);
  await act(async () => calls[0].answer(pageOf(row(1, "first.png"))));
  expect(screen.getByText("first.png")).toBeInTheDocument();

  const box = screen.getByRole("searchbox");
  fireEvent.change(box, { target: { value: "liv" } });
  await act(() => vi.advanceTimersByTimeAsync(100));
  fireEvent.change(box, { target: { value: "liver" } });
  await act(() => vi.advanceTimersByTimeAsync(299));
  expect(calls).toHaveLength(1); // the debounce: nothing while typing
  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(calls.map((c) => c.q)).toEqual(["", "liver"]);

  fireEvent.change(box, { target: { value: "liver-2" } });
  await act(() => vi.advanceTimersByTimeAsync(300));
  expect(calls.map((c) => c.q)).toEqual(["", "liver", "liver-2"]);
  expect(calls[1].signal?.aborted).toBe(true); // the older search is cancelled
  expect(calls[2].signal?.aborted).toBe(false);

  // The newer answer comes first, then the older one arrives late: the newer results stay.
  await act(async () => calls[2].answer(pageOf(row(3, "liver-2.png"))));
  await act(async () => calls[1].answer(pageOf(row(2, "liver.png"))));
  expect(screen.getByText("liver-2.png")).toBeInTheDocument();
  expect(screen.queryByText("liver.png")).not.toBeInTheDocument();
  expect(screen.queryByText("first.png")).not.toBeInTheDocument();
});
